/* Additional correctness tests (written by the team, not part of the starter).
 * Build: make check   (needs bin/loggen for the child-process tests). */
#define _POSIX_C_SOURCE 200809L
#include "lab.h"
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int failures, checks;
#define CHECK(x) do { checks++; if(!(x)){ fprintf(stderr,"  FAIL %s:%d: %s\n",__func__,__LINE__,#x); failures++; } } while(0)
#define RUN(t) do { int f0=failures; t(); fprintf(stderr,"%-34s %s\n",#t,failures==f0?"ok":"FAILED"); } while(0)

static Record mk(int server,const char *sev,const char *svc,const char *msg,int seq){
    Record r; memset(&r,0,sizeof r); r.server=server;
    snprintf(r.severity,sizeof r.severity,"%s",sev); snprintf(r.service,sizeof r.service,"%s",svc);
    snprintf(r.message,sizeof r.message,"%s",msg); snprintf(r.timestamp,sizeof r.timestamp,"%d",seq);
    return r;
}
static int seq_of(const Record *r){ return atoi(r->timestamp); }
static void msleep(int ms){ struct timespec t={ms/1000,(long)(ms%1000)*1000000L}; nanosleep(&t,NULL); }

/* ---------------------------------------------------------------- queue */

/* Scheduling policy: 3 high then 1 normal while both lanes are non-empty,
 * FIFO inside each lane, streak reset when only one lane has data. */
static void test_priority_pattern(void){
    Queue q; Record r;
    CHECK(queue_init(&q,16)==0);
    /* normal N1..N4, high H1..H8 (WARN and ERROR both count as high) */
    for(int i=1;i<=4;i++){ Record x=mk(1,i%2?"INFO":"DEBUG","app","n",100+i); CHECK(queue_push(&q,&x)); }
    for(int i=1;i<=8;i++){ Record x=mk(1,i%2?"ERROR":"WARN","app","h",200+i); CHECK(queue_push(&q,&x)); }
    const int want[]={201,202,203,101,204,205,206,102,207,208,103,104};
    /* after H8, only normal lane remains: 103,104 */
    for(int i=0;i<12;i++){ CHECK(queue_pop(&q,&r)); CHECK(seq_of(&r)==want[i]); }
    CHECK(q.count==0 && q.high_streak==0);
    /* streak reset: two high pops with only high present, then a normal
     * arrives -> three more highs may precede it. */
    for(int i=0;i<6;i++){ Record x=mk(1,"ERROR","app","h",300+i); CHECK(queue_push(&q,&x)); }
    CHECK(queue_pop(&q,&r) && seq_of(&r)==300);
    CHECK(queue_pop(&q,&r) && seq_of(&r)==301);
    CHECK(q.high_streak==0);
    Record x=mk(1,"INFO","app","n",400); CHECK(queue_push(&q,&x));
    const int want2[]={302,303,304,400,305};
    for(int i=0;i<5;i++){ CHECK(queue_pop(&q,&r)); CHECK(seq_of(&r)==want2[i]); }
    /* lowercase / unknown severities are normal priority */
    Record lo=mk(1,"error","app","n",500), hi=mk(1,"ERROR","app","h",501);
    CHECK(queue_push(&q,&lo)); CHECK(queue_push(&q,&hi));
    CHECK(queue_pop(&q,&r) && seq_of(&r)==501);
    CHECK(queue_pop(&q,&r) && seq_of(&r)==500);
    queue_close(&q); CHECK(queue_pop(&q,&r)==0); queue_destroy(&q);
}

/* One lane may use the whole shared capacity; the total never exceeds it. */
static void test_shared_capacity(void){
    Queue q; Record r;
    CHECK(queue_init(&q,4)==0);
    for(int i=0;i<4;i++){ Record x=mk(2,"WARN","a","m",i); CHECK(queue_push(&q,&x)); }
    CHECK(q.count==4 && q.lane_count[1]==4 && q.peak==4 && q.accepted==4);
    /* wrap-around inside one lane */
    for(int round=0;round<10;round++){
        CHECK(queue_pop(&q,&r) && seq_of(&r)==round);
        Record x=mk(2,"WARN","a","m",4+round); CHECK(queue_push(&q,&x));
        CHECK(q.count<=q.capacity);
    }
    CHECK(q.peak==4 && q.accepted==14);
    queue_close(&q);
    for(int i=10;i<14;i++) CHECK(queue_pop(&q,&r) && seq_of(&r)==i);
    CHECK(queue_pop(&q,&r)==0);
    queue_destroy(&q);
}

