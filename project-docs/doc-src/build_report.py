# build_report.py -- concise project report (the "report" the assignment asks for)
import sys
sys.path.insert(0, "/home/user/deliverables/src")
from engine import *
import diagrams as D
from build_guide import R  # verified test outputs (builds the guide too if imported first time)
from guide_b import src
from reportlab.platypus import Paragraph, Spacer, Table

b = B()
_h1 = b.h1
b.h1 = lambda t, newpage=False: _h1(t, newpage=(t == 'Design overview'))
st = ParagraphStyle("t", fontName="Sans-B", fontSize=22, leading=28, textColor=ACCENT)
b.raw(Spacer(1, 30 * mm))
b.raw(Paragraph("Operating Systems - Project Phase 1", S["h2"]))
b.raw(Paragraph("Project Report", st))
b.raw(Paragraph("getprocs system call &amp; ps, MLFQ scheduler, CFS scheduler (bonus) on xv6-RISC-V", S["h2"]))
b.raw(Spacer(1, 10 * mm))
b.table([["Team member 1", "Mohammad Sadra Mohammad Pour - 40331425"], ["Team member 2", "Sana Abdali Hassanvand - 40431502"], ["Course", "Operating Systems, Dr. Taheri Javan"],
         ["University", "Amirkabir University of Technology, Computer Engineering"], ["Semester", "Fall 1405"],
         ["Base code", "mit-pdos/xv6-riscv, commit fa2ddcb"]], [40, 130], header=False)
b.p("**Abstract.** Three extensions to xv6 were implemented and evaluated: (1) a `getprocs` system call and a `ps` "
    "program; (2) a three-level MLFQ scheduler (Round Robin, approximate SJF with confidence, FCFS) with aging; (3) a "
    "simplified Completely Fair Scheduler with `setnice`. The scheduler is selected at compile time. All parts work with "
    "one and with several CPUs; xv6's `usertests` pass under every scheduler with both 1 and 3 CPUs, and measured CPU shares match "
    "the theoretical models (SJF within ~1%, CFS weight ratio 3.04 vs 3.06).")

b.h1("Design overview")
b.p("Scheduling *mechanism* (scheduler loop, context switch, sleep/wakeup) stays in `proc.c`/`trap.c`; all *policy* is in "
    "a new file `kernel/sched.c`, reached through six hooks: `sched_proc_init` (allocproc), `sched_wakeup` (wakeup, kkill), "
    "`sched_pick` (scheduler), `sched_dispatch` (before switching), `sched_tick` (clockintr, every CPU) and "
    "`sched_should_yield` (usertrap/kerneltrap after a timer interrupt). `make qemu SCHEDULER=RR|MLFQ|CFS` adds "
    "`-DSCHED_<name>`; RR keeps xv6's original loop. Constants are in `kernel/sched.h`; the shared `struct pinfo` and "
    "`enum procstate` are in `kernel/pinfo.h`. Changing `SCHEDULER` triggers a full rebuild automatically (`.schedconfig`).")
b.fig(D.architecture(), "Figure 1 - Mechanism (existing files) and policy (sched.c).")
b.p("**Locking rules.** All new `struct proc` fields are protected by `p->lock`; at most one `p->lock` is held at a time; "
    "`wait_lock` is taken before `p->lock`; `copyout` is never called under a spinlock; `tickslock` is never taken under "
    "`p->lock`; `rand_lock` and `cfs_lock` are leaf locks.")

b.h1("Part 1 - getprocs and ps")
b.p("`int getprocs(struct pinfo *buf, int max)` was registered in `syscall.h` (23), `syscall.c`, `sysproc.c`, `usys.pl` "
    "and `user.h`. `kgetprocs()` walks `proc[]`; for each non-UNUSED slot it takes `wait_lock` then `p->lock` (order of "
    "`kwait`), copies the fields into a local `struct pinfo`, releases `p->lock`, reads the parent's pid under the parent's "
    "lock (init: 0), releases `wait_lock` and only then calls `copyout`. Because a 64-entry array (~5 KB) does not fit the "
    "4 KB kernel stack, entries are copied one at a time. It returns the number written, or -1 for `max < 0`, a NULL buffer, "
    "or a bad address (copyout fails). `ps` prints PID, PPID, state as text, size and name (plus scheduler columns).")
