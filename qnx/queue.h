#ifndef DT_QUEUE_H
#define DT_QUEUE_H
/* session scopes a disposable queue. No dependency on the director protocol.
 * Only one writer is admitted at a time. Return -1 on payload conflict.
 * A storage error must abort the run, never look like an empty queue. */
enum retention { NO_HISTORY = 0, ALL_JOBS = 1, LAST_JOB = 2 };
int queue_submit(int session, int id, int payload, int retention);
int queue_count(int session, int id);
void queue_close(int session);
#endif
