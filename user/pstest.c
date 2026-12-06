// pstest -- test program for Part 1 (getprocs system call and ps).
//
// 1. Creates a small family of processes:
//      pstest ─┬─ child A : blocks reading an empty pipe -> SLEEPING
//              ├─ child B : busy loop                -> RUNNING/RUNNABLE
//              └─ child C : forks grandchild D, both sleep
//    and runs ps so you can compare with Ctrl+P.
// 2. Checks automatically that PID/PPID values are right.
// 3. Checks the edge cases: max smaller / larger than the number of
//    processes, max = 0, and invalid arguments (must return -1).
#include "kernel/types.h"
#include "kernel/param.h"
#include "user/user.h"
#include "user/pslib.h"

static struct pinfo buf[NPROC]; // global: user stack is only 4 KB
static int failures = 0;

static void
check(int ok, const char *what)
{
  printf("  [%s] %s\n", ok ? "PASS" : "FAIL", what);
  if (!ok)
    failures++;
}

// find pid in buf[0..n-1]; return index or -1
static int
find(int n, int pid)
{
  for (int i = 0; i < n; i++)
    if (buf[i].pid == pid)
      return i;
  return -1;
}

int
main(void)
{
  int me = getpid();
  int a, b, c, d = 0, n, i;
  int fds[2], blk[2];

  printf("pstest: my pid is %d\n", me);

  // ---- create the processes ----
  // Child A blocks on an empty pipe. (pause() is not used here: a process
  // in pause() is woken on every clock tick to re-check the time, so on a
  // single CPU it can briefly be RUNNABLE when the snapshot is taken.)
  pipe(blk);
  if ((a = fork()) == 0) {
    char ch;
    close(blk[1]);
    read(blk[0], &ch, 1); // never returns until killed: parent keeps blk[1]
    exit(0);
  }
  close(blk[0]);
  if ((b = fork()) == 0) {
    for (;;) // spin until killed
      ;
  }
  pipe(fds);
  if ((c = fork()) == 0) {
    int gd = fork();
    if (gd == 0) {
      pause(1000);
      exit(0);
    }
    write(fds[1], &gd, sizeof(gd)); // tell the test the grandchild's pid
    pause(1000);
    exit(0);
  }
  read(fds[0], &d, sizeof(d));
  close(fds[0]);
  close(fds[1]);
  pause(5); // let everybody reach its state

  printf("\n--- ps output (compare with Ctrl+P) ---\n");
  if (fork() == 0) {
    char *argv[] = { "ps", 0 };
    exec("ps", argv);
    printf("exec ps failed\n");
    exit(1);
  }
  wait(0);

  // ---- automatic checks ----
  printf("\n--- checks ---\n");
  n = getprocs(buf, NPROC);
  check(n >= 7, "getprocs(buf, NPROC) returns all processes (>= 7)");

  i = find(n, 1);
  check(i >= 0 && buf[i].ppid == 0, "init (pid 1) has ppid 0");
  i = find(n, me);
  check(i >= 0 && buf[i].state == RUNNING, "caller sees itself as RUNNING");
  check(i >= 0 && strcmp(buf[i].name, "pstest") == 0, "name is 'pstest'");
  i = find(n, a);
  check(i >= 0 && buf[i].ppid == me && buf[i].state == SLEEPING,
        "child A: ppid = pstest, state SLEEPING");
  i = find(n, b);
  check(i >= 0 && buf[i].ppid == me &&
            (buf[i].state == RUNNING || buf[i].state == RUNNABLE),
        "child B: ppid = pstest, state RUNNING/RUNNABLE");
  i = find(n, c);
  check(i >= 0 && buf[i].ppid == me, "child C: ppid = pstest");
  i = find(n, d);
  check(i >= 0 && buf[i].ppid == c, "grandchild D: ppid = child C");

  // max smaller than the number of processes
  int m = getprocs(buf, 2);
  check(m == 2, "getprocs(buf, 2) returns exactly 2");
  // max larger than the number of processes (and larger than NPROC)
  m = getprocs(buf, 1000);
  check(m == n, "getprocs(buf, 1000) returns the real count, not 1000");
  check(getprocs(buf, 0) == 0, "getprocs(buf, 0) returns 0");

  // invalid arguments
  check(getprocs(buf, -1) == -1, "getprocs(buf, -1) returns -1");
  check(getprocs(0, 5) == -1, "getprocs(NULL, 5) returns -1");
  check(getprocs((struct pinfo *)0x3fffffff000L, 5) == -1,
        "getprocs(<unmapped address>, 5) returns -1");

  // ---- clean up ----
  kill(a);
  kill(b);
  kill(c);
  kill(d); // D was reparented to init when C died, or dies here
  close(blk[1]);
  wait(0);
  wait(0);
  wait(0);

  if (failures == 0)
    printf("\npstest: ALL TESTS PASSED\n");
  else
    printf("\npstest: %d TEST(S) FAILED\n", failures);
  exit(failures != 0);
}