b.fig(D.lock_order(), "Figure 2 - Per-slot lock sequence in getprocs.")
b.code(R["part1"], "pstest output (RR, 3 CPUs)")
b.p("`pstest` creates sleeping, running and grandchild processes and checks PID/PPID/state and the edge cases "
    "max = 2, 1000, 0, -1, NULL and an unmapped address: 14/14 pass on all schedulers; ps agrees with Ctrl+P.")

b.h1("Part 2 - MLFQ")
b.h2("Implementation")
b.bl(["Queues: 1 RR (`RR_QUANTUM` = 5 ticks), 2 approximate SJF, 3 FCFS. New processes start in queue 3 "
      "(`sched_proc_init`); init (`userinit`) and the shell (the child of init, in `kfork`) start in queue 1.",
      "Fields: `queue, qentry, wait, burst (2), confidence (50), qticks, rtime`. `setsjf(pid, burst, conf)` is a test helper.",
      "Each tick every CPU charges `rtime`/`qticks` to its running process; CPU 0 increments `wait` of RUNNABLE processes "
      "and promotes after `AGING_THRESHOLD` = 800 ticks (wait = 0, qentry = now). `wait` also resets on dispatch and wake-up.",
      "`mlfq_pick`: RR level scans circularly after the per-CPU `rr_last`. Levels 2-3 use a locked per-process snapshot, a "
      "decision, and re-validation of the winner under its lock.",
      "SJF: sort by burst; walk; a random r in 0..99 with r <= confidence selects; the last always runs. A new decision is "
      "taken every tick (`SJF_QUANTUM` = 1), so smaller bursts get proportionally more CPU.",
      "FCFS: smallest `qentry` (last entry into the queue), no quantum; it yields only if a higher queue has a RUNNABLE process.",
      "LCG: x' = (1103515245 x + 12345) mod 2^31. By the Hull-Dobell theorem (c odd; a-1 divisible by 4) the period is 2^31; "
      "bits 16..30 are used since low bits of a power-of-two LCG are weak; protected by `rand_lock`."])
b.fig(D.mlfq_queues(), "Figure 3 - MLFQ structure.")
b.h2("Experiment and explanation of the behaviour")
b.p("`mlfqtest` (1 CPU, aging 800) runs three CPU-bound jobs with the assignment's example values P1 (10, 80), "
    "P2 (8, 60), P3 (12, 90).")
b.code(R["mlfq800"], "mlfqtest output")
b.bl(["All jobs start in queue 3 while the shell is in queue 1. FCFS runs P1 (first arrival) without preemption; P2 and P3 "
      "wait (WAIT = 400 at t=+400).",
      "At t=+800 P2 and P3 have waited 800 ticks and are promoted to SJF; P1 is preempted because a higher queue has work.",
      "P1 then waits in FCFS and is promoted at t=+1603, 800 ticks after it was preempted.",
      "In SJF, sorted by burst (P2, P1, P3), the expected shares are 0.61, 0.39 x 0.81 = 0.316 and 0.39 x 0.19 = 0.074. "
      "Measured: 60.6%, 32.3%, 7.0% (a 1000-tick window gives 60.1 / 31.6 / 8.3), i.e. the job with the smaller burst runs "
      "more, within the expected statistical error (SD ≈ 2.8% for n = 300). No job reaches queue 1 because each is selected "
      "often enough that its waiting time resets."])
b.fig(grouped_bars("SJF level", ["P2 (burst 8)", "P1 (burst 10)", "P3 (burst 12)"], [60.6, 32.3, 7.0], [61.0, 31.5, 7.4],
                   "Measured", "Expected", ymax=80), "Figure 4 - Measured vs expected SJF shares.")
b.p("**Observation from usertests.** The `preempt` test forks three infinite loops; under MLFQ they occupy all three CPUs in "
    "non-preemptive FCFS (convoy effect) and the test process only continues once aging promotes it (~80 s); the test then passes.")