typedef struct { Queue *q; int id, n; _Atomic int done, result; } PArg;
static void *pusher(void *p){ PArg *a=p; a->result=1;
    for(int i=0;i<a->n;i++){ Record x=mk(a->id,(i%3==0)?"ERROR":"INFO","s","m",i); if(!queue_push(a->q,&x)){ a->result=0; break; } }
    a->done=1; return NULL; }
static void *popper(void *p){ PArg *a=p; Record r; a->result=queue_pop(a->q,&r); a->done=1; return NULL; }

/* Full queue: producer blocks (no busy wait) until a pop; close wakes it with 0.
 * Empty queue: consumer blocks until close and then returns 0. */
static void test_blocking_and_close(void){
    Queue q; Record r; pthread_t t;
    CHECK(queue_init(&q,2)==0);
    Record a=mk(1,"INFO","s","m",0); CHECK(queue_push(&q,&a)); CHECK(queue_push(&q,&a));
    PArg pa={&q,1,1,0,-1};
    pthread_create(&t,NULL,pusher,&pa); msleep(50);
    CHECK(pa.done==0);                         /* blocked on full queue */
    CHECK(queue_pop(&q,&r)); msleep(50);
    CHECK(pa.done==1 && pa.result==1);         /* woken by not_full */
    pthread_join(t,NULL);
    PArg pb={&q,1,1,0,-1};
    pthread_create(&t,NULL,pusher,&pb); msleep(50);
    CHECK(pb.done==0);
    queue_close(&q); pthread_join(t,NULL);
    CHECK(pb.result==0);                       /* closed while waiting: rejected */
    CHECK(q.accepted==3);
    CHECK(queue_push(&q,&a)==0);               /* closed: rejected */
    CHECK(queue_pop(&q,&r)&&queue_pop(&q,&r)); /* accepted records still drain */
    CHECK(queue_pop(&q,&r)==0);
    queue_destroy(&q);

    CHECK(queue_init(&q,3)==0);
    PArg c1={&q,0,0,0,-1}, c2={&q,0,0,0,-1}; pthread_t t1,t2;
    pthread_create(&t1,NULL,popper,&c1); pthread_create(&t2,NULL,popper,&c2); msleep(50);
    CHECK(!c1.done && !c2.done);               /* blocked on empty queue */
    queue_close(&q); pthread_join(t1,NULL); pthread_join(t2,NULL);
    CHECK(c1.result==0 && c2.result==0);       /* broadcast woke both */
    queue_destroy(&q);
}

/* Many producers and consumers on a tiny queue: every record exactly once,
 * per-producer FIFO inside each lane when consumed by a single thread. */
#define NP 8
#define PER 20000
static int seen[NP+1][PER];
static pthread_mutex_t seen_lock=PTHREAD_MUTEX_INITIALIZER;
static void *consumer(void *p){ Queue *q=p; Record r;
    while(queue_pop(q,&r)){ pthread_mutex_lock(&seen_lock); seen[r.server][seq_of(&r)]++; pthread_mutex_unlock(&seen_lock); }
    return NULL; }
