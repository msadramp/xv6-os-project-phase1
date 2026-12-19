#define _POSIX_C_SOURCE 200809L
#include "lab.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Implement all marked TODO regions. Provided functions and signatures are fixed. */
int queue_init(Queue *q,size_t capacity){
/* STUDENT_BEGIN queue_init */
    /* Two circular arrays (one per lane) of `capacity` slots each.  The
     * shared logical capacity is enforced through q->count, so neither lane
     * reserves space: a single lane may hold all `capacity` records. */
    if(!q || capacity==0) return -1;
    memset(q,0,sizeof *q);
    q->capacity=capacity;
    q->items[0]=calloc(capacity,sizeof(Record));
    q->items[1]=calloc(capacity,sizeof(Record));
    if(!q->items[0] || !q->items[1]) goto fail_mem;
    if(pthread_mutex_init(&q->lock,NULL)) goto fail_mem;
    if(pthread_cond_init(&q->not_empty,NULL)) goto fail_lock;
    if(pthread_cond_init(&q->not_full,NULL)) goto fail_empty;
    return 0;
fail_empty:
    pthread_cond_destroy(&q->not_empty);
fail_lock:
    pthread_mutex_destroy(&q->lock);
fail_mem:
    free(q->items[0]); free(q->items[1]);
    q->items[0]=q->items[1]=NULL;
    return -1;
/* STUDENT_END queue_init */
}
int queue_push(Queue *q,const Record *r){
/* STUDENT_BEGIN queue_push */
    /* ERROR and WARN go to the high lane (1), everything else to lane 0. */
    int lane=(!strcmp(r->severity,"ERROR") || !strcmp(r->severity,"WARN")) ? 1 : 0;
    pthread_mutex_lock(&q->lock);
    while(q->count==q->capacity && !q->closed)        /* full: wait (no busy wait) */
        pthread_cond_wait(&q->not_full,&q->lock);
    if(q->closed){ pthread_mutex_unlock(&q->lock); return 0; }
    size_t tail=(q->head[lane]+q->lane_count[lane])%q->capacity;
    q->items[lane][tail]=*r;                           /* copy: caller's record is temporary */
    q->lane_count[lane]++;
    q->count++;
    q->accepted++;
    if(q->count>q->peak) q->peak=q->count;
    pthread_cond_signal(&q->not_empty);
    pthread_mutex_unlock(&q->lock);
    return 1;
/* STUDENT_END queue_push */
}
int queue_pop(Queue *q,Record *r){
/* STUDENT_BEGIN queue_pop */
    pthread_mutex_lock(&q->lock);
    while(q->count==0 && !q->closed)                  /* empty and open: wait */
        pthread_cond_wait(&q->not_empty,&q->lock);
    if(q->count==0){ pthread_mutex_unlock(&q->lock); return 0; }  /* closed and drained */
    int lane;
    if(q->lane_count[0] && q->lane_count[1]){
        /* Both lanes non-empty: at most HIGH_BURST high records in a row,
         * then one normal record (prevents starvation of the normal lane). */
        if(q->high_streak<HIGH_BURST){ lane=1; q->high_streak++; }
        else { lane=0; q->high_streak=0; }
    } else {
        lane=q->lane_count[1] ? 1 : 0;
        q->high_streak=0;                              /* only one lane: reset streak */
    }
    *r=q->items[lane][q->head[lane]];
    q->head[lane]=(q->head[lane]+1)%q->capacity;
    q->lane_count[lane]--;
    q->count--;
    pthread_cond_signal(&q->not_full);
    pthread_mutex_unlock(&q->lock);
    return 1;
/* STUDENT_END queue_pop */
}
void queue_close(Queue *q){
/* STUDENT_BEGIN queue_close */
    pthread_mutex_lock(&q->lock);
    q->closed=1;
    pthread_cond_broadcast(&q->not_empty);   /* consumers: drain, then return 0 */
    pthread_cond_broadcast(&q->not_full);    /* producers: stop waiting, return 0 */
    pthread_mutex_unlock(&q->lock);
/* STUDENT_END queue_close */
}
void queue_destroy(Queue *q){
/* STUDENT_BEGIN queue_destroy */
    /* Only called after every producer and consumer has finished. */
    pthread_cond_destroy(&q->not_full);
    pthread_cond_destroy(&q->not_empty);
    pthread_mutex_destroy(&q->lock);
    free(q->items[0]); free(q->items[1]);
    q->items[0]=q->items[1]=NULL;
/* STUDENT_END queue_destroy */
}
int engine_init(Engine *e,Clock clock,void *arg){
/* STUDENT_BEGIN engine_init */
    if(!e) return -1;
    memset(e->server,0,sizeof e->server);
    e->clock=clock ? clock : monotonic_ns;
    e->clock_arg=arg;
    e->audit=NULL;
    for(int i=0;i<MAX_SERVERS;i++){
        if(pthread_mutex_init(&e->lock[i],NULL)){
            while(--i>=0) pthread_mutex_destroy(&e->lock[i]);   /* unwind */
            return -1;
        }
    }
    return 0;
/* STUDENT_END engine_init */
}
/* Caller holds the corresponding server lock. */
static int rule_update(Rule *r,unsigned k,int64_t t){
/* STUDENT_BEGIN rule_update */
    /* k = threshold (5 for ERROR, 3 for LOGIN).  recent[] keeps only the
     * last k match times (oldest first), so memory is O(threshold). */
    if(k==0 || k>sizeof r->recent/sizeof r->recent[0]) return 0;
    if(r->count<k) r->recent[r->count++]=t;
    else {
        memmove(&r->recent[0],&r->recent[1],(k-1)*sizeof r->recent[0]);
        r->recent[k-1]=t;
    }
    /* Threshold reached iff the k-th most recent match lies in (t-10s, t]. */
    if(r->count<k || r->recent[0]<=t-10*NS) return 0;
    if(r->has_alert && t-r->last_alert<60*NS){        /* cooldown: suppress, do not extend */
        r->suppressed++;
        return 0;
    }
    r->has_alert=1;
    r->last_alert=t;
    r->alerts++;
    return 1;
/* STUDENT_END rule_update */
}
void engine_process(Engine *e,const Record *r){
/* STUDENT_BEGIN engine_process */
    if(r->server<1 || r->server>MAX_SERVERS) return;
    int i=r->server-1, fired[2]={0,0};
    int is_error=!strcmp(r->severity,"ERROR");
    int is_warn=!strcmp(r->severity,"WARN");
    int is_login=is_warn && !strcmp(r->service,"auth") && !strcmp(r->message,"Login failed");
    pthread_mutex_lock(&e->lock[i]);                   /* per-server lock only */
    int64_t t=e->clock(e->clock_arg);                  /* evaluated under the lock */
    Stats *s=&e->server[i];
    s->total++;
    if(is_error){ s->errors++; fired[0]=rule_update(&s->rules[0],5,t); }
    if(is_warn) s->warns++;
    if(is_login) fired[1]=rule_update(&s->rules[1],3,t);
    pthread_mutex_unlock(&e->lock[i]);
    /* Output happens strictly after the server lock has been released. */
    for(int k=0;k<2;k++){
        if(!fired[k]) continue;
        if(e->audit){
            Alert a; memset(&a,0,sizeof a);
            a.server=r->server; a.rule=k; a.time_ns=t;
            audit_send(e->audit,&a);                   /* sets audit->failed on error */
        } else {
            printf("ALERT server=%d rule=%s time_ns=%lld\n",r->server,k?"LOGIN":"ERROR",(long long)t);
            fflush(stdout);
        }
    }
/* STUDENT_END engine_process */
}
void engine_destroy(Engine *e){
/* STUDENT_BEGIN engine_destroy */
    for(int i=0;i<MAX_SERVERS;i++) pthread_mutex_destroy(&e->lock[i]);
/* STUDENT_END engine_destroy */
}
/* Fixed-size events are small enough for an atomic blocking pipe write.
 * The reader must still tolerate arbitrary short reads and EINTR. */
