// mlfqtest -- test program for Part 2 (MLFQ scheduler).
// Build and run:   make clean; make qemu SCHEDULER=MLFQ CPUS=1
//                  $ mlfqtest            (optional argument: window ticks)
//
// Three CPU-bound jobs, with the burst/confidence values of the example
// table in the project description:
//      P1: burst 10, confidence 80
//      P2: burst  8, confidence 60
//      P3: burst 12, confidence 90
//
// Expected behaviour with one CPU and aging threshold A (= 800 ticks):
//   t = 0     all jobs start in queue 3 (FCFS); the shell is in queue 1.
//             P1 arrived first, so FCFS runs P1 without preemption.
//   t ~ A     P2 and P3 have waited A ticks -> promoted to queue 2 (SJF).
//             They preempt P1 (higher queue). P1 now waits.
//   t ~ 2A    P1 has waited A ticks -> promoted to queue 2.
//   then      SJF decides every tick: sorted by burst P2(8) P1(10) P3(12);
//             P2 wins with prob 0.61, else P1 with prob 0.81, else P3, so
//             expected CPU shares are 61% / 31.6% / 7.4%.
//             Nobody reaches queue 1: each is picked often enough that its
//             waiting time keeps going back to 0.
//
// Every job prints an event line when it notices its queue changed, some
// jobs print ps snapshots at checkpoints, and at the end the parent
// compares the measured CPU shares with the expected ones.
#include "kernel/types.h"
#include "kernel/param.h"
#include "kernel/sched.h"
#include "user/user.h"
#include "user/pslib.h"

#define NJOB 3

struct job {
  char *name;
  int burst;
  int confidence;
};
static struct job jobs[NJOB] = {
  { "P1", 10, 80 },
  { "P2", 8, 60 },
  { "P3", 12, 90 },
};

struct result {
  int idx;
  int pid;
  int window_rtime; // ticks of CPU received during the measurement window
  int total_rtime;
  int final_queue;
};

static void
snapshot(int t0, int idx, char *why)
{
  struct linebuf lb;
  lb_init(&lb);
  lb_str(&lb, "\n[t=+", 0);
  lb_int(&lb, uptime() - t0, 0);
  lb_str(&lb, "] snapshot by ", 0);
  lb_str(&lb, jobs[idx].name, 0);
  lb_str(&lb, " -- ", 0);
  lb_str(&lb, why, 0);
  lb_str(&lb, "\n", 0);
  lb_flush(&lb);
  ps_print();
}

static void
child(int idx, int t0, int window, int wfd)
{
  int A = AGING_THRESHOLD;
  int mstart = t0 + 2 * A + 20; // all three jobs are in SJF by now
  int mend = mstart + window;
  int cp1 = t0 + A / 2;             // P1 prints: everyone still in FCFS
  int cp2 = t0 + A + A / 2;         // P2 prints: P2,P3 in SJF, P1 in FCFS
  // P2 prints: all in SJF. Printed BEFORE the measurement window: writing
  // to the console can block (sleep) while the UART drains, which would
  // make P2 miss SJF decisions and distort the measured shares.
  int cp3 = mstart - 10;
  int done1 = 0, done2 = 0, done3 = 0;
  int lastq = Q_FCFS, lastt = -1, rt0 = -1;
  struct pinfo me;
  struct linebuf lb;

  for (;;) {
    int t = uptime();
    if (t != lastt) { // once per tick that we observe while running
      lastt = t;
      pinfo_self(&me);
      if (me.queue != lastq) {
        lb_init(&lb);
        lb_str(&lb, "[t=+", 0);
        lb_int(&lb, t - t0, 0);
        lb_str(&lb, "] ", 0);
        lb_str(&lb, jobs[idx].name, 0);
        lb_str(&lb, " (pid ", 0);
        lb_int(&lb, me.pid, 0);
        lb_str(&lb, ") promoted: queue ", 0);
        lb_str(&lb, queuename(lastq), 0);
        lb_str(&lb, " -> ", 0);
        lb_str(&lb, queuename(me.queue), 0);
        lb_str(&lb, "\n", 0);
        lb_flush(&lb);
        lastq = me.queue;
      }
      if (idx == 0 && !done1 && t >= cp1) {
        done1 = 1;
        snapshot(t0, idx, "all jobs start in queue 3 (FCFS), sh in queue 1");
      }
      if (idx == 1 && !done2 && t >= cp2) {
        done2 = 1;
        snapshot(t0, idx, "P2,P3 aged into queue 2; P1 waits in queue 3");
      }
      if (idx == 1 && !done3 && t >= cp3) {
        done3 = 1;
        snapshot(t0, idx, "all jobs in queue 2 (SJF); compare RTIME");
      }
      if (rt0 < 0 && t >= mstart)
        rt0 = me.rtime; // exact: rtime cannot grow while we are not running
      if (t >= mend)
        break;
    }
    for (volatile int k = 0; k < 2000; k++) // burn CPU
      ;
  }

  struct result r = { idx, me.pid, me.rtime - rt0, me.rtime, me.queue };
  write(wfd, &r, sizeof(r));
  exit(0);
}