static void test_contention(void){
    for(int cap=1;cap<=64;cap*=8){
        Queue q; CHECK(queue_init(&q,(size_t)cap)==0); memset(seen,0,sizeof seen);
        pthread_t pt[NP],ct[NP]; PArg pa[NP];
        for(int i=0;i<NP;i++) pthread_create(&ct[i],NULL,consumer,&q);
        for(int i=0;i<NP;i++){ pa[i]=(PArg){&q,i+1,PER,0,-1}; pthread_create(&pt[i],NULL,pusher,&pa[i]); }
        for(int i=0;i<NP;i++){ pthread_join(pt[i],NULL); CHECK(pa[i].result==1); }
        queue_close(&q);
        for(int i=0;i<NP;i++) pthread_join(ct[i],NULL);
        int bad=0; for(int s=1;s<=NP;s++) for(int i=0;i<PER;i++) bad+=seen[s][i]!=1;
        CHECK(bad==0);
        CHECK(q.accepted==(uint64_t)NP*PER && q.count==0 && q.peak<=(size_t)cap);
        queue_destroy(&q);
    }
    /* single consumer: FIFO per producer within each lane */
    Queue q; CHECK(queue_init(&q,5)==0);
    pthread_t pt[4]; PArg pa[4];
    for(int i=0;i<4;i++){ pa[i]=(PArg){&q,i+1,5000,0,-1}; pthread_create(&pt[i],NULL,pusher,&pa[i]); }
    int last[5][2]; for(int i=0;i<5;i++) last[i][0]=last[i][1]=-1;
    int order_ok=1,got=0; Record r;
    while(got<20000 && queue_pop(&q,&r)){ int lane=!strcmp(r.severity,"ERROR"); int s=seq_of(&r);
        if(s<=last[r.server][lane]) order_ok=0;
        last[r.server][lane]=s; got++; }
    for(int i=0;i<4;i++) pthread_join(pt[i],NULL);
    CHECK(order_ok && got==20000);
    queue_close(&q); CHECK(queue_pop(&q,&r)==0); queue_destroy(&q);
}

/* --------------------------------------------------------------- engine */

static int64_t fake_now;
static int64_t fake_clock(void *arg){ return *(int64_t*)arg; }
static void at(Engine *e,int64_t ns,int server,const char *sev,const char *svc,const char *msg){
    fake_now=ns; Record r=mk(server,sev,svc,msg,0); engine_process(e,&r);
}
#define SEC(x) ((int64_t)((x)*1e9))

/* Example from the handout: ERRORs at 0..4 -> alert at 4; 5 suppressed;
 * 64 is exactly 60 s after the alert -> a new alert is allowed. */
static void test_error_rule_and_cooldown(void){
    Engine e; CHECK(engine_init(&e,fake_clock,&fake_now)==0);
    for(int i=0;i<5;i++) at(&e,SEC(i),3,"ERROR","db","x");
    Rule *r=&e.server[2].rules[0];
    CHECK(r->alerts==1 && r->last_alert==SEC(4) && r->suppressed==0);
    at(&e,SEC(5),3,"ERROR","db","x");
    CHECK(r->alerts==1 && r->suppressed==1);
    CHECK(r->last_alert==SEC(4));             /* suppression does not extend cooldown */
    for(int i=0;i<4;i++) at(&e,SEC(60)+i,3,"ERROR","db","x");
    at(&e,SEC(64)-1,3,"ERROR","db","x");      /* 59.999999999 s after alert: suppressed */
    CHECK(r->alerts==1 && r->suppressed==2);
    at(&e,SEC(64),3,"ERROR","db","x");        /* exactly 60 s: new alert */
    CHECK(r->alerts==2 && r->last_alert==SEC(64) && r->suppressed==2);
    CHECK(e.server[2].errors==12 && e.server[2].total==12);
    for(int s=0;s<MAX_SERVERS;s++) if(s!=2) CHECK(e.server[s].total==0 && e.server[s].rules[0].alerts==0);
    engine_destroy(&e);
}

