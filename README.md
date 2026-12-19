# xv6-RISC-V: getprocs/ps, MLFQ and CFS schedulers

Operating Systems course project (Phase 1), Amirkabir University of Technology, Dr. Taheri Javan, Fall 1405.

**Team:** Mohammad Sadra Mohammad Pour (40331425) · Sana Abdali Hassanvand (40431502)

Based on [mit-pdos/xv6-riscv](https://github.com/mit-pdos/xv6-riscv) (commit `fa2ddcb`); the original xv6 README is in `README`.

## What was added
| Part | Feature | Main files |
|---|---|---|
| 1 | `getprocs(struct pinfo *buf, int max)` system call, `ps` program | `kernel/pinfo.h`, `kernel/proc.c`, `user/ps.c`, `user/pstest.c` |
| 2 | 3-level MLFQ: Round Robin (quantum 5) > approximate SJF (burst + confidence, LCG random) > FCFS, aging after 800 ticks | `kernel/sched.c`, `kernel/sched.h`, `user/mlfqtest.c` |
| 3 (bonus) | Simplified CFS: nice/weight, vruntime, time slices, `setnice()` | `kernel/sched.c`, `user/cfstest.c` |

Scheduling policy lives in `kernel/sched.c`; xv6's switching mechanism in `proc.c`/`trap.c` calls it through six hooks.

## Build and run
```bash
make qemu                              # Round Robin (default)
make qemu SCHEDULER=MLFQ CPUS=1        # then: mlfqtest
make qemu SCHEDULER=CFS  CPUS=1        # then: cfstest
make qemu SCHEDULER=MLFQ CPUS=1 AGING=100   # faster aging for demos
```
Inside xv6: `ps`, `pstest`, `mlfqtest`, `cfstest`, `usertests -q`; Ctrl+P prints the kernel process dump.

## Results (QEMU 8.2)
- `pstest`: 14/14 checks pass; xv6 `usertests -q` passes under RR, MLFQ and CFS with both 1 and 3 CPUs (`project-docs/test_logs/final_*.txt`).
- MLFQ (1 CPU): promotions at t=+800 and t=+1603; SJF CPU shares 60.6 / 32.3 / 7.0 % vs expected 61.0 / 31.5 / 7.4 %.
- CFS: nice 0 vs nice 5 work ratio 3.04 (theory 1024/335 = 3.06); Round Robin gives equal shares.

## Documentation
`project-docs/` contains the project report (`Project_Report.pdf`) and the raw output of every test run (`test_logs/`).

## Phase 2 (final project): Multi-Server Log Collection and Parallel Processing
The final project is in [`phase2-log-collector/`](phase2-log-collector/): a C11/POSIX log collector made of generator processes, a bounded two-lane priority queue, worker threads, per-server alert rules and a separate alert process fed through a pipe. To build and test it:
```bash
cd phase2-log-collector && make && make check
```
See `phase2-log-collector/README.md`, which links the report `phase2-log-collector/project-docs/Project_Report.pdf`.
