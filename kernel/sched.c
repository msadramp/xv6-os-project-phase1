// sched.c -- scheduling POLICY for xv6 (which process runs next, and for
// how long).
//
// The scheduling MECHANISM (the scheduler loop, swtch, sched, yield, sleep,
// wakeup) stays in proc.c. proc.c calls the small hook functions below at
// the important moments of a process's life:
//
//   sched_proc_init()   a process slot was just allocated   (allocproc)
//   sched_wakeup()      a process went SLEEPING -> RUNNABLE  (wakeup, kkill)
//   sched_pick()        choose the next process to run       (scheduler)
//   sched_dispatch()    the chosen process is about to run   (scheduler)
//   sched_tick()        a timer interrupt arrived            (clockintr)
//   sched_should_yield() should the running process give up the CPU now?
//
// Which policy is compiled is decided by the Makefile (SCHEDULER=RR|MLFQ|CFS).
//
// Locking rules used in this file:
//   * Every field of struct proc is read/written with p->lock held.
//   * At most ONE p->lock is held at any moment, so two CPUs can never
//     deadlock by acquiring two process locks in opposite orders.
//   * rand_lock and cfs_lock are "leaf" locks: nothing else is ever
//     acquired while holding them, so they can be taken under p->lock.

#include "types.h"
#include "param.h"
#include "memlayout.h"
#include "riscv.h"
#include "spinlock.h"
#include "proc.h"
#include "defs.h"

extern struct proc proc[NPROC];
extern uint ticks;

// ======================================================================
// Pseudo-random numbers: Linear Congruential Generator (LCG)
//     x(n+1) = (a * x(n) + c) mod m
// with a = 1103515245, c = 12345, m = 2^31 (the classic ANSI C values).
//
// Why these constants? The Hull-Dobell theorem says an LCG has the
// maximum possible period (m, here about 2.1 billion numbers before
// repeating) if and only if:
//   1. c and m are coprime         -> c = 12345 is odd, m is a power of 2
//   2. a-1 is divisible by every prime factor of m (only 2)
//   3. a-1 is divisible by 4 if m is  -> a-1 = 1103515244 = 4 * 275878811
// m = 2^31 also makes "mod m" a cheap bit mask.
//
// Weakness of power-of-two moduli: the LOW bits are not random (bit 0
// simply alternates 0,1,0,1...). So we return bits 16..30, like glibc's
// rand(), before reducing to 0..99.
// ======================================================================
#ifdef SCHED_MLFQ // only the MLFQ (SJF level) needs random numbers
#define LCG_A 1103515245ULL
#define LCG_C 12345ULL
#define LCG_M (1ULL << 31)

static struct spinlock rand_lock; // several CPUs may ask for numbers
static uint64 rand_state = 1;     // the seed (fixed -> reproducible runs)

static uint
krand(void)
{
  uint r;
  acquire(&rand_lock);
  rand_state = (LCG_A * rand_state + LCG_C) % LCG_M;
  r = (rand_state >> 16) & 0x7fff; // 15 good bits: 0..32767
  release(&rand_lock);
  return r;
}

// Random integer in 0..99 (the tiny bias of 32768 % 100 is negligible).
static int
krand100(void)
{
  return krand() % 100;
}
#endif // SCHED_MLFQ

// ======================================================================
// CFS: nice -> weight table (the same table Linux uses). Each step of
// nice changes the weight by about 1.25x (~20-25% CPU share difference).
// ======================================================================
static const int nice_to_weight[40] = {
  /* -20 */ 88761, 71755, 56483, 46273, 36291,
  /* -15 */ 29154, 23254, 18705, 14949, 11916,
  /* -10 */ 9548,  7620,  6100,  4904,  3906,
  /*  -5 */ 3121,  2501,  1991,  1586,  1277,
  /*   0 */ 1024,  820,   655,   526,   423,
  /*   5 */ 335,   272,   215,   172,   137,
  /*  10 */ 110,   87,    70,    56,    45,
  /*  15 */ 36,    29,    23,    18,    15,
};

int
nice_weight(int nice)
{
  return nice_to_weight[nice - NICE_MIN];
}

// The smallest vruntime the scheduler has dispatched so far. It only
// grows (it is "monotonic"), like Linux's min_vruntime. New and waking
// processes are lifted up to it so they cannot monopolise the CPU.
static struct spinlock cfs_lock;
static uint64 cfs_min_vruntime;

static uint64
cfs_min(void)
{
  uint64 v;
  acquire(&cfs_lock);
  v = cfs_min_vruntime;
  release(&cfs_lock);
  return v;
}

// Called once at boot from procinit().
void
schedinit(void)
{
#ifdef SCHED_MLFQ
  initlock(&rand_lock, "rand");
#endif
  initlock(&cfs_lock, "cfs");
}