/* The window is (t-10s, t]: a match exactly 10 s old is outside. */
static void test_window_edge(void){
    Engine e; CHECK(engine_init(&e,fake_clock,&fake_now)==0);
    at(&e,SEC(0),1,"ERROR","a","x");
    for(int i=1;i<=3;i++) at(&e,SEC(i),1,"ERROR","a","x");
    at(&e,SEC(10),1,"ERROR","a","x");          /* 5 matches but first is exactly 10 s old */
    CHECK(e.server[0].rules[0].alerts==0 && e.server[0].rules[0].suppressed==0);
    at(&e,SEC(10)+1,1,"ERROR","a","x");        /* now 1,2,3,10,10+1ns: inside (0+1ns..] */
    CHECK(e.server[0].rules[0].alerts==1);
    CHECK(e.server[0].rules[0].count==5);      /* only threshold timestamps retained */
    /* LOGIN: 3 within (t-10,t]; exact 10 s boundary again */
    at(&e,SEC(100),2,"WARN","auth","Login failed");
    at(&e,SEC(105),2,"WARN","auth","Login failed");
    at(&e,SEC(110),2,"WARN","auth","Login failed");
    CHECK(e.server[1].rules[1].alerts==0);
    at(&e,SEC(110)+1,2,"WARN","auth","Login failed");
    CHECK(e.server[1].rules[1].alerts==1 && e.server[1].rules[1].count==3);
    engine_destroy(&e);
}

/* LOGIN needs exact severity, service and message; ERROR exact severity. */
static void test_rule_matching(void){
    Engine e; CHECK(engine_init(&e,fake_clock,&fake_now)==0);
    const char *bad[][3]={{"ERROR","auth","Login failed"},{"WARN","Auth","Login failed"},{"WARN","auth","login failed"},
                          {"WARN","auth","Login failed "},{"WARN","app","Login failed"},{"WARNING","auth","Login failed"}};
    for(int k=0;k<6;k++) for(int i=0;i<3;i++) at(&e,SEC(i),4,bad[k][0],bad[k][1],bad[k][2]);
    CHECK(e.server[3].rules[1].alerts==0 && e.server[3].rules[1].count==0);
    CHECK(e.server[3].errors==3 && e.server[3].warns==12 && e.server[3].total==18);
    for(int i=0;i<10;i++) at(&e,SEC(i),5,"error","x","y");
    CHECK(e.server[4].errors==0 && e.server[4].rules[0].alerts==0);
    for(int i=0;i<3;i++) at(&e,SEC(50),6,"WARN","auth","Login failed");   /* equal timestamps */
    CHECK(e.server[5].rules[1].alerts==1 && e.server[5].warns==3);
    /* servers are independent */
    for(int i=0;i<5;i++){ at(&e,SEC(200),7,"ERROR","a","x"); at(&e,SEC(200),8,"ERROR","a","x"); }
    CHECK(e.server[6].rules[0].alerts==1 && e.server[7].rules[0].alerts==1);
    engine_destroy(&e);
}

/* Per-server locks: concurrent updates keep exact counters. */
typedef struct { Engine *e; int id; } EArg;
static void *engine_hammer(void *p){ EArg *a=p;
    for(int i=0;i<50000;i++){ Record r=mk(1+(i+a->id)%MAX_SERVERS,i%2?"WARN":"INFO","svc","m",0); engine_process(a->e,&r); }
    return NULL; }
static void test_engine_concurrency(void){
    Engine e; CHECK(engine_init(&e,NULL,NULL)==0);
    pthread_t t[8]; EArg a[8];
    for(int i=0;i<8;i++){ a[i]=(EArg){&e,i}; pthread_create(&t[i],NULL,engine_hammer,&a[i]); }
    for(int i=0;i<8;i++) pthread_join(t[i],NULL);
    uint64_t total=0,warns=0; for(int s=0;s<MAX_SERVERS;s++){ total+=e.server[s].total; warns+=e.server[s].warns; }
    CHECK(total==400000 && warns==200000);
    for(int s=0;s<MAX_SERVERS;s++) CHECK(e.server[s].total==40000);
    engine_destroy(&e);
}

/* ---------------------------------------------------------------- audit */