b.h1("Part 3 - CFS (bonus)")
b.bl(["Fields `nice` (default 0), `weight` (Linux table: nice 0 = 1024, 5 = 335, -5 = 3121, 10 = 110), `vruntime`.",
      "Each tick: `vruntime += 1024 * 1000 / weight` (fixed point, scale 1000, multiply before dividing).",
      "`cfs_pick`: smallest vruntime among RUNNABLE (tie: smaller PID); slice = max(2, 12 x w / Σw) over RUNNABLE+RUNNING; "
      "yield when the slice is used.",
      "Woken processes: vruntime = max(own, min_vruntime). New processes: min_vruntime + one min_gran slice (START_DEBIT, as "
      "in Linux). Without the debit, a stream of short-lived processes held min_vruntime still and starved init "
      "(usertests reparent failed about 1 run in 5 on 1 CPU); with it, 10/10 runs pass. min_vruntime is a monotonic global "
      "raised at each dispatch (leaf lock), which avoids locking other processes during wakeup.",
      "`setnice(pid, nice)` returns 0, or -1 for an unknown pid / nice outside -20..19; Ctrl+P shows nice and vruntime."])
b.code(R["cfs"], "cfstest on CFS (1 CPU)")
b.code(R["cfsrr"], "the same test on RR (1 CPU)")
b.p("Under CFS the nice-0 children receive 43.3% and 42.7% and the nice-5 child 14.0% (expected 43.0 / 43.0 / 14.1); the "
    "work ratio is 3.04 against 1024/335 = 3.06. Round Robin ignores nice and gives 33.3% to each child. During a run, "
    "Ctrl+P shows the competing processes with similar vruntime but very different real run times, the defining property of CFS.")
b.fig(grouped_bars("cfstest nice 0/0/5", ["nice 0", "nice 0", "nice 5"], [43.3, 42.7, 14.0], [33.3, 33.3, 33.3],
                   "CFS", "Round Robin", ymax=50), "Figure 5 - CPU shares under CFS and RR.")

b.h1("Testing summary")
b.table([["Test", "Result"],
         ["Build RR / MLFQ / CFS (-Werror); zip over fresh clone", "OK"],
         ["pstest (14 checks) on RR, MLFQ, CFS x CPUS=1 and 3", "all pass"],
         ["usertests -q on RR, MLFQ, CFS x CPUS=1 and 3", "ALL TESTS PASSED (each)"],
         ["usertests reparent x10, CFS, 1 CPU (after fix)", "10/10 pass"],
         ["cfstest 0 0 0 5 5 5, CFS, 3 CPUs", "25.2/25.1/25.0/8.2 vs 25.1/8.2"],
         ["mlfqtest, 1 CPU, aging 800", "promotions at 800 / 1603; shares as predicted"],
         ["cfstest CFS vs RR, 1 CPU", "3.04 vs 3.06; RR 33% each"],
         ["RR trace (SCHED_DEBUG=1)", "context switch every 5 ticks"]], [110, 60])
b.h1("Interpretations and limitations")
b.bl(["SJF decides every tick; FCFS is non-preemptive except for higher queues; shell = child of init; qentry changes only "
      "when entering a queue; waiting counted once per global tick by CPU 0; RR build also uses the 5-tick quantum.",
      "Extras: `setsjf` helper, extended `pinfo` (nice, weight, vruntime, rtime), Makefile options `AGING=` and `SCHED_DEBUG=1` "
      "(defaults follow the assignment).",
      "Limitations: static burst estimates (exponential averaging would be the next step), no demotion, O(NPROC) scans per "
      "tick, getprocs not an atomic snapshot, tick granularity of 0.1 s.",
      "The current xv6-riscv names the user sleep call `pause()`; tests use it."])
b.h1("How to build and run")
b.code("""make clean
make qemu                              # RR (default)
make qemu SCHEDULER=MLFQ CPUS=1        # then: mlfqtest
make qemu SCHEDULER=CFS  CPUS=1        # then: cfstest
$ ps   $ pstest   Ctrl+P (procdump)""")

doc = Doc("/home/user/deliverables/Project_Report.pdf", "OS Project Phase 1 - Report")
doc.multiBuild(b.f)
print("report pages:", doc.page)
