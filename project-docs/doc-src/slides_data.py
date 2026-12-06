# slides_data.py -- single source of truth for the presentation.
# Used by build_guide.py (chapter "Presentation") and build_slides.py (.pptx).

SLIDES = [
    dict(
        title="Extending the xv6 Kernel: System Calls and CPU Schedulers",
        subtitle="Operating Systems, Project Phase 1  -  getprocs/ps, MLFQ, CFS (bonus)",
        bullets=["Amirkabir University of Technology, Computer Engineering",
                 "Course: Operating Systems (Dr. Taheri Javan), Fall 1405",
                 "Team: Mohammad Sadra Mohammad Pour (40331425), Sana Abdali Hassanvand (40431502)"],
        say=("Good morning. In this project I extended xv6, a small teaching operating system from MIT, "
             "in three ways: I added a new system call that lets user programs see the process table, "
             "I replaced the default Round Robin scheduler with a three-level Multi-Level Feedback Queue, "
             "and, as the bonus part, I implemented a simplified version of Linux's Completely Fair Scheduler. "
             "Everything was built, run in QEMU and measured; I will show real results at the end."),
        emph=["Three parts: system call, MLFQ, CFS", "Everything was tested, with numbers"],
        qs=["Why xv6 and not Linux?  -> xv6 is ~10k lines, so every mechanism is visible; Linux is millions."],
    ),
    dict(
        title="Background: what is xv6?",
        bullets=["Teaching OS from MIT, a re-implementation of Unix V6 (1975)",
                 "This version targets RISC-V, runs in the QEMU emulator",
                 "Has the real OS core: processes, virtual memory, system calls, file system, multi-core",
                 "Small enough to read completely (~10,000 lines of C + assembly)",
                 "Kernel = privileged code (S-mode); programs run in user mode (U-mode)"],
        say=("xv6 is deliberately simple but real: it boots on a RISC-V machine emulated by QEMU, it supports several "
             "CPUs, and it has the same structure as Unix. The important idea for this project is the split between "
             "user space, where normal programs run with limited privileges, and kernel space, where the OS runs with "
             "full control of the hardware. A user program cannot read kernel data directly; it must ask the kernel "
             "through a system call."),
        emph=["User mode vs kernel (supervisor) mode", "Programs cannot read kernel memory directly"],
        qs=["What is QEMU?  -> an emulator: software that imitates a RISC-V computer on our x86/ARM machine.",
            "Why RISC-V?  -> open, simple instruction set; ideal for teaching."],
    ),
    dict(
        title="Problem statement and objectives",
        bullets=["P1: process table proc[NPROC] is visible only inside the kernel -> add getprocs() + ps",
                 "P2: default scheduler is plain Round Robin: no priorities, no notion of job length",
                 "   -> MLFQ with 3 levels: RR, approximate SJF, FCFS + aging against starvation",
                 "P3 (bonus): fairness by weight -> simplified CFS with vruntime and setnice()",
                 "Constraints: correct on 1 CPU and on many CPUs; correct locking; compile-time choice"],
        say=("Each part solves a concrete limitation. First, user programs had no way to inspect processes; only the "
             "Ctrl+P debug dump existed. Second, Round Robin treats every process the same, so it cannot favour "
             "short or interactive jobs. Third, Round Robin cannot give a process a larger share on purpose; CFS can, "
             "through nice values. A key requirement throughout was correctness on multi-core machines, which means "
             "careful locking."),
        emph=["Each part fixes a real limitation", "Multi-core correctness was a requirement"],
        qs=["What is starvation?  -> a ready process that never gets the CPU because others always have priority."],
    ),
    dict(
        title="Theory: processes, states and scheduling",
        bullets=["Process = running program + its state (struct proc = PCB)",
                 "States: UNUSED, USED, RUNNABLE, RUNNING, SLEEPING, ZOMBIE",
                 "Scheduler: picks the next RUNNABLE process for each CPU",
                 "Preemption: timer interrupt every ~0.1 s (1 tick) lets the kernel take the CPU back",
                 "Goals conflict: response time vs throughput vs fairness"],
        say=("A process is a program in execution. xv6 describes each one with struct proc, the Process Control Block. "
             "Only RUNNABLE processes can be chosen. The timer interrupt fires about ten times per second; each "
             "interrupt is one tick. On each tick the kernel can decide to preempt the running process. A scheduling "
             "policy is just the rule that answers two questions: who runs next, and for how long."),
        emph=["Policy = who runs next + for how long", "Tick = one timer interrupt (~0.1 s)"],
        qs=["Difference between RUNNABLE and RUNNING?  -> RUNNABLE is ready and waiting for a CPU; RUNNING is on a CPU now."],
    ),
    dict(
        title="Theory: FCFS, SJF, RR, MLFQ, CFS",
        bullets=["FCFS: in arrival order, no preemption -> simple, but convoy effect",
                 "SJF: shortest burst first -> optimal average waiting time, but burst is unknown",
                 "RR: fixed quantum, circular -> fair, good response, more context switches",
                 "MLFQ: several queues, higher queues first; aging moves waiting processes up",
                 "CFS: each process gets CPU in proportion to its weight; run smallest vruntime"],
        say=("These are the building blocks. FCFS is simple but one long job blocks everyone: the convoy effect. "
             "SJF minimises average waiting time but needs the future burst length, which nobody knows; so the project "
             "uses an estimate plus a confidence value. Round Robin gives everybody a time slice in turn. MLFQ combines "
             "several of these as levels. CFS takes a different approach: instead of priorities it tracks how much "
             "virtual time each process consumed and always runs the one that is furthest behind."),
        emph=["Convoy effect", "SJF needs the future -> estimate", "CFS = proportional share"],
        qs=["Why is SJF optimal for average waiting time?  -> moving a short job before a long one reduces the short "
            "job's wait more than it increases the long job's wait (exchange argument)."],
    ),
    dict(
        title="Architecture of the solution",
        bullets=["Mechanism stays in proc.c / trap.c: scheduler loop, swtch, sleep/wakeup, yield",
                 "Policy in a new file kernel/sched.c, called through small hooks:",
                 "   sched_proc_init, sched_wakeup, sched_pick, sched_dispatch, sched_tick, sched_should_yield",
                 "Selected at compile time: make qemu SCHEDULER=RR | MLFQ | CFS  (-DSCHED_xxx)",
                 "Shared header kernel/pinfo.h: same struct in kernel and user space"],
        say=("I separated mechanism from policy. The mechanism, how to switch between processes, is xv6's original code "
             "with minimal changes. The policy, who runs and for how long, lives in a new file, sched.c, and is called "
             "through six small hook functions at well-defined moments. The Makefile passes the chosen scheduler as a "
             "preprocessor macro, so only one policy is compiled. I also made the build rebuild automatically when the "
             "scheduler changes, so a forgotten 'make clean' cannot produce a mixed kernel."),
        emph=["Mechanism vs policy separation", "Compile-time selection with #ifdef"],
        qs=["Why compile-time and not run-time selection?  -> required by the spec; zero overhead; simpler. "
            "A run-time switch would need a system call and care for processes already in queues."],
    ),
    dict(
        title="Part 1: the getprocs() system call",
        bullets=["int getprocs(struct pinfo *buf, int max): fills buf, returns count, -1 on bad args",
                 "Registered in 5 places: syscall.h, syscall.c, sysproc.c, usys.pl, user.h",
                 "Never write to the user pointer directly -> copyout() checks and translates it",
                 "Locks: wait_lock before p->lock (as in wait()); one p->lock at a time",
                 "copyout() only after releasing all spinlocks; ppid of init = 0"],
        say=("A system call is the controlled door from user space into the kernel. The user stub puts the call number "
             "in register a7 and executes ecall; the hardware traps into the kernel, which looks the number up in a "
             "table. The buffer pointer belongs to the user's address space, so the kernel must not dereference it; "
             "copyout translates it through the process page table and fails safely on a bad address. For locking, "
             "parent pointers are protected by wait_lock, so I take wait_lock first and then the process lock, the same "
             "order as kwait, to avoid deadlock; and I never call copyout while holding a spinlock."),
        emph=["copyout instead of direct pointer access", "Lock order: wait_lock -> p->lock",
              "No spinlock held during copyout"],
        qs=["Why not collect all 64 entries in a kernel array first?  -> struct pinfo[64] is about 5 KB but a kernel "
            "stack is one 4 KB page, so I copy one entry at a time; the principle (no locks during copyout) is the same.",
            "What happens with a bad pointer?  -> copyout returns -1, getprocs returns -1, the kernel does not crash."],
    ),
    dict(
        title="Part 1: ps and its test",
        bullets=["ps prints PID, PPID, STATE (as text), SIZE, NAME (+ scheduler columns)",
                 "pslib.c: builds each line in a buffer, prints it with one write()",
                 "pstest: family of processes (sleeping, busy, grandchild) -> 14 automatic checks",
                 "Edge cases: max=2, max=1000, max=0, max=-1, NULL, unmapped address",
                 "Result: ALL TESTS PASSED (1 and 3 CPUs, all schedulers); matches Ctrl+P"],
        say=("ps simply calls getprocs and prints a table. One practical detail: xv6's printf writes one character per "
             "system call, so two processes printing at once get mixed letters; my helper builds a whole line first. "
             "The test program creates a known family of processes and checks the PIDs, parent PIDs and states "
             "automatically, plus every edge case of the max argument and invalid pointers. All fourteen checks pass."),
        emph=["14/14 checks pass", "Invalid input returns -1, never crashes"],
        qs=["Why does pstest show itself as RUNNING?  -> it is the process executing the system call at that moment."],
    ),
    dict(
        title="Part 2: MLFQ design",
        bullets=["Queue 1 RR (quantum 5 ticks)  >  Queue 2 approx. SJF  >  Queue 3 FCFS",
                 "New processes start in queue 3; init and the shell start in queue 1",
                 "Always serve the highest non-empty queue; priorities never decrease",
                 "Aging: RUNNABLE for 800 ticks -> move up one queue (wait reset to 0)",
                 "New fields in struct proc: queue, qentry, wait, burst, confidence, qticks, rtime"],
        say=("The MLFQ has three levels. Normal programs enter at the bottom, in FCFS. The first process, init, and the "
             "shell are exceptions and start at the top, so the system stays interactive. The scheduler always serves "
             "the highest queue that has a runnable process. Because priorities only go up, a process can only move "
             "through aging: if it waits 800 ticks without running, it is promoted one level. That is the defence "
             "against starvation."),
        emph=["Exceptions: init and shell", "Aging = starvation prevention"],
        qs=["How do you recognise the shell?  -> init forks exactly one child, the shell; so 'child of init' = shell, "
            "set in kfork. No fragile string comparison.",
            "Why can't priority decrease?  -> the spec simplifies MLFQ; real MLFQ demotes CPU-heavy jobs."],
    ),
    dict(
        title="Part 2: the three levels in detail",
        bullets=["RR: circular scan continues after the last RR process (per-CPU rr_last)",
                 "SJF: sort by burst; walk list; rand(0..99) <= confidence -> run it; last always runs",
                 "   decision every tick (SJF_QUANTUM = 1) -> smaller burst wins more often",
                 "FCFS: smallest qentry (time it entered this queue, not creation time); no quantum",
                 "Random numbers: LCG x' = (a x + c) mod m, a=1103515245, c=12345, m=2^31"],
        say=("For SJF, the true burst time is unknown, so each process carries an estimate and a confidence. At each "
             "decision the candidates are sorted by burst; the first one wins if a random number from 0 to 99 is at "
             "most its confidence, otherwise we try the next; the last one always wins. I re-decide every tick, so the "
             "probabilities become CPU shares. The random numbers come from a linear congruential generator; its "
             "constants satisfy the Hull-Dobell theorem, so it has the full period of 2 to the 31, and I use its high "
             "bits because the low bits of a power-of-two LCG are weak."),
        emph=["Confidence lottery", "Hull-Dobell: full period", "FCFS by arrival in queue"],
        qs=["Why take bits 16..30 of the LCG?  -> with m = 2^31 the lowest bit just alternates 0,1,0,1; high bits are "
            "much better distributed.",
            "Is FCFS preemptive?  -> not within its level; it is only preempted when a higher queue has work."],
    ),
    dict(
        title="Part 2: results (1 CPU, aging 800)",
        bullets=["t=0: P1, P2, P3 in queue 3; shell in queue 1; P1 runs alone (FCFS)",
                 "t=+800 / +809: P2, P3 promoted to SJF and preempt P1",
                 "t=+1603: P1 promoted (waited 800 ticks since it was preempted)",
                 "SJF shares, measured vs expected: P2 60.6% vs 61.0%, P1 32.3% vs 31.5%, P3 7.0% vs 7.4%",
                 "1000-tick window: 60.1 / 31.6 / 8.3 vs 61.0 / 31.5 / 7.4"],
        say=("This is the real output of my test with the burst and confidence values from the project's example table. "
             "The timeline matches the theory exactly: promotions at 800 and 1600 ticks. In the SJF level the measured "
             "CPU shares match the probabilities computed from the confidence lottery: P2 wins 61 percent of decisions, "
             "P1 wins 81 percent of the remaining 39, and P3 gets the rest. The job with the smallest burst runs most, "
             "exactly as the specification asks."),
        emph=["Theory and measurement agree within ~1%", "Smallest burst runs most"],
        qs=["Why not exactly 61%?  -> random sampling: with n ticks the standard deviation is sqrt(p(1-p)/n), about "
            "2.8% for n=300; we are well inside that."],
    ),
    dict(
        title="Part 3 (bonus): CFS",
        bullets=["nice -20..19 -> weight (Linux table); nice 0 = 1024, each step ~1.25x",
                 "Each tick: vruntime += 1 x 1024 / w (scaled x1000, integers only)",
                 "Pick the RUNNABLE process with the smallest vruntime (tie -> smaller PID)",
                 "Time slice = max(min_gran = 2, L = 12 x w / sum w)",
                 "Woken: max(own, min_vruntime); new: min_vruntime + 1 slice (START_DEBIT); setnice"],
        say=("CFS imagines an ideal CPU that runs all n ready processes at the same time, each at 1 over n speed. "
             "To approximate it, each process has a virtual runtime that grows more slowly for heavier, more important "
             "processes. The scheduler always picks the smallest vruntime, which is the process that has received the "
             "least service relative to its weight. Because xv6 has no floating point, I multiply by 1000 before "
             "dividing. A process that slept for a long time is lifted up to the current minimum vruntime, otherwise "
             "it would monopolise the CPU after waking."),
        emph=["Smallest vruntime runs", "Fixed-point arithmetic", "min_vruntime for sleepers"],
        qs=["Why does Linux use a red-black tree?  -> to find the minimum in O(log n) with thousands of tasks; "
            "xv6 has only 64 slots, so a linear scan is enough."],
    ),
    dict(
        title="Part 3: results, CFS vs Round Robin",
        bullets=["cfstest: 3 CPU-bound children, nice 0, 0, 5, for 300 ticks (1 CPU)",
                 "CFS: shares 43.3%, 42.7%, 14.0% (expected 43.0, 43.0, 14.1)",
                 "Work ratio nice0/nice5 = 3.04 (expected 1024/335 = 3.06)",
                 "Same test on RR: 33.3% each -> RR ignores nice",
                 "Ctrl+P under CFS: all competing processes keep similar vruntime"],
        say=("Under CFS the nice-0 child did 3.04 times more work than the nice-5 child, against a theoretical 3.06. "
             "The two nice-0 children received equal shares. Running exactly the same program on the Round Robin kernel "
             "gives a third to each child, because Round Robin does not know about weights. The Ctrl+P output shows the "
             "core property of CFS: vruntimes stay close together while real run times differ."),
        emph=["3.04 measured vs 3.06 theory", "RR = equal shares; CFS = weighted shares"],
        qs=["What happens with nice 19 vs nice -20?  -> weights 15 vs 88761, a ratio of ~5900; the nice-19 process "
            "almost never runs but is not starved forever because its vruntime stops growing while it waits."],
    ),
    dict(
        title="Testing and validation",
        bullets=["Built and tested in QEMU 8.2 with the RISC-V GNU toolchain",
                 "pstest: 14/14 checks pass on RR, MLFQ, CFS",
                 "xv6 usertests (69 tests): ALL TESTS PASSED on RR, MLFQ and CFS with 3 CPUs",
                 "Submission zip applied to a fresh clone: builds for all three schedulers",
                 "Interesting finding: usertests 'preempt' under MLFQ needs aging to finish"],
        say=("Besides my own tests I ran xv6's official test suite, usertests, on all three schedulers with three CPUs, "
             "which stresses locking under real concurrency. All tests pass. One test, 'preempt', was a nice confirmation "
             "of the design: it creates three processes that spin forever; under MLFQ they sit in the non-preemptive "
             "FCFS queue and occupy all three CPUs, so the test process can only continue after aging promotes it, "
             "about 80 seconds later. This is exactly the convoy effect and exactly why aging is needed."),
        emph=["Official suite passes on all schedulers", "preempt test demonstrates convoy effect + aging"],
        qs=["Did anything fail during development?  -> yes: -Werror warnings for unused code in some builds, and a "
            "measurement bias in my own test (printing inside the window); both found and fixed."],
    ),
    dict(
        title="Limitations and future work",
        bullets=["Burst estimates are static -> could use exponential averaging t(n+1) = a t(n) + (1-a) T(n)",
                 "Priorities never decrease -> real MLFQ demotes CPU-heavy processes",
                 "O(NPROC) scans each tick (fine for 64, not for thousands)",
                 "getprocs gives a consistent view per process, not one atomic snapshot",
                 "Tick granularity (0.1 s) limits precision of short slices"],
        say=("The design has honest limitations. Burst times are given, not learned; the textbook improvement is "
             "exponential averaging of past bursts. The simplified MLFQ never demotes, so a CPU-bound process promoted "
             "to the top stays there. Scanning the table every tick is fine for 64 processes but would not scale. "
             "And getprocs reads each process consistently, but not all of them at the same instant, which is the "
             "same trade-off Linux makes for /proc."),
        emph=["Know your limitations", "Exponential averaging as next step"],
        qs=["How would you make getprocs atomic?  -> hold all process locks at once in table order, or a global lock; "
            "both hurt concurrency, so per-entry consistency is the usual choice."],
    ),
    dict(
        title="Conclusion",
        bullets=["Added a safe system call that exposes the process table (getprocs + ps)",
                 "Implemented MLFQ (RR / SJF with confidence / FCFS) with aging",
                 "Implemented CFS with weights, vruntime, time slices and setnice",
                 "Measured behaviour matches theory (SJF shares within ~1%, CFS ratio 3.04 vs 3.06)",
                 "Correct on 1 and 3 CPUs; passes the full xv6 test suite"],
        say=("To conclude: all three parts are implemented and verified. The most important lessons for me were how a "
             "system call crosses the user-kernel boundary safely, how locking order prevents deadlock on multi-core "
             "machines, and how scheduling theory translates into measurable behaviour. Thank you; I am happy to "
             "answer questions or show a live demo."),
        emph=["Everything verified", "Offer a live demo"],
        qs=["What was the hardest part?  -> getting locking right: never two process locks, never copyout under a "
            "spinlock, and no tickslock under p->lock."],
    ),
]
