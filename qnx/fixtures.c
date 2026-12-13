#include "dt.h"
#include "queue.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <unistd.h>

static endpoint channel(void) {
    endpoint e = {getpid(), ChannelCreate(0)};
    CHECK(e.chid >= 0);
    return e;
}

void device(int director, int print, int keyed) {
    endpoint e = channel();
    dt_call(director, (message){.op = READY, .peer = e});
    for (;;) {
        alarm(60);
        message m;
        int rc = MsgReceive(e.chid, &m, sizeof m, NULL);
        CHECK(rc > 0);
        int n = print ? dt_spooler(m, keyed) : dt_dispenser(m, keyed);
        message r = {.value = n};
        CHECK(MsgReply(rc, 0, &r, sizeof r) == 0);
        if (m.op == QUIT)
            return;
    }
}

void service(int director) {
    endpoint e = channel();
    message start = dt_call(director, (message){.op = REGISTER, .peer = e});
    int dev = dt_connect(start.peer);
    for (;;) {
        alarm(105);
        message m;
        int rc = MsgReceive(e.chid, &m, sizeof m, NULL);
        CHECK(rc > 0);
        if (m.op == QUIT) {
            CHECK(MsgReply(rc, 0, NULL, 0) == 0);
            return;
        }
        CHECK(m.op == APPLY);
        dt_checkpoint(director, BEFORE, m.id);
        int result = start.payload ? queue_submit(start.peer.pid, m.id, m.payload, start.value)
                                   : dt_call(dev, m).value;
        dt_checkpoint(director, AFTER, m.id);
        CHECK(MsgReply(rc, result < 0 ? EINVAL : 0, NULL, 0) == 0);
    }
}

void client(int director, int stop, int id) {
    message next = dt_call(director, (message){.op = READY});
    while (next.op != QUIT) {
        alarm(105);
        int server = dt_connect(next.peer);
        message cmd = {.op = APPLY, .id = next.id ? next.id : id, .payload = next.id ? next.payload : 1};
        int status = MsgSend(server, &cmd, sizeof cmd, NULL, 0);
        int result = status < 0 ? errno : status;
        ConnectDetach(server);
        int retry = result == ESRCH && !stop;
        next = dt_call(director, (message){.op = REPORT, .id = cmd.id, .value = result, .payload = retry});
        if (!retry && next.op != APPLY)
            return;
    }
}