/* Run the audit child with stdout redirected to a temp file. */
static int out_fd=-1, saved_stdout=-1;
static char out_path[]="/tmp/oslab_auditXXXXXX";
static void capture_begin(void){
    fflush(stdout); int fd=mkstemp(out_path); saved_stdout=dup(1); dup2(fd,1); close(fd); out_fd=1;
}
static char *capture_end(void){
    fflush(stdout); dup2(saved_stdout,1); close(saved_stdout);
    FILE *f=fopen(out_path,"r"); static char buf[1<<20]; size_t n=f?fread(buf,1,sizeof buf-1,f):0; buf[n]=0;
    if(f) fclose(f);
    unlink(out_path); strcpy(out_path,"/tmp/oslab_auditXXXXXX"); return buf;
}
static int count_lines(const char *s,const char *prefix){ int n=0; size_t l=strlen(prefix);
    for(const char *p=s;*p;){ if(!strncmp(p,prefix,l)) n++; const char *nl=strchr(p,'\n'); if(!nl) break; p=nl+1; } return n; }

typedef struct { Audit *a; int id; int ok; } AArg;
static void *alert_sender(void *p){ AArg *x=p; x->ok=1;
    for(int i=0;i<500;i++){ Alert ev={1+(x->id+i)%MAX_SERVERS,i%2,(int64_t)x->id*1000000+i}; if(audit_send(x->a,&ev)) x->ok=0; }
    return NULL; }

/* 8 threads x 500 events through the pipe concurrently: every event
 * arrives intact exactly once, one line per event. */
static void test_audit_concurrent(void){
    Audit a; capture_begin();
    int rc=audit_start(&a);
    pthread_t t[8]; AArg x[8];
    for(int i=0;i<8;i++){ x[i]=(AArg){&a,i,0}; pthread_create(&t[i],NULL,alert_sender,&x[i]); }
    for(int i=0;i<8;i++) pthread_join(t[i],NULL);
    int fin=audit_finish(&a);
    char *out=capture_end();
    CHECK(rc==0 && fin==0 && atomic_load(&a.failed)==0);
    for(int i=0;i<8;i++) CHECK(x[i].ok);
    CHECK(count_lines(out,"ALERT server=")==4000);
    CHECK(count_lines(out,"ALERT server=1 rule=ERROR time_ns=0\n")==1);
    CHECK(strstr(out,"ALERT server=7 rule=LOGIN time_ns=7000499\n")!=NULL);
    CHECK(a.fd==-1 && a.pid==-1);
}

/* One event written byte by byte (short reads in the child) and a second
 * one split 5+11 bytes: both reassembled correctly. */
static void test_audit_fragmented(void){
    Audit a; capture_begin();
    CHECK(audit_start(&a)==0);
    Alert ev={7,1,123456789012LL}; const char *p=(const char*)&ev;
    for(size_t i=0;i<sizeof ev;i++){ CHECK(write(a.fd,p+i,1)==1); msleep(2); }
    Alert ev2={10,0,42}; p=(const char*)&ev2;
    CHECK(write(a.fd,p,5)==5); msleep(20); CHECK(write(a.fd,p+5,sizeof ev2-5)==(ssize_t)(sizeof ev2-5));
    int fin=audit_finish(&a); char *out=capture_end();
    CHECK(fin==0);
    CHECK(!strcmp(out,"ALERT server=7 rule=LOGIN time_ns=123456789012\nALERT server=10 rule=ERROR time_ns=42\n"));
}

/* Truncated event at EOF and invalid events are failures. */
static void test_audit_truncated_invalid(void){
    Audit a; capture_begin();
    CHECK(audit_start(&a)==0);
    Alert ok={1,0,1}; CHECK(audit_send(&a,&ok)==0);
    CHECK(write(a.fd,&ok,7)==7);                       /* half an event, then EOF */
    int fin=audit_finish(&a); char *out=capture_end();
    CHECK(fin!=0 && atomic_load(&a.failed));
    CHECK(count_lines(out,"ALERT")==1);
    capture_begin(); CHECK(audit_start(&a)==0);
    Alert bad={11,0,1}, bad2={1,2,1};
    CHECK(audit_send(&a,&bad)==0); CHECK(audit_send(&a,&bad2)==0); CHECK(audit_send(&a,&ok)==0);
    fin=audit_finish(&a); out=capture_end();
    CHECK(fin!=0);
    CHECK(count_lines(out,"ALERT")==1);                /* invalid events never printed */
}