int
main(int argc, char *argv[])
{
  int window = argc > 1 ? atoi(argv[1]) : 300;
  int A = AGING_THRESHOLD;
  int fds[2], pids[NJOB], i;
  struct result res[NJOB];

#ifndef SCHED_MLFQ
  printf("mlfqtest: warning: this kernel was not built with SCHEDULER=MLFQ\n");
#endif
  printf("mlfqtest: aging threshold A = %d ticks, measurement window = %d "
         "ticks\n",
         A, window);
  printf("mlfqtest: note: run with CPUS=1; with 3 or more CPUs every job has "
         "its own CPU\n          and nothing has to be shared\n");
  printf("mlfqtest: expected run time about %d ticks (1 tick ~ 0.1 s)\n",
         2 * A + 20 + window);

  pipe(fds);
  int t0 = uptime();
  for (i = 0; i < NJOB; i++) {
    pids[i] = fork();
    if (pids[i] == 0) {
      close(fds[0]);
      child(i, t0, window, fds[1]);
    }
    setsjf(pids[i], jobs[i].burst, jobs[i].confidence);
  }
  close(fds[1]);

  for (i = 0; i < NJOB; i++) {
    struct result r;
    if (read(fds[0], &r, sizeof(r)) != sizeof(r))
      break;
    res[r.idx] = r;
  }
  for (i = 0; i < NJOB; i++)
    wait(0);

  // Expected shares (in units of 0.01%): walk the jobs sorted by burst;
  // a job wins with probability (confidence+1)/100, since the random
  // number 0..99 must be <= confidence; the last job gets what is left.
  int order[NJOB] = { 1, 0, 2 }; // sorted by burst: P2(8), P1(10), P3(12)
  int expect[NJOB], rem = 10000, total = 0;
  for (i = 0; i < NJOB; i++) {
    int j = order[i];
    expect[j] = (i == NJOB - 1) ? rem : rem * (jobs[j].confidence + 1) / 100;
    rem -= expect[j];
  }
  for (i = 0; i < NJOB; i++)
    total += res[i].window_rtime;

  printf("\n=== SJF level results (measurement window of %d ticks) ===\n",
         window);
  printf("JOB  PID  BURST  CONF  CPU-TICKS  MEASURED  EXPECTED  QUEUE\n");
  for (i = 0; i < NJOB; i++) {
    struct linebuf lb;
    int m = total ? res[i].window_rtime * 1000 / total : 0; // 0.1% units
    lb_init(&lb);
    lb_str(&lb, jobs[i].name, 5);
    lb_int(&lb, res[i].pid, 5);
    lb_int(&lb, jobs[i].burst, 7);
    lb_int(&lb, jobs[i].confidence, 6);
    lb_int(&lb, res[i].window_rtime, 11);
    lb_int(&lb, m / 10, 0);
    lb_str(&lb, ".", 0);
    lb_int(&lb, m % 10, 0);
    lb_str(&lb, (m / 10 < 10) ? "%     " : "%    ", 0);
    lb_int(&lb, expect[i] / 100, 0);
    lb_str(&lb, ".", 0);
    lb_int(&lb, (expect[i] % 100) / 10, 0);
    lb_str(&lb, (expect[i] / 100 < 10) ? "%     " : "%    ", 0);
    lb_str(&lb, queuename(res[i].final_queue), 0);
    lb_str(&lb, "\n", 0);
    lb_flush(&lb);
  }
  printf("mlfqtest: done\n");
  exit(0);
}
