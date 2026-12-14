#include "dt.h"
#include <errno.h>
#include <fcntl.h>
#include <ha/ham.h>
#include <process.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/procfs.h>
#include <sys/wait.h>
#include <unistd.h>

void device(int, int, int);
void client(int, int, int);
void service(int);
void dt_control_start(void);
int dt_decide(int, const char *, int);
static char entity[40];
static int attached;
static int chid;
static const int order = 481;

static void detach(void) {
    if (attached) {
        if (ham_detach_name(0, entity, 0) < 0)
            perror("ham_detach_name");
        attached = 0;
    }
}

static void supervise(int pid, char *line) {
    ham_entity_t *e = ham_attach(entity, 0, pid, line, 0);
    CHECK(e);
    attached = 1;
    ham_condition_t *c = ham_condition(e, CONDDEATH, "death", HREARMAFTERRESTART);
    CHECK(c);
    CHECK(ham_action_restart(c, "restart", line, HREARMAFTERRESTART));
    ham_entity_handle_free(e);
}

static int receive(message *m, int *sender, int *tid) {
    struct _msg_info info;
    uint64_t timeout = 5000000000ULL;
    CHECK(TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &timeout, NULL) >= 0);
    int rc = MsgReceive(chid, m, sizeof *m, &info);
    CHECK(rc > 0 && info.msglen == sizeof *m);
    *sender = info.pid;
    *tid = info.tid;
    return rc;
}

static void reply(int rc, endpoint peer, int op) {
    message r = {.peer = peer, .op = op};
    CHECK(MsgReply(rc, 0, &r, sizeof r) == 0);
}

/* Both edges must be visible to the kernel while the worker is parked. */
static void blocked(int pid, int tid, int on, int state) {
    char path[64];
    snprintf(path, sizeof path, "/proc/%d/as", pid);
    int fd = open(path, O_RDONLY);
    CHECK(fd >= 0);
    procfs_status s = {.tid = tid};
    int status = devctl(fd, DCMD_PROC_TIDSTATUS, &s, sizeof s, NULL);
    CHECK(close(fd) == 0);
    if (status || s.state != state || s.blocked.connect.pid != on) {
        fprintf(stderr, "pid=%d status=%d state=%d peer=%d expected=%d\n", pid, status, s.state,
                s.blocked.connect.pid, on);
        exit(2);
    }
}

/* Hold the device in its READY call until both duplicate requests are
 * queued. Neither sender can complete before the other starts. */
static void contest(char **argv, endpoint sensor, int token) {
    char pid[24], channel[24];
    snprintf(pid, sizeof pid, "%d", sensor.pid);
    snprintf(channel, sizeof channel, "%d", sensor.chid);
    int children[2];
    for (int i = 0; i < 2; ++i) {
        int p = spawnl(P_NOWAIT, argv[0], argv[0], "submit", pid, channel, NULL);
        CHECK(p > 0);
        children[i] = p;
        /* Wait on an observed state, never infer it from elapsed time. */
        char path[64];
        snprintf(path, sizeof path, "/proc/%d/as", p);
        int fd = open(path, O_RDONLY);
        CHECK(fd >= 0);
        procfs_status s = {.tid = 1};
        for (int j = 0; j < 2000; ++j) {
            CHECK(devctl(fd, DCMD_PROC_TIDSTATUS, &s, sizeof s, NULL) == 0);
            if (s.state == STATE_SEND && s.blocked.connect.pid == sensor.pid)
                break;
            usleep(1000);
        }
        CHECK(close(fd) == 0);
        blocked(p, 1, sensor.pid, STATE_SEND);
    }
    printf("queued %d %d %d\n", children[0], children[1], sensor.pid);
    reply(token, sensor, 0);
    for (int i = 0; i < 2; ++i) {
        int status;
        CHECK(waitpid(children[i], &status, 0) == children[i]);
        CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    }
}

static int observed(int dev, int id) {
    int n = dt_call(dev, (message){.op = COUNT, .id = id}).value;
    CHECK(n >= 0);
    return n;
}
static int count(int dev) { return observed(dev, order); }

typedef struct {
    int id, payload;
    char cut[8];
} request;

static void issue(int rc, endpoint peer, request item) {
    message cmd = {.op = APPLY, .peer = peer, .id = item.id, .payload = item.payload};
    CHECK(MsgReply(rc, 0, &cmd, sizeof cmd) == 0);
}
static void connect_worker(int rc, endpoint peer, char **args) {
    message config = {.peer = peer,
                      .payload = !strcmp(args[1], "print"),
                      .value = !strcmp(args[2], "last") ? 2 : !strcmp(args[2], "keyed")};
    CHECK(MsgReply(rc, 0, &config, sizeof config) == 0);
}

