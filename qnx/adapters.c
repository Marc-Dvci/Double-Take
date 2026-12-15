#include "dt.h"
#include "queue.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <unistd.h>

/* The chute counter lives in the device process. The service has no
 * way to retract an effect after sending a request. */
int dt_dispenser(message m, int keyed) {
    static message records[DT_LIMIT];
    static int used;
    int total = 0, remembered = -1;
    for (int i = 0; i < used; i++) {
        if (records[i].id != m.id)
            continue;
        total++;
        if (keyed == 1 || (keyed == 2 && i == used - 1))
            remembered = i;
    }
    if (m.op != APPLY)
        return total;
    if (remembered >= 0)
        return records[remembered].payload == m.payload ? total : -1;
    CHECK(used < DT_LIMIT);
    records[used++] = m;
    return total + 1;
}

/* DT_KEEP_QUEUE leaves the job files after the run, for a count made outside
 * Double Take (qnx/count-queue.sh drains them). */
int dt_spooler(message m, int keyed) {
    if (m.op == QUIT) {
        if (!getenv("DT_KEEP_QUEUE"))
            queue_close(getpid());
        return 0;
    }
    if (m.op == APPLY && queue_submit(getpid(), m.id, m.payload, keyed) < 0)
        return -1;
    return queue_count(getpid(), m.id);
}