_Static_assert(sizeof(Alert) <= PIPE_BUF, "Alert must fit in PIPE_BUF");
static int audit_read_loop(int fd) {
/* STUDENT_BEGIN audit_read_loop */
    /* Rebuild fixed-size Alert events from a byte stream that may arrive in
     * arbitrary fragments.  Returns 0 on clean EOF at a message boundary,
     * nonzero on read error, truncated or invalid event, or output failure. */
    Alert ev; size_t got=0; int bad=0;
    for(;;){
        ssize_t n=read(fd,(char*)&ev+got,sizeof ev-got);
        if(n<0){ if(errno==EINTR) continue; return 1; }
        if(n==0) return (got!=0 || bad) ? 1 : 0;     /* EOF mid-event = truncated */
        got+=(size_t)n;
        if(got<sizeof ev) continue;
        got=0;
        if(ev.server<1 || ev.server>MAX_SERVERS || (ev.rule!=0 && ev.rule!=1) || ev.time_ns<0){
            fprintf(stderr,"audit: invalid alert event rejected\n");
            bad=1;                                     /* keep draining so writers never see EPIPE */
            continue;
        }
        if(printf("ALERT server=%d rule=%s time_ns=%lld\n",ev.server,ev.rule?"LOGIN":"ERROR",(long long)ev.time_ns)<0
           || fflush(stdout)==EOF) bad=1;
    }
/* STUDENT_END audit_read_loop */
}
int audit_start(Audit *a) {
/* STUDENT_BEGIN audit_start */
    if(!a) return -1;
    a->fd=-1; a->pid=-1; atomic_store(&a->failed,0);
    int p[2];
    if(pipe(p)<0) return -1;
    if(fcntl(p[0],F_SETFD,FD_CLOEXEC)<0 || fcntl(p[1],F_SETFD,FD_CLOEXEC)<0){
        close(p[0]); close(p[1]); return -1;
    }
    fflush(stdout); fflush(stderr);                    /* do not duplicate buffered output */
    pid_t pid=fork();
    if(pid<0){ close(p[0]); close(p[1]); return -1; }
    if(pid==0){
        /* Alert child: SIGINT/SIGTERM stay blocked (inherited), so only EOF
         * on the pipe ends it and no queued alert is lost on interruption. */
        close(p[1]);
        int rc=audit_read_loop(p[0]);
        close(p[0]);
        fflush(stdout);
        _exit(rc ? 1 : 0);
    }
    close(p[0]);                                       /* parent keeps only the write end */
    a->fd=p[1]; a->pid=pid;
    return 0;
/* STUDENT_END audit_start */
}
int audit_send(Audit *a, const Alert *event) {
/* STUDENT_BEGIN audit_send */
    if(!a || a->fd<0){ if(a) atomic_store(&a->failed,1); return -1; }
    for(;;){
        /* One write of sizeof(Alert) <= PIPE_BUF bytes is atomic on a
         * blocking pipe: concurrent events from several workers never mix. */
        ssize_t n=write(a->fd,event,sizeof *event);
        if(n<0 && errno==EINTR) continue;
        if(n==(ssize_t)sizeof *event) return 0;
        atomic_store(&a->failed,1);                   /* EPIPE (SIGPIPE ignored) or short write */
        return -1;
    }
/* STUDENT_END audit_send */
}
int audit_finish(Audit *a) {
/* STUDENT_BEGIN audit_finish */
    /* Called only after every processing worker has been joined. */
    if(!a) return -1;
    int bad=atomic_load(&a->failed);
    if(a->fd>=0){ if(close(a->fd)<0) bad=1; a->fd=-1; }   /* EOF for the child */
    if(a->pid>0){
        int st; pid_t r;
        while((r=waitpid(a->pid,&st,0))<0 && errno==EINTR){}
        if(r!=a->pid || !WIFEXITED(st) || WEXITSTATUS(st)!=0) bad=1;
        a->pid=-1;
    }
    if(bad) atomic_store(&a->failed,1);
    return bad ? -1 : 0;
/* STUDENT_END audit_finish */
}
void *worker(void *p){
/* STUDENT_BEGIN worker */
    WorkerArgs *w=p; Record r;
    while(queue_pop(w->queue,&r)){                     /* 0 only when closed and drained */
        if(w->delay_us) sleep_us(w->delay_us);         /* outside the queue lock */
        engine_process(w->engine,&r);
    }
    return NULL;
/* STUDENT_END worker */
}
int children_spawn(Children *c,int n,int port,int records,unsigned delay,unsigned seed){
/* STUDENT_BEGIN children_spawn */
    /* Encoding of c->pid[i]: >0 running and unreaped; <0 SIGTERM was sent by
     * children_stop (shutdown requested, exit status is not a failure);
     * 0 already reaped. */
    c->n=0; c->failed=0;
    for(int i=0;i<MAX_SERVERS;i++) c->pid[i]=0;
    if(n<1 || n>MAX_SERVERS){ c->failed=1; return -1; }
    char sport[16],srec[16],sdelay[16],sseed[16];
    snprintf(sport,sizeof sport,"%d",port);
    snprintf(srec,sizeof srec,"%d",records);
    snprintf(sdelay,sizeof sdelay,"%u",delay);
    snprintf(sseed,sizeof sseed,"%u",seed);
    fflush(stdout); fflush(stderr);
    for(int i=0;i<n;i++){
        char sid[16]; snprintf(sid,sizeof sid,"%d",i+1);
        pid_t pid=fork();
        if(pid<0){ c->failed=1; return -1; }           /* keep already spawned PIDs */
        if(pid==0){
            /* Restore default dispositions and unblock termination signals
             * before exec: the generator must remain stoppable. */
            signal(SIGINT,SIG_DFL); signal(SIGTERM,SIG_DFL); signal(SIGPIPE,SIG_DFL);
            sigset_t none; sigemptyset(&none);
            sigprocmask(SIG_SETMASK,&none,NULL);
            execl("./bin/loggen","loggen",sport,sid,srec,sdelay,sseed,(char*)NULL);
            _exit(127);                                /* exec failed */
        }
        c->pid[i]=pid; c->n=i+1;
    }
    return 0;
/* STUDENT_END children_spawn */
}
void children_poll(Children *c){
/* STUDENT_BEGIN children_poll */
    for(int i=0;i<c->n;i++){
        if(c->pid[i]==0) continue;
        pid_t pid=c->pid[i]>0 ? c->pid[i] : -c->pid[i];
        int st; pid_t r=waitpid(pid,&st,WNOHANG);     /* non-blocking */
        if(r==pid){
            if(c->pid[i]>0 && !(WIFEXITED(st) && WEXITSTATUS(st)==0)) c->failed=1;
            c->pid[i]=0;                               /* reaped */
        } else if(r<0 && errno!=EINTR){ c->pid[i]=0; c->failed=1; }
    }
/* STUDENT_END children_poll */
}
void children_stop(Children *c){
/* STUDENT_BEGIN children_stop */
    for(int i=0;i<c->n;i++){
        if(c->pid[i]>0){                               /* only unreaped children */
            kill(c->pid[i],SIGTERM);
            c->pid[i]=-c->pid[i];                      /* mark: shutdown requested */
        }
    }
/* STUDENT_END children_stop */
}
void children_join(Children *c){
/* STUDENT_BEGIN children_join */
    for(int i=0;i<c->n;i++){
        if(c->pid[i]==0) continue;
        pid_t pid=c->pid[i]>0 ? c->pid[i] : -c->pid[i];
        int st; pid_t r;
        while((r=waitpid(pid,&st,0))<0 && errno==EINTR){}
        if(r!=pid) c->failed=1;
        else if(c->pid[i]>0 && !(WIFEXITED(st) && WEXITSTATUS(st)==0)) c->failed=1;
        c->pid[i]=0;
    }
/* STUDENT_END children_join */
}
/* Provided callback adapter; queue_push copies the temporary input record. */
static int on_record(void *p,const Record *r){return queue_push(p,r);}
int run_project(int n,int workers,size_t capacity,int records,unsigned delay,unsigned seed,unsigned work_us){
/* STUDENT_BEGIN run_project */
    Queue q; Engine e; Audit audit; Children ch; Input *in=NULL;
    pthread_t tid[64]; WorkerArgs wa;
    int q_ok=0,e_ok=0,audit_ok=0,input_started=0,spawned=0,nthreads=0;
    int failed=0,interrupted=0;
    audit.fd=-1; audit.pid=-1; atomic_init(&audit.failed,0);
    memset(&ch,0,sizeof ch);
    if(workers<1) workers=1;
    if(workers>64) workers=64;

    /* 1. Signals first: block SIGINT/SIGTERM in every thread and child we
     *    create (they are consumed synchronously with sigtimedwait), and
     *    ignore SIGPIPE so a dead audit reader yields EPIPE instead. */
    sigset_t stopset; sigemptyset(&stopset);
    sigaddset(&stopset,SIGINT); sigaddset(&stopset,SIGTERM);
    if(pthread_sigmask(SIG_BLOCK,&stopset,NULL)){ fprintf(stderr,"error: signal mask\n"); return 1; }
    struct sigaction ign; memset(&ign,0,sizeof ign);
    ign.sa_handler=SIG_IGN; sigemptyset(&ign.sa_mask);
    sigaction(SIGPIPE,&ign,NULL);

    int64_t t0=monotonic_ns(NULL);

    /* 2. Queue and engine. */
    if(queue_init(&q,capacity)){ fprintf(stderr,"error: queue_init\n"); failed=1; goto cleanup; }
    q_ok=1;
    if(engine_init(&e,NULL,NULL)){ fprintf(stderr,"error: engine_init\n"); failed=1; goto cleanup; }
    e_ok=1;

    /* 3. Audit child before the listener and before any thread exists. */
    if(audit_start(&audit)){ fprintf(stderr,"error: audit_start\n"); failed=1; goto cleanup; }
    audit_ok=1;
    e.audit=&audit;

    /* 4. Listener (close-on-exec), then the generator children. */
    int port=0;
    in=input_open(n,&port);
    if(!in){ fprintf(stderr,"error: input_open\n"); failed=1; goto cleanup; }
    spawned=1;
    if(children_spawn(&ch,n,port,records,delay,seed)){
        fprintf(stderr,"error: children_spawn\n"); failed=1; goto cleanup;
    }

    /* 5. Processing workers, then the receiving side. */
    wa.queue=&q; wa.engine=&e; wa.delay_us=work_us;
    for(int i=0;i<workers;i++){
        if(pthread_create(&tid[i],NULL,worker,&wa)){ fprintf(stderr,"error: pthread_create\n"); failed=1; break; }
        nthreads++;
    }
    if(!failed){
        if(input_start(in,on_record,&q)){ fprintf(stderr,"error: input_start\n"); failed=1; }
        else input_started=1;
    }
    if(!failed){ fprintf(stderr,"READY\n"); fflush(stderr); }

    /* 6. Monitor: signals, end of input, input/child/audit failures. */
    while(!failed){
        struct timespec ts={0,20*1000*1000};
        int sig=sigtimedwait(&stopset,NULL,&ts);
        if(sig==SIGINT || sig==SIGTERM){ interrupted=1; break; }
        children_poll(&ch);
        const char *why=input_failed(in) ? "input failure"
                       : ch.failed ? "generator exited abnormally"
                       : atomic_load(&audit.failed) ? "alert process failure" : NULL;
        if(why){
            /* A group Ctrl+C kills the generators too; if a stop signal is
             * already pending, this is a requested shutdown, not a failure. */
            struct timespec zero={0,0};
            sig=sigtimedwait(&stopset,NULL,&zero);
            if(sig==SIGINT || sig==SIGTERM){ interrupted=1; break; }
            fprintf(stderr,"error: %s\n",why); failed=1; break;
        }
        if(input_done(in)) break;                      /* normal end of input */
    }

cleanup:
    /* 7. Ordered shutdown. */
    if(spawned && (interrupted || failed)){
        children_stop(&ch);
        stop_input(in);
    }
    if(input_started) join_input(in);                 /* workers still alive: blocked pushes drain */
    if(q_ok) queue_close(&q);
    for(int i=0;i<nthreads;i++) pthread_join(tid[i],NULL);
    if(spawned){
        children_join(&ch);
        /* After a requested stop (or a group Ctrl+C that also hit the
         * generators) child exit statuses are not failures. */
        if(ch.failed && !failed && !interrupted){ fprintf(stderr,"error: generator exited abnormally\n"); failed=1; }
        if(input_failed(in) && !failed && !interrupted){ fprintf(stderr,"error: input failure\n"); failed=1; }
    }
    if(audit_ok && audit_finish(&audit)){ fprintf(stderr,"error: alert process failed\n"); failed=1; }

    if(q_ok && e_ok){
        double sec=(double)(monotonic_ns(NULL)-t0)/1e9;
        struct rusage ru; double cpu=0; long rss=0;
        if(!getrusage(RUSAGE_SELF,&ru)){
            cpu=(double)ru.ru_utime.tv_sec+ru.ru_utime.tv_usec/1e6+(double)ru.ru_stime.tv_sec+ru.ru_stime.tv_usec/1e6;
            rss=ru.ru_maxrss;                          /* kilobytes on Linux */
        }
        print_summary(&q,&e,interrupted,failed,sec,cpu,rss);
    }
    if(in) input_free(in);                             /* safe: join_input done (or never started) */
    if(e_ok) engine_destroy(&e);
    if(q_ok) queue_destroy(&q);
    return failed ? 1 : 0;
/* STUDENT_END run_project */
}