// A process slot was just allocated. Caller holds p->lock.
void
sched_proc_init(struct proc *p)
{
  p->rtime = 0;
  p->qticks = 0;
  p->slice = 0;

  // MLFQ: every new process starts in the lowest queue (FCFS).
  // (init and the shell are moved to Q_RR by userinit()/kfork().)
  // Reading 'ticks' without tickslock is deliberate: an aligned 32-bit
  // load is atomic on RISC-V, and taking tickslock while holding p->lock
  // would invert the tickslock -> p->lock order used by sys_pause and
  // could deadlock.
  p->queue = Q_FCFS;
  p->qentry = ticks;
  p->wait = 0;
  p->burst = DEFAULT_BURST;
  p->confidence = DEFAULT_CONFIDENCE;

  // CFS
  p->nice = 0;
  p->weight = NICE_0_WEIGHT;
  // New process: min_vruntime plus a small debit. Without the debit, a
  // stream of short-lived processes (fork, exit within one tick, so never
  // charged) always has a newcomer sitting exactly at min_vruntime, so
  // min_vruntime stops advancing and a woken process just above it (e.g.
  // init, which must reap zombies) starves. Found by usertests 'reparent'
  // with CPUS=1: zombies filled proc[] and fork() failed.
  p->vruntime = cfs_min() + CFS_START_DEBIT;
}

// p went SLEEPING -> RUNNABLE. Caller holds p->lock.
void
sched_wakeup(struct proc *p)
{
#ifdef SCHED_CFS
  // A process that slept a long time has a small vruntime; without this
  // it would hog the CPU until it "caught up" with everyone else.
  uint64 m = cfs_min();
  if (p->vruntime < m)
    p->vruntime = m;
#endif
  p->wait = 0; // waiting time counts only while RUNNABLE
}

// p was chosen and is about to run. Caller holds p->lock.
void
sched_dispatch(struct proc *p)
{
  p->qticks = 0; // fresh quantum / slice
  p->wait = 0;   // it is no longer waiting
}

// ======================================================================
// MLFQ
// ======================================================================
#ifdef SCHED_MLFQ

// Snapshot of one RUNNABLE process, taken while holding its lock.
struct cand {
  struct proc *p;
  int pid;
  int burst;
  int confidence;
  uint qentry;
};

// Choose the next process. Returns it with p->lock held, or 0.
static struct proc *
mlfq_pick(void)
{
  struct cpu *c = mycpu();
  struct proc *p;
  struct cand sjf[NPROC]; // RUNNABLE processes of level 1
  struct cand fcfs;       // best RUNNABLE process of level 2
  int nsjf, havefcfs, i, j;

retry:
  // ---- Level 0: Round Robin. Continue after the process this CPU ran
  // last, so every RR process gets its turn in circular order.
  for (i = 1; i <= NPROC; i++) {
    int idx = (c->rr_last + i) % NPROC;
    p = &proc[idx];
    acquire(&p->lock);
    if (p->state == RUNNABLE && p->queue == Q_RR) {
      c->rr_last = idx;
      return p; // lock still held
    }
    release(&p->lock);
  }

  // ---- Snapshot levels 1 and 2 (one lock at a time).
  nsjf = 0;
  havefcfs = 0;
  for (p = proc; p < &proc[NPROC]; p++) {
    acquire(&p->lock);
    if (p->state == RUNNABLE) {
      struct cand x = { p, p->pid, p->burst, p->confidence, p->qentry };
      if (p->queue == Q_SJF) {
        sjf[nsjf++] = x;
      } else if (p->queue == Q_FCFS) {
        // FCFS: earliest arrival in this queue; ties -> smaller pid.
        if (!havefcfs || x.qentry < fcfs.qentry ||
            (x.qentry == fcfs.qentry && x.pid < fcfs.pid)) {
          fcfs = x;
          havefcfs = 1;
        }
      }
    }
    release(&p->lock);
  }

  // ---- Level 1: approximate SJF with confidence.
  if (nsjf > 0) {
    // Insertion sort by (burst, pid): shortest estimated job first.
    for (i = 1; i < nsjf; i++) {
      struct cand x = sjf[i];
      for (j = i - 1; j >= 0 && (sjf[j].burst > x.burst ||
                                 (sjf[j].burst == x.burst && sjf[j].pid > x.pid));
           j--)
        sjf[j + 1] = sjf[j];
      sjf[j + 1] = x;
    }
    // Walk the sorted list. Each process wins if a random number 0..99 is
    // <= its confidence; otherwise try the next. The last always wins.
    for (i = 0; i < nsjf; i++) {
      if (i == nsjf - 1 || krand100() <= sjf[i].confidence)
        break;
    }
    p = sjf[i].p;
    acquire(&p->lock);
    if (p->state == RUNNABLE && p->queue == Q_SJF)
      return p;
    release(&p->lock); // it changed since the snapshot; decide again
    goto retry;
  }

  // ---- Level 2: FCFS.
  if (havefcfs) {
    p = fcfs.p;
    acquire(&p->lock);
    if (p->state == RUNNABLE && p->queue == Q_FCFS)
      return p;
    release(&p->lock);
    goto retry;
  }
  return 0; // nothing to run
}

