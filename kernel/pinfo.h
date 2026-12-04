// pinfo.h -- process information shared between the kernel and user space.
//
// This header is included by BOTH the kernel (kernel/proc.h, kernel/sysproc.c)
// and user programs (through user/user.h). Because both sides compile the
// same definition, the kernel and user programs always agree on the exact
// memory layout of struct pinfo, which is what makes copyout() of an array
// of these structures safe and meaningful.
#ifndef PINFO_H
#define PINFO_H

// Process states. Moved here from proc.h so that user programs such as
// ps can translate the numeric state into text using the same enum.
enum procstate { UNUSED, USED, SLEEPING, RUNNABLE, RUNNING, ZOMBIE };

// One entry of the process table, as seen by user space.
struct pinfo {
  // --- Part 1 (required fields) ---
  int pid;       // process ID
  int ppid;      // parent's process ID (0 for init, which has no parent)
  int state;     // one of enum procstate
  uint64 sz;     // size of the process's user memory, in bytes
  char name[16]; // process name

  // --- Part 2 (MLFQ) ---
  int queue;      // MLFQ queue: 0 = RR (highest), 1 = SJF, 2 = FCFS (lowest)
  int wait;       // ticks spent RUNNABLE since it last ran / was promoted
  int burst;      // estimated burst time (used by the SJF level)
  int confidence; // confidence in the estimate, 0..100 (used by SJF level)

  // --- Part 3 (CFS) and general statistics ---
  int nice;        // nice value, -20 (most important) .. 19 (least)
  int weight;      // CFS weight derived from nice (nice 0 -> 1024)
  uint64 vruntime; // CFS virtual runtime, scaled by VRT_SCALE (see sched.h)
  int rtime;       // total ticks this process has spent RUNNING
};

#endif // PINFO_H
