// sched.h -- tunable constants for the schedulers.
//
// Exactly one scheduler is compiled in, selected by the Makefile:
//   make qemu SCHEDULER=RR     (default) -> -DSCHED_RR
//   make qemu SCHEDULER=MLFQ             -> -DSCHED_MLFQ
//   make qemu SCHEDULER=CFS              -> -DSCHED_CFS
#ifndef SCHED_H
#define SCHED_H

#if !defined(SCHED_RR) && !defined(SCHED_MLFQ) && !defined(SCHED_CFS)
#define SCHED_RR // building without the Makefile: fall back to Round Robin
#endif

// ---------------- Round Robin (RR scheduler and MLFQ level 0) -------------
#define RR_QUANTUM 5 // ticks a process may run before being preempted

// ---------------- MLFQ ----------------------------------------------------
#define MLFQ_NQUEUE 3 // number of queues
#define Q_RR 0        // highest priority: Round Robin
#define Q_SJF 1       // middle priority: (approximate) Shortest Job First
#define Q_FCFS 2      // lowest priority: First Come First Served

// SJF re-decides every SJF_QUANTUM ticks. Each decision is a new
// "confidence lottery", so processes with a smaller burst estimate win more
// often and therefore get more CPU time.
#define SJF_QUANTUM 1

#define DEFAULT_BURST 2       // initial burst estimate of a new process
#define DEFAULT_CONFIDENCE 50 // initial confidence of a new process

// Aging: a RUNNABLE process that waited this many ticks moves up one queue.
// Can be overridden for faster demos: make qemu SCHEDULER=MLFQ AGING=100
#ifndef AGING_THRESHOLD
#define AGING_THRESHOLD 800
#endif

// ---------------- CFS -----------------------------------------------------
#define NICE_MIN (-20)
#define NICE_MAX 19
#define NICE_0_WEIGHT 1024 // weight of a nice-0 process
#define VRT_SCALE 1000     // vruntime is stored multiplied by this (no floats)
#define CFS_PERIOD 12      // L: scheduling period, in ticks
#define CFS_MIN_GRAN 2     // min_gran: smallest allowed time slice, in ticks
// A new process starts one min_gran slice (of a nice-0 process) after
// min_vruntime ("START_DEBIT", as in Linux). See sched_proc_init().
#define CFS_START_DEBIT ((uint64)CFS_MIN_GRAN * VRT_SCALE)

#endif // SCHED_H