// Aging, run by CPU 0 once per tick: count waiting time of RUNNABLE
// processes and promote those that waited AGING_THRESHOLD ticks.
static void
mlfq_age(void)
{
  struct proc *p;
  uint now = ticks;

  for (p = proc; p < &proc[NPROC]; p++) {
    acquire(&p->lock);
    if (p->state == RUNNABLE) {
      p->wait++;
      if (p->wait >= AGING_THRESHOLD && p->queue > Q_RR) {
        p->queue--;       // move up one level
        p->wait = 0;      // waiting count restarts
        p->qentry = now;  // new arrival time for this queue (FCFS order)
#ifdef SCHED_DEBUG
        printk("[aging] t=%d pid %d promoted to queue %d\n", now, p->pid,
               p->queue);
#endif
      }
    }
    release(&p->lock);
  }
}

// Is there a RUNNABLE process in a queue with higher priority than q?
static int
higher_runnable(int q)
{
  struct proc *p;
  int found = 0;
  for (p = proc; p < &proc[NPROC] && !found; p++) {
    acquire(&p->lock);
    if (p->state == RUNNABLE && p->queue < q)
      found = 1;
    release(&p->lock);
  }
  return found;
}
#endif // SCHED_MLFQ

// ======================================================================
// CFS
// ======================================================================
#ifdef SCHED_CFS

// Choose the RUNNABLE process with the smallest vruntime (ties -> smaller
// pid, so the choice is deterministic). A linear scan is fine because
// NPROC is only 64; Linux uses a red-black tree for O(log n).
// Returns it with p->lock held, or 0.
static struct proc *
cfs_pick(void)
{
  struct proc *p, *best;
  uint64 bestvr = 0;
  int bestpid = 0, totalw, slice;

retry:
  best = 0;
  totalw = 0;
  for (p = proc; p < &proc[NPROC]; p++) {
    acquire(&p->lock);
    if (p->state == RUNNABLE || p->state == RUNNING)
      totalw += p->weight; // all processes competing for CPUs
    if (p->state == RUNNABLE &&
        (best == 0 || p->vruntime < bestvr ||
         (p->vruntime == bestvr && p->pid < bestpid))) {
      best = p;
      bestvr = p->vruntime;
      bestpid = p->pid;
    }
    release(&p->lock);
  }
  if (best == 0)
    return 0;

  acquire(&best->lock);
  if (best->state != RUNNABLE) {
    release(&best->lock);
    goto retry;
  }

  // slice = max(min_gran, L * w / sum(w))   (integer arithmetic)
  slice = CFS_PERIOD * best->weight / totalw;
  if (slice < CFS_MIN_GRAN)
    slice = CFS_MIN_GRAN;
  best->slice = slice;

  // Advance min_vruntime (never backwards).
  acquire(&cfs_lock);
  if (best->vruntime > cfs_min_vruntime)
    cfs_min_vruntime = best->vruntime;
  release(&cfs_lock);
  return best;
}
#endif // SCHED_CFS

// Pick the next process (MLFQ / CFS). Returns it with p->lock held, or 0.
// (The RR scheduler keeps xv6's original loop in scheduler().)
struct proc *
sched_pick(void)
{
#if defined(SCHED_MLFQ)
  return mlfq_pick();
#elif defined(SCHED_CFS)
  return cfs_pick();
#else
  return 0;
#endif
}

// Called from clockintr() on EVERY CPU at each timer interrupt, with
// interrupts disabled. Since a CPU never takes an interrupt while holding
// a spinlock, acquiring p->lock here cannot deadlock with this CPU.
void
sched_tick(void)
{
  struct proc *p = myproc();

  if (p != 0) {
    acquire(&p->lock);
    if (p->state == RUNNING) {
      p->rtime++;
      p->qticks++;
#ifdef SCHED_CFS
      // vruntime += dt * 1024 / w, with dt = 1 tick, scaled by VRT_SCALE
      // BEFORE dividing so the integer division does not lose precision.
      p->vruntime += (uint64)NICE_0_WEIGHT * VRT_SCALE / p->weight;
#endif
#ifdef SCHED_DEBUG
      printk("[tick] cpu %d pid %d ran %d ticks of its quantum\n", cpuid(),
             p->pid, p->qticks);
#endif
    }
    release(&p->lock);
  }

#ifdef SCHED_MLFQ
  if (cpuid() == 0) // only one CPU counts global (waiting) time
    mlfq_age();
#endif
}

// After a timer interrupt: should the current process give up the CPU?
int
sched_should_yield(void)
{
  struct proc *p = myproc();
  int used;

  acquire(&p->lock);
  used = p->qticks;
#if defined(SCHED_MLFQ)
  int q = p->queue;
  release(&p->lock);
  if (q == Q_RR)
    return used >= RR_QUANTUM;
  if (q == Q_SJF && used >= SJF_QUANTUM)
    return 1; // time for a new SJF decision
  // FCFS (and SJF within its quantum) run until they block or finish,
  // unless a process in a higher queue is waiting.
  return higher_runnable(q);
#elif defined(SCHED_CFS)
  int limit = p->slice; // computed by cfs_pick() when p was dispatched
  release(&p->lock);
  return used >= limit;
#else
  release(&p->lock);
  return used >= RR_QUANTUM;
#endif
}
