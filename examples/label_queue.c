/* File-backed queue. Survives process loss after close. The job itself
 * is the record of acceptance. No second "remember" write is required. */
#include "queue.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

struct ticket {
    int order, payload;
};
static void check(int ok) {
    if (!ok) {
        perror("label queue");
        exit(2);
    }
}
static void filename(char *path, int session, int slot) {
    snprintf(path, 96, "/tmp/dt-%d-%06d.job", session, slot);
}
static int read_job(int session, int slot, struct ticket *t) {
    char path[96];
    filename(path, session, slot);
    int f = open(path, O_RDONLY);
    if (f < 0 && errno == ENOENT)
        return 0;
    check(f >= 0 && read(f, t, sizeof *t) == sizeof *t && close(f) == 0);
    return 1;
}

int queue_submit(int session, int id, int payload, int retention) {
    int slot = 0;
    struct ticket previous = {0}, current;
    while (read_job(session, slot, &current)) {
        if (retention == ALL_JOBS && current.order == id)
            return current.payload == payload ? 0 : -1;
        previous = current;
        ++slot;
    }
    if (retention == LAST_JOB && previous.order == id)
        return previous.payload == payload ? 0 : -1;
    char path[96];
    filename(path, session, slot);
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0600);
    struct ticket job = {id, payload};
    check(fd >= 0 && write(fd, &job, sizeof job) == sizeof job && close(fd) == 0);
    return 0;
}

int queue_count(int session, int id) {
    struct ticket t;
    int count = 0;
    for (int i = 0; read_job(session, i, &t); ++i)
        if (t.order == id)
            ++count;
    return count;
}

void queue_close(int session) {
    for (int i = 0;; i++) {
        char path[96];
        filename(path, session, i);
        if (unlink(path) == 0)
            continue;
        check(errno == ENOENT);
        return;
    }
}
