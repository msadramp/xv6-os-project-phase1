// pslib.c -- process-table formatting helpers (see pslib.h).
#include "kernel/types.h"
#include "kernel/param.h"
#include "kernel/sched.h"
#include "user/user.h"
#include "user/pslib.h"

void
lb_init(struct linebuf *lb)
{
  lb->n = 0;
}

static void
lb_putc(struct linebuf *lb, char c)
{
  if (lb->n < sizeof(lb->b))
    lb->b[lb->n++] = c;
}

void
lb_str(struct linebuf *lb, const char *s, int width)
{
  int len = 0;
  for (; *s; s++, len++)
    lb_putc(lb, *s);
  for (; len < width; len++) // pad with spaces to the column width
    lb_putc(lb, ' ');
}

void
lb_int(struct linebuf *lb, long v, int width)
{
  char tmp[24];
  int i = 0, neg = v < 0;
  unsigned long u = neg ? -v : v;

  do {
    tmp[i++] = '0' + u % 10;
    u /= 10;
  } while (u);
  if (neg)
    tmp[i++] = '-';

  char out[24];
  int j = 0;
  while (i > 0) // digits were produced in reverse order
    out[j++] = tmp[--i];
  out[j] = 0;
  lb_str(lb, out, width);
}

void
lb_flush(struct linebuf *lb)
{
  write(1, lb->b, lb->n);
  lb->n = 0;
}

const char *
statename(int state)
{
  static const char *names[] = {
    [UNUSED] = "UNUSED",     [USED] = "USED",       [SLEEPING] = "SLEEPING",
    [RUNNABLE] = "RUNNABLE", [RUNNING] = "RUNNING", [ZOMBIE] = "ZOMBIE",
  };
  if (state < 0 || state >= sizeof(names) / sizeof(names[0]))
    return "???";
  return names[state];
}

const char *
queuename(int queue)
{
  static const char *names[] = { "1-RR", "2-SJF", "3-FCFS" };
  if (queue < 0 || queue >= MLFQ_NQUEUE)
    return "?";
  return names[queue];
}

void
ps_header(void)
{
  struct linebuf lb;
  lb_init(&lb);
  lb_str(&lb, "PID", 5);
  lb_str(&lb, "PPID", 6);
  lb_str(&lb, "STATE", 10);
  lb_str(&lb, "SIZE", 8);
#if defined(SCHED_MLFQ)
  lb_str(&lb, "QUEUE", 8);
  lb_str(&lb, "WAIT", 6);
  lb_str(&lb, "BURST", 7);
  lb_str(&lb, "CONF", 6);
  lb_str(&lb, "RTIME", 7);
#elif defined(SCHED_CFS)
  lb_str(&lb, "NICE", 6);
  lb_str(&lb, "WEIGHT", 8);
  lb_str(&lb, "VRUNTIME", 10);
  lb_str(&lb, "RTIME", 7);
#endif
  lb_str(&lb, "NAME\n", 0);
  lb_flush(&lb);
}

void
ps_line(struct pinfo *pi)
{
  struct linebuf lb;
  lb_init(&lb);
  lb_int(&lb, pi->pid, 5);
  lb_int(&lb, pi->ppid, 6);
  lb_str(&lb, statename(pi->state), 10);
  lb_int(&lb, pi->sz, 8);
#if defined(SCHED_MLFQ)
  lb_str(&lb, queuename(pi->queue), 8);
  lb_int(&lb, pi->wait, 6);
  lb_int(&lb, pi->burst, 7);
  lb_int(&lb, pi->confidence, 6);
  lb_int(&lb, pi->rtime, 7);
#elif defined(SCHED_CFS)
  lb_int(&lb, pi->nice, 6);
  lb_int(&lb, pi->weight, 8);
  lb_int(&lb, pi->vruntime / VRT_SCALE, 10);
  lb_int(&lb, pi->rtime, 7);
#endif
  lb_str(&lb, pi->name, 0);
  lb_str(&lb, "\n", 0);
  lb_flush(&lb);
}

// Global, not local: the user stack is a single 4 KB page and
// NPROC * sizeof(struct pinfo) is about 5 KB.
static struct pinfo table[NPROC];

int
ps_print(void)
{
  int n = getprocs(table, NPROC);
  if (n < 0)
    return -1;
  ps_header();
  for (int i = 0; i < n; i++)
    ps_line(&table[i]);
  return n;
}

// Fill *out with the calling process's own entry. Returns 0, or -1.
int
pinfo_self(struct pinfo *out)
{
  int me = getpid();
  int n = getprocs(table, NPROC);
  for (int i = 0; i < n; i++) {
    if (table[i].pid == me) {
      *out = table[i];
      return 0;
    }
  }
  return -1;
}
