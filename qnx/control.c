/* A session-local character device. Writes must name the current stop,
 * so a delayed terminal command cannot release a later checkpoint. */
#include "dt.h"
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
struct _iofunc_ocb;
#define IOFUNC_OCB_T struct _iofunc_ocb
#define RESMGR_OCB_T struct _iofunc_ocb
#include <sys/dispatch.h>
#include <sys/iofunc.h>

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static int sequence, pending, action;
static char snapshot[160] = "starting\n";

static int read_stop(resmgr_context_t *ctx, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int err = iofunc_read_verify(ctx, msg, ocb, NULL);
    if (err)
        return err;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE || ocb->offset < 0)
        return EINVAL;
    char copy[sizeof snapshot];
    pthread_mutex_lock(&lock);
    memcpy(copy, snapshot, sizeof copy);
    pthread_mutex_unlock(&lock);
    size_t off = (size_t)ocb->offset;
    size_t n = strlen(copy);
    n = off >= n ? 0 : n - off;
    if (n > msg->i.nbytes)
        n = msg->i.nbytes;
    if (n && MsgReply(ctx->rcvid, (int)n, copy + off, n) == 0)
        ocb->offset += n;
    if (n)
        return _RESMGR_NOREPLY;
    _IO_SET_READ_NBYTES(ctx, 0);
    return _RESMGR_NPARTS(0);
}

static int choose(resmgr_context_t *ctx, io_write_t *msg, RESMGR_OCB_T *ocb) {
    int err = iofunc_write_verify(ctx, msg, ocb, NULL);
    if (err)
        return err;
    char buf[40], step[40], crash[40];
    size_t n = msg->i.nbytes;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE || !n || n >= sizeof buf)
        return EINVAL;
    if (resmgr_msgread(ctx, buf, n, sizeof msg->i) != (int)n)
        return EIO;
    if (memchr(buf, 0, n))
        return EINVAL;
    buf[n] = 0;
    if (buf[n - 1] == '\n')
        buf[n - 1] = 0;
    pthread_mutex_lock(&lock);
    snprintf(step, sizeof step, "%d step", sequence);
    snprintf(crash, sizeof crash, "%d crash", sequence);
    if (!pending || (strcmp(buf, step) && strcmp(buf, crash)))
        err = EINVAL;
    else {
        action = !strcmp(buf, crash);
        pending = 0;
        snprintf(snapshot, sizeof snapshot, "running\n");
        pthread_cond_signal(&changed);
    }
    pthread_mutex_unlock(&lock);
    if (err)
        return err;
    _IO_SET_WRITE_NBYTES(ctx, n);
    return _RESMGR_NPARTS(0);
}

static void *serve(void *p) {
    dispatch_context_t *ctx = dispatch_context_alloc(p);
    CHECK(ctx);
    for (;;) {
        dispatch_context_t *got = dispatch_block(ctx);
        if (!got && errno == EINTR)
            continue;
        CHECK(got);
        ctx = got;
        dispatch_handler(ctx);
    }
    return NULL;
}

void dt_control_start(void) {
    static resmgr_connect_funcs_t connect;
    static resmgr_io_funcs_t io;
    static iofunc_attr_t attr;
    char path[80];
    snprintf(path, sizeof path, "/dev/doubletake-%d", getpid());
    dispatch_t *d = dispatch_create();
    CHECK(d);
    resmgr_attr_t opts = {.nparts_max = 1, .msg_max_size = 2048};
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect, _RESMGR_IO_NFUNCS, &io);
    io.read = read_stop;
    io.write = choose;
    iofunc_attr_init(&attr, S_IFCHR | 0600, NULL, NULL);
    CHECK(resmgr_attach(d, &opts, path, _FTYPE_ANY, 0, &connect, &io, &attr) >= 0);
    pthread_t tid;
    CHECK(pthread_create(&tid, NULL, serve, d) == 0);
    fprintf(stderr, "Control %s\n", path);
}

int dt_decide(int attempt, const char *point, int effects) {
    struct timespec until;
    CHECK(clock_gettime(CLOCK_REALTIME, &until) == 0);
    until.tv_sec += 45;
    pthread_mutex_lock(&lock);
    pending = 1;
    snprintf(snapshot, sizeof snapshot, "%d attempt=%d gate=%s effects=%d\n", ++sequence, attempt, point,
             effects);
    int rc = 0;
    while (pending && !rc)
        rc = pthread_cond_timedwait(&changed, &lock, &until);
    pending = 0;
    pthread_mutex_unlock(&lock);
    if (rc) {
        errno = rc;
        dt_fail("control timeout");
    }
    return action;
}
