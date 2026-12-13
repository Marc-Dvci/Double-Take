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
int dt_dispenser(message m, int keyed) {
    static int items, last_id, last_payload;
    if (m.op == APPLY) {
        if (keyed && last_id == m.id) {
            if (m.payload != last_payload)
                return -1;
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
int dt_spooler(message m, int keyed) {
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
            if (saved != m.payload)
                return -1;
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
            if (m.op == QUIT)
                CHECK(unlink(path) == 0);
        } else
            CHECK(errno == ENOENT);
    }
    return count;
}
