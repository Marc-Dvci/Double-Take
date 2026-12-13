#ifndef DT_H
#define DT_H

/* Link dt.c into a disposable test build. A checkpoint may terminate
 * the calling process. Only the test supervisor supplies this channel. */
typedef struct {
    int pid, chid;
} endpoint;
enum operation { REGISTER, READY, BEFORE, AFTER, REPORT, APPLY, COUNT, QUIT, CRASH };
#define DT_LIMIT 24
typedef struct {
    int op, id, payload, value;
    endpoint peer;
} message;

int dt_connect(endpoint target);
message dt_call(int coid, message m);
void dt_checkpoint(int director, int op, int id);
void dt_fail(const char *where);
/* Device adapters handle APPLY, COUNT and QUIT. An ID conflict returns
 * -1. All other results are observed effect counts. */
int dt_dispenser(message request, int keyed);
int dt_spooler(message request, int keyed);
#define CHECK(test)                                                                                          \
    do {                                                                                                     \
        if (!(test))                                                                                         \
            dt_fail(#test);                                                                                  \
    } while (0)
#endif
