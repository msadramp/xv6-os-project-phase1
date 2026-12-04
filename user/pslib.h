// pslib.h -- small helpers shared by ps, pstest and mlfqtest.
//
// xv6's printf has no field widths (no "%-8s") and writes ONE CHARACTER
// PER write() system call, so lines printed by several processes at the
// same time get mixed up character by character. A linebuf collects a
// whole line in memory and prints it with a single write().

struct linebuf {
  char b[200];
  int n;
};

void lb_init(struct linebuf *lb);
void lb_str(struct linebuf *lb, const char *s, int width); // left-aligned
void lb_int(struct linebuf *lb, long v, int width);        // left-aligned
void lb_flush(struct linebuf *lb);                         // write to stdout

const char *statename(int state); // RUNNING, SLEEPING, ...
const char *queuename(int queue); // 1-RR, 2-SJF, 3-FCFS

void ps_header(void);
void ps_line(struct pinfo *pi);
int ps_print(void); // print the whole process table; returns count or -1
int pinfo_self(struct pinfo *out); // info about the calling process