/* Reader died: write fails with EPIPE (SIGPIPE ignored), failed flag set. */
static void test_audit_epipe(void){
    signal(SIGPIPE,SIG_IGN);
    Audit a; CHECK(audit_start(&a)==0);
    kill(a.pid,SIGKILL); msleep(50);
    Alert ev={1,0,1};
    CHECK(audit_send(&a,&ev)!=0);
    CHECK(atomic_load(&a.failed)==1);
    CHECK(audit_finish(&a)!=0);                        /* abnormal child exit reported */
    signal(SIGPIPE,SIG_DFL);
}

/* ------------------------------------------------------------- children */

static int no_zombies(void){ int st; pid_t r=waitpid(-1,&st,WNOHANG); return r==-1 && errno==ECHILD; }
static int cb_count(void *p,const Record *r){ (void)r; __atomic_add_fetch((int*)p,1,__ATOMIC_SEQ_CST); return 1; }

static void test_children_normal(void){
    int port, n=0; Input *in=input_open(3,&port); CHECK(in!=NULL);
    Children c; CHECK(children_spawn(&c,3,port,250,0,9)==0);
    CHECK(c.n==3); for(int i=0;i<3;i++) CHECK(c.pid[i]>0);
    CHECK(input_start(in,cb_count,&n)==0);
    for(int i=0;i<500 && !input_done(in);i++) msleep(10);
    CHECK(input_done(in) && !input_failed(in));
    for(int i=0;i<100;i++){ children_poll(&c); if(!c.pid[0]&&!c.pid[1]&&!c.pid[2]) break; msleep(10); }
    children_join(&c); join_input(in); input_free(in);
    CHECK(c.failed==0 && n==750);
    CHECK(no_zombies());
}

static void test_children_stop(void){
    int port, n=0; Input *in=input_open(4,&port); CHECK(in!=NULL);
    Children c; CHECK(children_spawn(&c,4,port,1000000,1000,1)==0);
    CHECK(input_start(in,cb_count,&n)==0);
    msleep(200); children_poll(&c); CHECK(c.failed==0);
    children_stop(&c); stop_input(in);
    children_join(&c); join_input(in); input_free(in);
    CHECK(c.failed==0);                                /* requested shutdown: not a failure */
    CHECK(n>0 && n<4000000);
    CHECK(no_zombies());
}

static void test_children_failure(void){
    /* a port nobody listens on: generators exit with status 1 */
    int s=socket(AF_INET,SOCK_STREAM,0); struct sockaddr_in a={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    socklen_t l=sizeof a; bind(s,(struct sockaddr*)&a,sizeof a); getsockname(s,(struct sockaddr*)&a,&l); int port=ntohs(a.sin_port); close(s);
    Children c; CHECK(children_spawn(&c,2,port,10,0,1)==0);
    for(int i=0;i<200 && !c.failed;i++){ children_poll(&c); msleep(5); }
    CHECK(c.failed==1);
    children_stop(&c); children_join(&c);
    CHECK(c.failed==1);                                /* earlier failure preserved */
    CHECK(no_zombies());
    Children d; CHECK(children_spawn(&d,0,port,1,0,1)!=0);   /* invalid count */
    CHECK(d.n==0);
}

int main(void){
    if(access("./bin/loggen",X_OK)){ fprintf(stderr,"run from the project directory after make\n"); return 2; }
    RUN(test_priority_pattern);
    RUN(test_shared_capacity);
    RUN(test_blocking_and_close);
    RUN(test_contention);
    RUN(test_error_rule_and_cooldown);
    RUN(test_window_edge);
    RUN(test_rule_matching);
    RUN(test_engine_concurrency);
    RUN(test_audit_concurrent);
    RUN(test_audit_fragmented);
    RUN(test_audit_truncated_invalid);
    RUN(test_audit_epipe);
    RUN(test_children_normal);
    RUN(test_children_stop);
    RUN(test_children_failure);
    fprintf(stderr,"%d checks, %d failed\n",checks,failures);
    return failures ? 1 : 0;
}
