#include "dt.h"
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/neutrino.h>
#include <sys/trace.h>
#include <unistd.h>

void dt_fail(const char *where) {
    perror(where);
    exit(2);
}

int dt_connect(endpoint target) {
    int c = ConnectAttach(0, target.pid, target.chid, _NTO_SIDE_CHANNEL, 0);
    CHECK(c >= 0);
    return c;
}

message dt_call(int c, message m) {
    message r = {0};
    CHECK(MsgSend(c, &m, sizeof m, &r, sizeof r) == 0);
    return r;
}

void dt_checkpoint(int director, int op, int id) {
    TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, 481, id, op);
    message action = dt_call(director, (message){.op = op, .id = id});
    if (action.op == CRASH) {
        /* No PID comes from the test script. Only this worker can die. */
        kill(getpid(), SIGKILL);
        _exit(2);
    }
}
