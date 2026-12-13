#include "dt.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <unistd.h>

/* The chute counter lives in the device process. The service has no
 * way to retract an effect after sending a request. */
static int dispense(message m, int keyed) {
    static int items, last_id, last_payload;
    if (m.op == APPLY) {
        if (keyed && last_id == m.id) {
            if (m.payload != last_payload) return -1;
        } else {
            ++items;
            last_id = m.id;
            last_payload = m.payload;
        }
    }
    return items;
}

/* A job enters the queue when its ticket exists. Keyed retries contend
 * for one filename. Count tickets independently on every observation. */
static int spool(message m, int keyed) {
    static int serial;
    char path[96];
    if (m.op == APPLY) {
        snprintf(path, sizeof path, "/tmp/dt-%d-%d-%d.job", getpid(), m.id, keyed ? 0 : serial);
        int fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0600);
        if (fd < 0 && keyed && errno == EEXIST) {
            int saved;
            CHECK((fd = open(path, O_RDONLY)) >= 0);
            CHECK(read(fd, &saved, sizeof saved) == sizeof saved);
            CHECK(close(fd) == 0);
            if (saved != m.payload) return -1;
        } else {
            CHECK(fd >= 0);
            CHECK(write(fd, &m.payload, sizeof m.payload) == sizeof m.payload);
            CHECK(close(fd) == 0);
            ++serial;
        }
    }
    int count = 0;
    for (int i = 0; i <= 4; ++i) {
        snprintf(path, sizeof path, "/tmp/dt-%d-%d-%d.job", getpid(), m.id, i);
        if (access(path, F_OK) == 0) {
            ++count;
            if (m.op == QUIT) CHECK(unlink(path) == 0);
        } else CHECK(errno == ENOENT);
    }
    return count;
}

static endpoint channel(void) {
    endpoint e = {getpid(), ChannelCreate(0)};
    CHECK(e.chid >= 0);
    return e;
}

void device(int director, int print, int keyed) {
    endpoint e = channel();
    dt_call(director, (message){.op = READY, .peer = e});
    for (;;) {
        message m;
        int rc = MsgReceive(e.chid, &m, sizeof m, NULL);
        CHECK(rc > 0);
        int n = print ? spool(m, keyed) : dispense(m, keyed);
        message r = {.value = n};
        CHECK(MsgReply(rc, 0, &r, sizeof r) == 0);
        if (m.op == QUIT) return;
    }
}

void service(int director) {
    endpoint e = channel();
    message start = dt_call(director, (message){.op = REGISTER, .peer = e});
    int dev = dt_connect(start.peer);
    for (;;) {
        message m;
        int rc = MsgReceive(e.chid, &m, sizeof m, NULL);
        CHECK(rc > 0);
        if (m.op == QUIT) {
            CHECK(MsgReply(rc, 0, NULL, 0) == 0);
            return;
        }
        CHECK(m.op == APPLY);
        dt_checkpoint(director, BEFORE, m.id);
        int result = dt_call(dev, m).value;
        dt_checkpoint(director, AFTER, m.id);
        CHECK(MsgReply(rc, result < 0 ? EINVAL : 0, NULL, 0) == 0);
    }
}

void client(int director, int stop, int id) {
    message next = dt_call(director, (message){.op = READY});
    while (next.op != QUIT) {
        int server = dt_connect(next.peer);
        message cmd = {.op = APPLY, .id = id, .payload = 1};
        int status = MsgSend(server, &cmd, sizeof cmd, NULL, 0);
        int result = status < 0 ? errno : status;
        ConnectDetach(server);
        int retry = result == ESRCH && !stop;
        next = dt_call(director, (message){.op = REPORT, .id = id, .value = result, .payload = retry});
        if (!retry) return;
    }
}