static void reap(int pid) {
    int status;
    CHECK(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
}

static void run(char **argv, request *items, int length) {
    char parent[24], channel[24], line[256];
    char *save;
    int manual = !strcmp(argv[3], "manual");
    char *cut = !manual && strcmp(argv[3], "none") ? strtok_r(argv[3], "+", &save) : NULL;
    int director = getpid();
    snprintf(entity, sizeof entity, "dt%d", director);
    snprintf(parent, sizeof parent, "%d", director);
    CHECK((chid = ChannelCreate(0)) >= 0);
    snprintf(channel, sizeof channel, "%d", chid);
    CHECK(snprintf(line, sizeof line, "%s server %s %s", argv[0], parent, channel) < (int)sizeof line);
    CHECK(ham_connect(0) == 0);
    atexit(detach);
    if (manual)
        dt_control_start();
    int dp = spawnl(P_NOWAIT, argv[0], argv[0], "device", parent, channel, argv[1], argv[2], NULL);
    CHECK(dp > 0);
    int sender, tid;
    message m;
    int rc = receive(&m, &sender, &tid);
    CHECK(sender == dp && m.op == READY && m.peer.pid == dp);
    endpoint sensor = m.peer;
    int dev = dt_connect(sensor);
    if (!strcmp(argv[3], "concurrent")) {
        contest(argv, sensor, rc);
        int effects = count(dev);
        dt_call(dev, (message){.op = QUIT, .id = order});
        reap(dp);
        CHECK(ham_disconnect(0) == 0);
        printf("end %d\n", effects);
        return;
    }
    reply(rc, sensor, 0);
    if (length) {
        for (int i = 0; i < length; i++)
            CHECK(observed(dev, items[i].id) == 0);
    } else
        CHECK(count(dev) == 0);
    int first = spawnl(P_NOWAIT, argv[0], argv[0], "server", parent, channel, NULL);
    CHECK(first > 0);
    rc = receive(&m, &sender, &tid);
    CHECK(sender == first && m.op == REGISTER && m.peer.pid == first);
    endpoint server = m.peer;
    supervise(first, line);
    connect_worker(rc, sensor, argv);
    int cp = spawnl(P_NOWAIT, argv[0], argv[0], "client", parent, channel, argv[2], NULL);
    CHECK(cp > 0);
    rc = receive(&m, &sender, &tid);
    CHECK(sender == cp && m.op == READY);
    int client_tid = tid;
    printf("start %d %d %d %d %d\n", director, cp, first, dp, length ? items[0].id : order);
    if (length)
        issue(rc, server, items[0]);
    else
        reply(rc, server, 0);
    int attempt = 1;
    for (;;) {
        int id = length ? items[attempt - 1].id : order;
        if (length) {
            cut = items[attempt - 1].cut;
            printf("command %d %d %d %s\n", attempt, id, items[attempt - 1].payload, cut);
        }
        int crashed = 0, restarted = 0, reported = 0, retry = 0;
        int worker_tid = 0;
        int result = -1, pending = 0;
        while (!reported || (crashed && !restarted)) {
            rc = receive(&m, &sender, &tid);
            if (m.op == REGISTER) {
                CHECK(crashed && !restarted && sender != server.pid && sender == m.peer.pid);
                server = m.peer;
                restarted = 1;
                printf("restart %d\n", sender);
                connect_worker(rc, sensor, argv);
            } else if (m.op == REPORT) {
                CHECK(sender == cp && tid == client_tid && !reported && m.id == id);
                result = m.value;
                retry = m.payload;
                CHECK((crashed && result == ESRCH) ||
                      (!crashed && (result == 0 || (length && result == EINVAL))));
                reported = 1;
                pending = rc;
                printf("result %d %d %d\n", attempt, result, observed(dev, id));
            } else {
                CHECK(sender == server.pid && !crashed && m.id == id);
                CHECK(m.op == BEFORE || m.op == AFTER);
                const char *name = m.op == BEFORE ? "before" : "after";
                /* Follow the checkpoint's sender, even in a threaded service.
                 * The same handler must own both boundaries of this request. */
                CHECK(tid > 0 && (m.op == BEFORE ? !worker_tid : worker_tid == tid));
                worker_tid = tid;
                blocked(cp, client_tid, server.pid, STATE_REPLY);
                blocked(server.pid, worker_tid, director, STATE_REPLY);
                int effects = observed(dev, id);
                crashed = manual ? dt_decide(attempt, name, effects) : cut && !strcmp(cut, name);
                CHECK(length || !crashed || attempt <= 4);
                printf("gate %d %s %d %d %d\n", attempt, name, server.pid, effects, crashed);
                if (crashed && !manual && !length)
                    cut = strtok_r(NULL, "+", &save);
                reply(rc, sensor, crashed ? CRASH : 0);
            }
        }
        if (length) {
            if (attempt == length) {
                reply(pending, server, QUIT);
                break;
            }
            issue(pending, server, items[attempt++]);
            continue;
        }
        reply(pending, server, retry ? 0 : QUIT);
        if (!retry)
            break;
        CHECK(++attempt <= 5);
    }
    CHECK(length || !cut);
    reap(cp);
    detach();
    int live = dt_connect(server);
    dt_call(live, (message){.op = QUIT});
    int status;
    CHECK(waitpid(first, &status, 0) == first);
    if (first != server.pid)
        CHECK(WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
    int effects = length ? 0 : count(dev);
    for (int i = 0; i < length; i++) {
        int j = 0;
        while (j < i && items[j].id != items[i].id)
            ++j;
        if (j != i)
            continue;
        int n = observed(dev, items[i].id);
        effects += n;
        printf("observed %d %d\n", items[i].id, n);
    }
    if (!length && !strcmp(argv[2], "keyed")) {
        CHECK(dt_call(dev, (message){.op = APPLY, .id = order, .payload = 2}).value == -1);
        CHECK(count(dev) == effects);
        puts("conflict rejected");
    }
    dt_call(dev, (message){.op = QUIT, .id = order});
    reap(dp);
    CHECK(ham_disconnect(0) == 0);
    printf("end %d\n", effects);
}

#ifdef DT_THREADED
static void *handler(void *arg) {
    service(*(int *)arg);
    return NULL;
}
#endif

int main(int argc, char **argv) {
    alarm(30);
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (argc == 4 && !strcmp(argv[1], "submit")) {
        int dev = dt_connect((endpoint){atoi(argv[2]), atoi(argv[3])});
        CHECK(dt_call(dev, (message){.op = APPLY, .id = order, .payload = 1}).value > 0);
        return 0;
    }
    if (argc >= 4 &&
        (!strcmp(argv[1], "server") || !strcmp(argv[1], "client") || !strcmp(argv[1], "device"))) {
        int c = dt_connect((endpoint){atoi(argv[2]), atoi(argv[3])});
        if (!strcmp(argv[1], "server")) {
#ifdef DT_THREADED
            pthread_t thread;
            CHECK(pthread_create(&thread, NULL, handler, &c) == 0);
            CHECK(pthread_join(thread, NULL) == 0);
#else
            service(c);
#endif
        } else if (argc == 5)
            client(c, !strcmp(argv[4], "stop"), order);
        else if (argc == 6)
            device(c, !strcmp(argv[4], "print"), !strcmp(argv[5], "last") ? 2 : !strcmp(argv[5], "keyed"));
        else
            return 2;
        return 0;
    }
    int stream = argc >= 5 && argc <= 4 + DT_LIMIT && !strcmp(argv[3], "stream");
    if ((!stream && argc != 4) || argv[0][0] != '/' ||
        strspn(argv[0], "/.abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") !=
            strlen(argv[0]) ||
        (strcmp(argv[1], "duck") && strcmp(argv[1], "print")) ||
        (strcmp(argv[2], "blind") && strcmp(argv[2], stream ? "last" : "stop") && strcmp(argv[2], "keyed"))) {
        fprintf(
            stderr,
            "usage: /tmp/dt duck|print blind|stop|keyed none|before|after|after+before|concurrent|manual\n");
        return 2;
    }
    if (stream) {
        request items[DT_LIMIT];
        for (int i = 0; i < argc - 4; i++) {
            request *r = &items[i];
            char extra;
            if (sscanf(argv[4 + i], "%6d:%6d:%7[a-z]%c", &r->id, &r->payload, r->cut, &extra) != 3 ||
                r->id < 1 || r->payload < 1 ||
                (strcmp(r->cut, "before") && strcmp(r->cut, "after") && strcmp(r->cut, "none")))
                return 2;
        }
        run(argv, items, argc - 4);
        return 0;
    }
    if (!strcmp(argv[3], "manual"))
        alarm(510);
    if (strcmp(argv[3], "manual") && strcmp(argv[3], "none") && strcmp(argv[3], "concurrent")) {
        const char *p = argv[3];
        int n = 0;
        for (;;) {
            if (++n > 4 || (n > 1 && !strcmp(argv[2], "stop")))
                return 2;
            if (!strncmp(p, "before", 6))
                p += 6;
            else if (!strncmp(p, "after", 5))
                p += 5;
            else
                return 2;
            if (!*p)
                break;
            if (*p++ != '+')
                return 2;
        }
    }
    run(argv, NULL, 0);
    return 0;
}
