// cfstest -- test program for Part 3 (CFS scheduler, setnice).
// Build and run:   make clean; make qemu SCHEDULER=CFS CPUS=1
//                  $ cfstest                 (children with nice 0 0 5)
//                  $ cfstest -t 200 0 5 10   (custom duration / nice values)
// Run the same command on a kernel built with SCHEDULER=RR to compare.
//
// Each child sets its own nice value, waits for a common start tick, and
// then counts loop iterations for the same wall-clock duration. Under CFS
// the CPU time (and the counters) must be roughly proportional to the
// weights: nice 0 -> 1024, nice 5 -> 335, so the nice-0 child should do
// about 1024/335 = 3.06 times more work than the nice-5 child.
// Under Round Robin every child gets about the same share.
#include "kernel/types.h"
#include "kernel/param.h"
#include "user/user.h"
#include "user/pslib.h"

#define MAXCHILD 8

struct result {
  int idx;
  int pid;
  int weight;
  int rtime;    // CPU ticks during the test (measured by the kernel)
  uint64 count; // loop iterations done during the test
};

// print v/100 with two decimals, e.g. 306 -> "3.06"
static void
lb_fixed2(struct linebuf *lb, long v, int width)
{
  char tmp[32];
  struct linebuf t;
  lb_init(&t);
  lb_int(&t, v / 100, 0);
  lb_str(&t, ".", 0);
  if (v % 100 < 10)
    lb_str(&t, "0", 0);
  lb_int(&t, v % 100, 0);
  memmove(tmp, t.b, t.n);
  tmp[t.n] = 0;
  lb_str(lb, tmp, width);
}

int
main(int argc, char *argv[])
{
  int duration = 300, n = 0, i;
  int nices[MAXCHILD];
  struct result res[MAXCHILD];
  int fds[2];

  for (i = 1; i < argc; i++) {
    if (strcmp(argv[i], "-t") == 0 && i + 1 < argc) {
      duration = atoi(argv[++i]);
    } else if (n < MAXCHILD) {
      // atoi() does not understand '-', so handle negative values here
      nices[n++] = argv[i][0] == '-' ? -atoi(argv[i] + 1) : atoi(argv[i]);
    }
  }
  if (n == 0) { // default: the example from the project description
    nices[0] = 0;
    nices[1] = 0;
    nices[2] = 5;
    n = 3;
  }

#if defined(SCHED_CFS)
  printf("cfstest: scheduler = CFS");
#elif defined(SCHED_MLFQ)
  printf("cfstest: scheduler = MLFQ");
#else
  printf("cfstest: scheduler = RR");
#endif
  printf(", %d children, %d ticks\n", n, duration);
  printf("cfstest: note: shares only differ when there are more children than "
         "CPUs\n         (use CPUS=1, or e.g. 'cfstest 0 0 0 5 5 5' on 3 CPUs)\n");

  pipe(fds);
  int start = uptime() + 10; // common start tick
  int end = start + duration;

  for (i = 0; i < n; i++) {
    if (fork() == 0) {
      struct pinfo me;
      close(fds[0]);
      if (setnice(getpid(), nices[i]) < 0) {
        printf("cfstest: setnice(%d) failed\n", nices[i]);
        exit(1);
      }
      int now = uptime();
      if (start > now)
        pause(start - now); // everybody starts together
      pinfo_self(&me);
      int rt0 = me.rtime;
      uint64 count = 0;
      while (uptime() < end) {
        for (volatile int k = 0; k < 2000; k++) // one unit of work
          ;
        count++;
      }
      pinfo_self(&me);
      struct result r = { i, me.pid, me.weight, me.rtime - rt0, count };
      write(fds[1], &r, sizeof(r));
      exit(0);
    }
  }
  close(fds[1]);

  for (i = 0; i < n; i++) {
    struct result r;
    if (read(fds[0], &r, sizeof(r)) != sizeof(r)) {
      printf("cfstest: a child failed\n");
      exit(1);
    }
    res[r.idx] = r;
  }
  for (i = 0; i < n; i++)
    wait(0);

  long totalw = 0, totalt = 0;
  for (i = 0; i < n; i++) {
    totalw += res[i].weight;
    totalt += res[i].rtime;
  }

  printf("\nCHILD NICE WEIGHT CPU-TICKS  COUNT     SHARE%%  CFS-SHARE%%  "
         "RATIO(c0/ci)  CFS-RATIO\n");
  for (i = 0; i < n; i++) {
    struct linebuf lb;
    lb_init(&lb);
    lb_int(&lb, i, 6);
    lb_int(&lb, nices[i], 5);
    lb_int(&lb, res[i].weight, 7);
    lb_int(&lb, res[i].rtime, 11);
    lb_int(&lb, res[i].count, 10);
    lb_fixed2(&lb, totalt ? res[i].rtime * 10000 / totalt : 0, 8);
    lb_fixed2(&lb, res[i].weight * 10000 / totalw, 12);
    // how many times more work child 0 did than child i
    lb_fixed2(&lb, res[i].count ? (long)(res[0].count * 100 / res[i].count) : 0,
              14);
    lb_fixed2(&lb, (long)res[0].weight * 100 / res[i].weight, 0);
    lb_str(&lb, "\n", 0);
    lb_flush(&lb);
  }
  printf("cfstest: done\n");
  exit(0);
}
