# guide_c.py -- testing, change log, analysis, exam prep, presentation, demo, summary, appendices
from engine import *
from slides_data import SLIDES
from reportlab.platypus import PageBreak

XV6 = "/home/user/xv6-riscv/"


def ch_testing(b, R):
    b.h1("Testing and validation")
    b.p("Each claim in this guide was checked by actually running the code. Tests were run automatically by a small "
        "Python script that boots xv6 in QEMU, types commands and records the console (the raw logs are in "
        "`deliverables/test_logs/`).")
    b.table([["Test", "Configuration", "Result", "Log"],
             ["Build", "RR, MLFQ, CFS", "compiles with -Wall -Werror", "-"],
             ["Submission zip over fresh xv6 clone", "RR, MLFQ, CFS", "builds and boots", "-"],
             ["pstest (14 checks)", "RR 3 CPUs; MLFQ 3 CPUs; CFS 3 CPUs", "ALL PASSED", "part1_rr3, usertests_*"],
             ["ps vs Ctrl+P", "RR", "same processes", "usertests_rr (top)"],
             ["usertests -q (69 tests)", "RR, 3 CPUs", "ALL TESTS PASSED", "usertests_rr"],
             ["usertests -q", "MLFQ, 3 CPUs, aging 800", "ALL TESTS PASSED", "usertests_mlfq"],
             ["usertests -q", "CFS, 3 CPUs", "ALL TESTS PASSED", "usertests_cfs"],
             ["mlfqtest", "MLFQ, 1 CPU, aging 800", "timeline + shares as predicted", "mlfq_a800"],
             ["mlfqtest 1000", "MLFQ, 1 CPU, aging 100", "60.1/31.6/8.3 vs 61.0/31.5/7.4", "mlfq_a100_w1000"],
             ["cfstest", "CFS, 1 CPU", "ratio 3.04 (theory 3.06)", "cfs_test"],
             ["cfstest -5 0 5 10 + Ctrl+P", "CFS, 1 CPU", "shares follow weights", "cfs_test2"],
             ["cfstest", "RR, 1 CPU", "33.3% each", "cfs_on_rr"],
             ["RR quantum trace", "RR, SCHED_DEBUG, 1 CPU", "switch every 5 ticks", "rr_debug"]], [42, 46, 50, 32])
    b.h2("Problems found during development (and how they were fixed)")
    b.bl(["**-Werror build failures**: the random generator was unused in the RR/CFS builds and one variable was unused "
          "in MLFQ. xv6 treats warnings as errors; fixed by compiling the generator only for MLFQ and restructuring "
          "`sched_should_yield()`.",
          "**Makefile ordering bug**: the line making objects depend on `.schedconfig` used `$(UPROGS)` before it was "
          "defined; `make` expands prerequisites immediately, so it was moved below the definition.",
          "**Measurement bias in my own test**: the first mlfqtest printed a ps snapshot inside the measurement window. "
          "Console output can make the printing process sleep while the UART drains, so it missed SJF decisions "
          "(P2 measured 54% instead of 61%). Moving the snapshot before the window fixed it (60.1%). Lesson: "
          "measurement code can disturb what it measures.",
          "**usertests 'preempt' seemed stuck under MLFQ**: not a bug, see Chapter 6: it waits for aging (~80 s)."])
    b.call("fact", "Not tested: real hardware (only QEMU), and CPU counts other than 1 and 3 (the code has no "
           "CPU-count-specific logic; NCPU is 8).")


def ch_changelog(b):
    b.h1("Every modification and its justification")
    rows = [["File", "Modification", "Purpose / justification"],
            ["kernel/pinfo.h (new)", "struct pinfo; enum procstate moved here", "one definition shared by kernel and user space (layout must match for copyout; ps needs state names)"],
            ["kernel/sched.h (new)", "RR_QUANTUM 5, Q_RR/Q_SJF/Q_FCFS, SJF_QUANTUM 1, defaults 2/50, AGING_THRESHOLD 800 (overridable), CFS constants", "assignment requires #define'd constants; one place to tune"],
            ["kernel/sched.c (new)", "LCG; weight table; hooks; mlfq_pick, mlfq_age, higher_runnable; cfs_pick; sched_tick; sched_should_yield", "policy separated from mechanism"],
            ["kernel/proc.h", "include pinfo.h/sched.h; new fields in struct proc; rr_last in struct cpu", "per-process scheduling state, protected by p->lock"],
            ["kernel/proc.c procinit", "schedinit()", "initialise rand_lock and cfs_lock"],
            ["kernel/proc.c allocproc", "sched_proc_init(p)", "every new process: queue 3, burst 2, conf 50, nice 0, vruntime=min"],
            ["kernel/proc.c userinit", "p->queue = Q_RR", "init exception"],
            ["kernel/proc.c kfork", "child of init -> Q_RR", "shell exception"],
            ["kernel/proc.c scheduler", "run() helper; RR keeps original loop; MLFQ/CFS use sched_pick()", "compile-time choice; one switching code path"],
            ["kernel/proc.c wakeup, kkill", "sched_wakeup(p) when SLEEPING -> RUNNABLE", "CFS min_vruntime rule; wait counting"],
            ["kernel/proc.c procdump", "MLFQ: queue/wait/burst/conf/rtime; CFS: nice/vruntime/rtime", "Ctrl+P shows scheduler state (CFS: required)"],
            ["kernel/proc.c (new functions)", "kgetprocs, ksetsjf, ksetnice", "implementations needing proc[] and wait_lock"],
            ["kernel/trap.c clockintr", "sched_tick()", "per-tick accounting and aging"],
            ["kernel/trap.c usertrap, kerneltrap", "yield() only if sched_should_yield()", "quantum of RR_QUANTUM ticks instead of 1; FCFS non-preemptive"],
            ["kernel/syscall.h/.c, sysproc.c", "SYS_getprocs 23, SYS_setsjf 24, SYS_setnice 25 + handlers", "new system calls"],
            ["kernel/defs.h", "prototypes", "cross-file calls"],
            ["user/usys.pl, user/user.h", "stubs + prototypes; include pinfo.h", "user access to the new calls"],
            ["user/ps.c, pslib.c/.h (new)", "ps; padded columns; one write() per line; pinfo_self()", "Part 1; readable concurrent output"],
            ["user/pstest.c (new)", "14 automatic checks", "Part 1 test"],
            ["user/mlfqtest.c (new)", "3 jobs, events, snapshots, measured vs expected shares", "Part 2 test"],
            ["user/cfstest.c (new)", "children with nice values; CPU ticks and work ratio", "Part 3 test (compare with RR)"],
            ["Makefile", "SCHEDULER (validated), AGING, SCHED_DEBUG, .schedconfig auto-rebuild, sched.o, pslib rule, UPROGS", "compile-time selection; safety"],
            [".gitignore", ".schedconfig", "generated file not committed"]]
    b.table(rows, [38, 62, 70])
    b.h2("Behaviour changes for the default (RR) kernel")
    b.call("assume", "The original xv6 yields on **every** tick (1-tick quantum). Step 4-1 of the assignment asks to change "
           "the RR scheduler to a quantum of several ticks, so the RR build now also uses `RR_QUANTUM = 5`. The scan order "
           "of the original RR loop is unchanged.")


def ch_analysis(b):
    b.h1("Critical analysis: strengths, weaknesses, interpretations")
    b.h2("Strengths")
    b.bl(["Clear architecture: mechanism unchanged, policy isolated in sched.c behind six hooks.",
          "Careful locking: one process lock at a time, documented order, no copyout under spinlocks, leaf locks only.",
          "Verified on 1 and 3 CPUs by xv6's own stress tests, plus purpose-built tests that check numbers against theory.",
          "Build safety: invalid SCHEDULER values are rejected; configuration changes trigger a rebuild automatically.",
          "Observable: ps, Ctrl+P and an optional per-tick trace show every scheduling variable."])
    b.h2("Weaknesses and limitations")
    b.table([["Limitation", "Consequence", "Possible improvement"],
             ["Burst estimates are static (set by setsjf or default 2)", "SJF is only as good as the given numbers", "exponential averaging τ(n+1) = α t(n) + (1-α) τ(n), updated when a process blocks"],
             ["Priorities never decrease (spec)", "a CPU-bound process promoted to queue 1 stays there", "demote on full-quantum use, like classic MLFQ"],
             ["FCFS non-preemptive", "a CPU-bound FCFS job blocks other FCFS jobs (convoy) until aging", "inherent to FCFS; aging is the remedy required"],
             ["O(NPROC) scans every tick (aging, higher_runnable) and per decision", "fine for 64 slots, poor for thousands", "per-queue linked lists; red-black tree for CFS"],
             ["getprocs is consistent per entry, not an atomic snapshot", "a process may appear/disappear between entries", "global lock or copy-all under locks (hurts concurrency)"],
             ["min_vruntime updated only at dispatch", "can lag slightly", "also update on each tick from the running process"],
             ["LCG with fixed seed", "same random sequence each boot", "seed from r_time() at boot"],
             ["Tick granularity 0.1 s", "small CFS shares are noisy in short runs", "longer runs; finer timer (not allowed here)"],
             ["CPU 0 alone does aging", "relies on CPU 0's timer (an idle CPU in wfi still takes timer interrupts, so it keeps counting)", "-"]],
            [52, 55, 63])
    b.h2("All interpretations and assumptions in one place")
    b.call("assume", [
        "SJF re-decides every tick (`SJF_QUANTUM = 1`) so that 'smaller burst runs more' holds as CPU share.",
        "FCFS is non-preemptive within its queue but yields when a higher queue has a RUNNABLE process.",
        "'Shell' = the child of init (identified at fork time).",
        "`qentry` changes only on entering a queue (creation, promotion), not on wake-up.",
        "Waiting time counts only in RUNNABLE, resets on dispatch, on wake-up and on promotion.",
        "Aging is counted once per global tick (by CPU 0), not once per CPU.",
        "getprocs copies one entry at a time because a 64-entry array does not fit the 4 KB kernel stack.",
        "struct pinfo has extra fields (nice, weight, vruntime, rtime) beyond those required.",
        "A helper system call `setsjf(pid, burst, confidence)` exists for testing (the assignment allows this).",
        "RR build uses the 5-tick quantum too.",
        "CFS: child nice = 0 (not inherited); a new process starts at min_vruntime + one min_gran slice (START_DEBIT, as in Linux; the plain rule starved init, found by usertests reparent on 1 CPU); min_vruntime is monotonic and updated at dispatch; weight sum includes RUNNING processes on other CPUs.",
        "`AGING=` and `SCHED_DEBUG=1` Makefile options are extras for demos; defaults follow the assignment (800, no prints).",
        "Code targets the current MIT xv6-riscv (pause/kfork/printk names)."])
    b.h2("If your course repository is an older xv6-riscv")
    b.p("Older versions differ in names, not in concepts. Map them as follows if the examiner's copy looks different:")
    b.table([["This version", "Older xv6-riscv"],
             ["`pause(n)` (user)", "`sleep(n)` (user), `sys_sleep`"],
             ["`kfork, kexit, kwait, kkill`", "`fork, exit, wait, kill`"],
             ["`printk`", "`printf` (kernel)"],
             ["`sleep_prepare(chan)` + `sleep()`", "`sleep(chan, lock)`"],
             ["`copyout(pagetable, sz, dst, src, len)`", "`copyout(pagetable, dst, src, len)`"],
             ["timer in S-mode via `stimecmp`", "timer in M-mode (timervec) + software interrupt"]], [85, 85])


def ch_exam(b):
    b.h1("Exam preparation")
    b.h2("Definitions to know by heart")
    b.table([["Term", "One-sentence definition"],
             ["Kernel", "the privileged core of the OS that manages hardware and runs in supervisor mode"],
             ["Process / PCB", "a program in execution / the kernel structure describing it (struct proc)"],
             ["System call", "controlled entry from user mode into the kernel to request a service (ecall on RISC-V)"],
             ["Trap", "transfer of control to the kernel caused by a system call, an exception or an interrupt"],
             ["Interrupt / tick", "asynchronous hardware signal / one timer interrupt (~0.1 s in xv6)"],
             ["Context switch", "saving one execution context's registers and restoring another's (swtch)"],
             ["Scheduler", "kernel code that chooses which RUNNABLE process runs on a CPU"],
             ["Preemption", "taking the CPU away from a running process (on a timer interrupt)"],
             ["Quantum / time slice", "maximum time a process runs before it can be preempted"],
             ["Starvation / aging", "indefinite waiting / raising priority with waiting time to prevent it"],
             ["Convoy effect", "short jobs stuck behind a long job in FCFS"],
             ["Spinlock", "a lock acquired by busy-waiting; in xv6 it also disables interrupts on that CPU"],
             ["Deadlock", "a cycle of processes/CPUs each waiting for a lock held by another"],
             ["Lock ordering", "acquiring locks in one global order to make deadlock impossible"],
             ["copyout / copyin", "copy data between kernel memory and a user virtual address, with checks"],
             ["vruntime", "CFS's weighted CPU usage: grows by Δt x 1024 / weight"],
             ["nice / weight", "user-visible importance -20..19 / its numeric CFS share factor (nice 0 = 1024)"],
             ["LCG", "pseudo-random generator x' = (a x + c) mod m"]], [40, 130])
    b.h2("Numbers to memorise")
    b.bl(["NPROC = 64, NCPU = 8 max, default CPUS = 3; one tick ≈ 0.1 s (1,000,000 cycles at 10 MHz).",
          "RR_QUANTUM = 5 ticks; AGING_THRESHOLD = 800 ticks (~80 s); SJF decides every tick.",
          "Defaults: burst 2, confidence 50; queues numbered 1 (RR), 2 (SJF), 3 (FCFS) in ps.",
          "New system calls: getprocs = 23, setsjf = 24, setnice = 25.",
          "LCG: a = 1103515245, c = 12345, m = 2^31; output bits 16..30; seed 1.",
          "CFS: nice 0 -> 1024, 5 -> 335, -5 -> 3121, 10 -> 110; L = 12, min_gran = 2; VRT_SCALE = 1000.",
          "Results: SJF 60.6/32.3/7.0 vs 61.0/31.5/7.4; CFS ratio 3.04 vs 3.06; RR 33.3% each; usertests pass on all."])
    b.h2("Questions and model answers")
    b.p("Levels: **[Basic]** definitions, **[Intermediate]** how the code works, **[Advanced]** design reasoning, "
        "concurrency and edge cases. Practise answering out loud before reading the answer.")
    Q = [
        ("Basic", "What is xv6 and why is it used in courses?",
         "A small Unix-like teaching OS from MIT, re-implementing Unix V6 for RISC-V. It contains the real mechanisms "
         "(processes, virtual memory, traps, system calls, file system, multi-core) in about 10k lines, so students can read and modify all of it."),
        ("Basic", "What is the difference between user mode and kernel mode?",
         "In user mode (U-mode) the CPU forbids privileged instructions and access to kernel memory; in supervisor mode "
         "(S-mode) the kernel has full control. The switch happens only through traps (system calls, exceptions, interrupts)."),
        ("Basic", "What is a system call? Name the steps of one in xv6.",
         "A request from a user program to the kernel. Stub puts the number in a7 and runs ecall -> uservec saves registers "
         "in the trapframe -> usertrap sees scause 8 -> syscall() looks up syscalls[a7] -> sys_xxx reads args with "
         "argint/argaddr -> result in trapframe->a0 -> return to user mode."),
        ("Basic", "Which files did you change to add getprocs?",
         "syscall.h (number), syscall.c (extern + table entry), sysproc.c (sys_getprocs), usys.pl (stub), user.h "
         "(prototype); plus defs.h (kgetprocs prototype), proc.c (kgetprocs), pinfo.h (struct), Makefile (UPROGS)."),
        ("Basic", "What are the process states in xv6?",
         "UNUSED, USED, SLEEPING, RUNNABLE, RUNNING, ZOMBIE. Only RUNNABLE processes can be scheduled; ZOMBIE means "
         "exited but not yet waited for."),
        ("Basic", "Why does init show PPID 0?",
         "init is created directly by the kernel (userinit), so its parent pointer is NULL; the assignment asks to report 0."),
        ("Basic", "What is a tick and how long is it?",
         "One timer interrupt; xv6 programs the timer 1,000,000 cycles ahead, about 0.1 s on QEMU. The global counter "
         "`ticks` is incremented by CPU 0."),
        ("Basic", "Explain FCFS, SJF and RR in one sentence each.",
         "FCFS runs jobs in arrival order without preemption; SJF runs the job with the shortest next burst; RR gives each "
         "job a fixed quantum in circular order."),
        ("Basic", "What is starvation and how does your MLFQ prevent it?",
         "A RUNNABLE process never getting the CPU. Aging: after 800 ticks of waiting a process moves up one queue, so "
         "eventually it reaches queue 1 where RR guarantees it a turn."),
        ("Basic", "What does `make qemu SCHEDULER=MLFQ CPUS=1` do?",
         "Builds xv6 with -DSCHED_MLFQ so only the MLFQ policy is compiled, creates the file-system image, and boots QEMU "
         "with one emulated CPU."),
        ("Basic", "What does Ctrl+P do?",
         "The console driver calls procdump(), which prints each process (pid, state, name; plus queue/wait/burst/conf or "
         "nice/vruntime in our builds) directly from the kernel, without locks."),
        ("Intermediate", "Why can't sys_getprocs simply write into buf?",
         "buf is a virtual address in the user's address space. The kernel uses a different page table, the address may be "
         "unmapped, read-only, or deliberately point into kernel memory. copyout() walks the user page table, checks "
         "permissions and the process size, and returns -1 on failure instead of crashing or corrupting the kernel."),
        ("Intermediate", "Why are argaddr/argint used instead of normal parameters?",
         "The handler is called by syscall() with no C parameters; the user's arguments are in the saved registers "
         "a0..a5 of the trapframe, and argraw() reads them."),
        ("Intermediate", "Explain the locking in kgetprocs.",
         "For each slot: acquire wait_lock (protects p->parent), then p->lock (protects state, pid, ...), copy to a local "
         "struct, release p->lock, read the parent's pid under the parent's lock alone, release wait_lock, then copyout "
         "with no locks held. Order matches kwait, at most one process lock at a time, no copyout under spinlocks."),
        ("Intermediate", "Why release p->lock before taking the parent's lock?",
         "Holding two process locks could deadlock: CPU 1 holds child then wants parent, while CPU 2 (another routine) holds "
         "parent then wants child. There is no global order between process locks, so we never hold two."),
        ("Intermediate", "Why not a kernel array of 64 pinfo?",
         "64 x 80 bytes = 5 KB, larger than the 4 KB kernel stack; overflowing it corrupts memory silently. One entry at a "
         "time keeps the 'no locks during copyout' principle."),
        ("Intermediate", "How does getprocs handle max smaller/larger than the number of processes?",
         "The loop stops after max entries, so a smaller max returns exactly max; a larger max returns the actual number of "
         "non-UNUSED processes. max < 0, or NULL with max > 0, returns -1; max = 0 returns 0."),
        ("Intermediate", "Why does ps print one line with a single write()?",
         "xv6's printf calls write() once per character; concurrent printers interleave characters. Building the line in a "
         "buffer and writing it at once keeps lines intact."),
        ("Intermediate", "Where does a new process enter the MLFQ, and what are the exceptions?",
         "In queue 3 (FCFS), set in sched_proc_init() from allocproc(). init (in userinit) and the shell (child of init, in "
         "kfork) start in queue 1."),
        ("Intermediate", "How is the RR quantum implemented without changing the timer?",
         "Each tick increments p->qticks of the running process (sched_tick). After the interrupt, usertrap/kerneltrap call "
         "yield() only if sched_should_yield() says qticks >= RR_QUANTUM. qticks resets when the process is dispatched."),
        ("Intermediate", "What does rr_last do?",
         "It stores, per CPU, the index of the last RR process run, so the next search starts after it and RR processes get "
         "turns in circular order instead of always favouring low indices."),
        ("Intermediate", "Walk through one SJF decision for P1 (10,80), P2 (8,60), P3 (12,90).",
         "Sort by burst: P2, P1, P3. Draw r in 0..99; if r <= 60 run P2 (prob 0.61). Else draw again; if r <= 80 run P1 "
         "(0.39 x 0.81 = 0.316). Else run P3, the last (0.074)."),
        ("Intermediate", "How is FCFS order defined, and why qentry rather than creation time?",
         "By qentry, the tick the process last entered its queue. Subtle point: nothing is ever promoted INTO queue 3 "
         "(it is the lowest), so for FCFS qentry always equals the creation tick in this design. The rule matters in general "
         "(and is implemented generally: qentry is updated on every promotion), so that a process is ordered by its arrival "
         "in a queue, not by its age."),
        ("Intermediate", "When does the waiting time increase and when is it reset?",
         "Increases by 1 each global tick only while RUNNABLE (CPU 0's aging pass). Reset to 0 when the process is dispatched, "
         "when it wakes up, and when it is promoted."),
        ("Intermediate", "Why does only CPU 0 run the aging pass?",
         "Every CPU gets its own timer interrupts. If each did aging, waiting time would advance N times per tick with N CPUs. "
         "CPU 0 is also the one that increments the global ticks counter."),
        ("Intermediate", "Explain your LCG choice.",
         "x' = (1103515245 x + 12345) mod 2^31. Hull-Dobell: c odd (coprime with 2^31), a-1 divisible by 2 and by 4 -> full "
         "period 2^31. Use bits 16..30 because low bits of a power-of-two LCG are weak. Lock it because CPUs share the state."),
        ("Intermediate", "What does setsjf do and why does it exist?",
         "Sets burst and confidence of a process (validated: burst >= 1, 0 <= confidence <= 100). The assignment allows a "
         "helper call so tests can create processes with different estimates."),
        ("Intermediate", "What is vruntime and how is it updated?",
         "Weighted CPU time: each tick of running adds 1024/weight (x1000 for fixed point). Heavier processes advance more "
         "slowly, so the 'run the smallest vruntime' rule gives them more CPU."),
        ("Intermediate", "Compute the CFS slices for weights 1024, 1024, 335.",
         "Sum 2383. 12 x 1024 / 2383 = 5.16 -> 5 for each nice-0 process; 12 x 335 / 2383 = 1.69 -> max(2, 1) = 2."),
        ("Intermediate", "What does setnice validate?",
         "pid > 0 and existing (not UNUSED), and -20 <= nice <= 19; otherwise -1. On success it sets nice and weight and returns 0."),
        ("Advanced", "Why is it safe to acquire p->lock inside clockintr?",
         "A CPU disables interrupts while it holds any spinlock (push_off). So when a timer interrupt is handled, the "
         "interrupted code on that CPU holds no spinlock, and acquiring p->lock cannot self-deadlock. Other CPUs simply make "
         "us spin briefly. The original clockintr already does this via wakeup(&ticks)."),
        ("Advanced", "Why is `ticks` read without tickslock in sched_proc_init?",
         "allocproc holds p->lock. sys_pause acquires tickslock then (in sleep_prepare) p->lock. Taking tickslock under p->lock "
         "would create the opposite order and a possible deadlock. An aligned 32-bit load is atomic on RISC-V, and an "
         "approximately current value is enough for FCFS ordering."),
        ("Advanced", "Describe the 'snapshot, decide, re-validate' pattern in mlfq_pick.",
         "Lock each process briefly and copy its fields; decide on the copies with no locks; then lock the winner and re-check "
         "it is still RUNNABLE in the same queue; if not, retry. It allows multi-process decisions while holding at most one "
         "process lock."),
        ("Advanced", "Could two CPUs pick the same process?",
         "No. Both may choose it from their snapshots, but the switch happens only after acquiring p->lock and seeing state "
         "RUNNABLE; the first CPU sets RUNNING under the lock, so the second sees RUNNING and retries."),
        ("Advanced", "Why does sched_pick return with the lock held?",
         "The scheduler must set state = RUNNING and call swtch while holding p->lock; releasing between the check and the "
         "switch would let another CPU take the same process."),
        ("Advanced", "What did usertests 'preempt' reveal about MLFQ?",
         "Three infinite loops in FCFS occupy all CPUs non-preemptively; the test process waits RUNNABLE in FCFS until aging "
         "promotes it after 800 ticks; then a spinner yields to the higher queue and the test kills them. Convoy effect + aging."),
        ("Advanced", "Why does SJF decide every tick in your design? What if it were non-preemptive?",
         "To turn the confidence lottery into CPU shares ('smaller burst runs more'). Non-preemptive SJF would let a CPU-bound "
         "winner run until it ends; the others would only progress via aging to queue 1. Both are defensible; the expected "
         "output in the assignment fits the per-tick interpretation, and SJF_QUANTUM is a constant you can change."),
        ("Advanced", "Is the measured SJF share statistically consistent with the theory?",
         "Yes: standard deviation sqrt(p(1-p)/n) is about 2.8% for p = 0.61, n = 300; the measured 60.6% is 0.4% away. With "
         "n = 1000 the deviation shrinks to 1.5% and the measurement is 0.9% away."),
        ("Advanced", "Why does the scheduler serve higher queues when a FCFS process is running?",
         "On each tick sched_should_yield() calls higher_runnable(): if any RUNNABLE process is in a higher queue, the FCFS "
         "process yields. Without this, FCFS's non-preemption would violate 'always serve the highest non-empty queue'."),
        ("Advanced", "Why must vruntime be lifted to min_vruntime on wake-up?",
         "A sleeper's vruntime did not grow while it slept; compared with running processes it would be far behind and would "
         "monopolise the CPU until catching up. Lifting it bounds its advantage to about one slice."),
        ("Advanced", "Why is min_vruntime monotonic and only updated at dispatch?",
         "Computing the exact minimum during wakeup would require locking other processes while holding the waking one "
         "(two process locks). A monotonic global updated when the minimum is dispatched gives the same guarantee "
         "approximately, under a leaf lock."),
        ("Advanced", "Why does a new process start at min_vruntime + a small debit, not exactly at min_vruntime?",
         "vruntime only grows on clock ticks. Processes that fork and exit within one tick are never charged. With newcomers "
         "placed exactly at min_vruntime, there was always one at the minimum, so min_vruntime stopped advancing and init "
         "(woken just above it) starved. Zombies filled proc[] and fork failed (usertests reparent, CPUS=1). The debit (one "
         "min_gran slice, like Linux's START_DEBIT) keeps min_vruntime moving, so everyone eventually runs."),
        ("Advanced", "What is the complexity of your CFS pick, and why is it acceptable?",
         "O(NPROC) = 64 per decision. Linux uses a red-black tree (O(log n)) because it may have thousands of tasks; the "
         "assignment explicitly accepts a linear scan."),
        ("Advanced", "What are the risks of integer arithmetic in CFS?",
         "Precision loss: 1024/335 = 3 (2% error), 1024/88761 = 0 (a nice -20 process would never advance). Scaling by 1000 "
         "before dividing fixes it (3056; 11). Overflow is not a concern with uint64."),
        ("Advanced", "Is getprocs' output a consistent snapshot?",
         "Each entry is internally consistent (read under its locks) but entries are read at different moments; a process may "
         "exit or appear in between. This is the usual trade-off (Linux /proc behaves the same)."),
        ("Advanced", "What would you change to support decreasing priorities?",
         "If a process uses its full quantum in queue 1, move it to queue 2 (and from 2 to 3 after a long burst); keep aging "
         "upwards. That is classic MLFQ and favours interactive jobs."),
        ("Advanced", "How would you learn burst times instead of setting them?",
         "When a process stops running (blocks or is preempted) measure the burst t, then burst = α t + (1-α) burst "
         "(exponential averaging), with α = 0.5 for example; confidence could depend on how stable recent bursts were."),
        ("Advanced", "Why does the Makefile use .schedconfig?",
         "make rebuilds based on file timestamps, not command-line variables. Writing the configuration to a file (only when "
         "it changes) and making all objects depend on it forces a rebuild when SCHEDULER/AGING changes, preventing a kernel "
         "with mixed schedulers."),
        ("Advanced", "Why are the scheduler functions called from both usertrap and kerneltrap?",
         "A timer interrupt can arrive while the process runs user code (usertrap) or kernel code, e.g. during a system call "
         "(kerneltrap). Both must apply the same yield policy."),
        ("Advanced", "Why can a SLEEPING process not accumulate waiting time?",
         "It is not competing for the CPU; it is waiting for an event. Counting it would promote I/O-bound processes merely for "
         "sleeping. The assignment states waiting increases only in RUNNABLE."),
    ]
    for i, (lvl, q, a) in enumerate(Q, 1):
        b.qa(i, q, a, lvl)
    b.h2("Challenging 'trap' questions an examiner may ask")
    T = [
        ("Your SJF is 'random'. Isn't that unfair?",
         "It is intentionally probabilistic: low confidence means the estimate may be wrong, so we sometimes skip the "
         "'shortest' job. Every job has a non-zero chance each tick (the last always wins otherwise), so no job in queue 2 starves."),
        ("If I set confidence 100 for everyone, what happens?",
         "r <= 100 always holds, so the shortest-burst process always wins: pure SJF within queue 2 (longer jobs then depend on "
         "aging to reach queue 1)."),
        ("If confidence is 0?",
         "r <= 0 only when r = 0 (1% chance), so the first process wins 1% of the time and the last process wins most decisions."),
        ("What happens to a process killed while in FCFS?",
         "kill sets p->killed (and makes a sleeper RUNNABLE); the process exits the next time it returns to user space or "
         "checks killed(). The queue does not matter."),
        ("Can a process be in two queues?",
         "No: there are no physical queues; `queue` is a field, so each process has exactly one queue number. 'Queue' order "
         "is computed on demand from the fields."),
        ("Why not use real linked-list queues?",
         "With 64 slots, scanning is simple and avoids keeping list membership consistent across fork/exit/sleep under locks. "
         "For large systems lists or trees are better."),
        ("What happens if two processes have equal vruntime?",
         "The smaller PID is chosen, making the scheduler deterministic (assignment requirement)."),
        ("Does your RR kernel still behave like the original?",
         "The scan order is identical, but the quantum is now 5 ticks instead of 1, as required by step 4-1."),
    ]
    for i, (q, a) in enumerate(T, 1):
        b.qa("T%d" % i, q, a)
    b.h2("Common mistakes and misconceptions")
    b.bl(["Saying the kernel 'reads the user buffer directly': it must use copyout/copyin.",
          "Confusing **RUNNABLE** (ready) with **RUNNING** (on a CPU) or with SLEEPING (waiting for an event).",
          "Thinking aging decreases priority: here it only increases it; priorities never go down.",
          "Saying SJF needs the real burst time: it uses an estimate; that's why it is 'approximate'.",
          "Saying a larger nice means more CPU: it is the opposite (nice = being nice to others).",
          "Saying vruntime is real time: it is weighted time (Δt x 1024 / w).",
          "Holding a spinlock while calling copyout, or holding two process locks: both are design errors.",
          "Forgetting that each CPU has its own timer: per-CPU accounting, but aging once per global tick.",
          "Changing the timer interval to get a quantum: forbidden; the quantum is counted in ticks."])
    b.h2("Topics that need extra attention")
    b.bl(["Locking rules (Chapter 2.7, 5, 6): most 'why' questions end here.",
          "The system call path (Figure 2.2): be able to draw it on a board.",
          "The SJF probability calculation and the LCG justification.",
          "vruntime, weights, slice formula and min_vruntime.",
          "Your interpretations (Chapter 10.3): be ready to justify each."])
    b.h2("Mock examination protocol")
    b.p("After reading this guide, ask Claude (in the same chat) to examine you: it will ask one question at a time, wait "
        "for your answer, grade it, explain what was missing, and gradually increase the difficulty, covering theory, code, "
        "and presentation skills.")


def ch_presentation(b):
    b.h1("Presentation")
    b.h2("Structure and timing (about 12-15 minutes + questions)")
    b.table([["#", "Slide", "Time"],
             *[[str(i), s["title"], t] for i, (s, t) in enumerate(zip(SLIDES, ["0:30", "1:00", "1:00", "1:00", "1:30", "1:00",
                                                                             "1:30", "0:45", "1:00", "1:30", "1:00", "1:15",
                                                                             "1:00", "0:45", "0:45", "0:30"]), 1)]],
            [8, 140, 22])
    b.call("rec", ["Keep a terminal with xv6 already booted (`make qemu SCHEDULER=MLFQ CPUS=1 AGING=100`) for a live demo "
                   "after slide 11 or at the end (Chapter 13).",
                   "Look at the examiners, not the slides; the slide holds keywords, you hold the explanation.",
                   "When you do not know an answer, say what you do know and how you would find out (e.g. 'I would check "
                   "the lock order in kwait')."])
    b.h2("Slides with speaking notes")
    for i, s in enumerate(SLIDES, 1):
        b.h3("Slide %d - %s" % (i, s["title"]))
        content = ([s["subtitle"]] if s.get("subtitle") else []) + s["bullets"]
        b.call("define", "**On the slide:**", content)
        b.call("say", s["say"])
        b.p("**Emphasise:** " + "; ".join(s["emph"]) + ".")
        b.p("**Likely questions:**")
        b.bl(s["qs"])
    b.h2("Complete speaking script (practise this aloud)")
    for i, s in enumerate(SLIDES, 1):
        b.p("**[Slide %d]** %s" % (i, s["say"]))


def ch_demo(b):
    b.h1("Live demonstration guide for the defence")
    b.p("A short, rehearsed demo is very convincing. Use `AGING=100` so aging happens in 10 seconds instead of 80, and "
        "say so explicitly ('the default is 800; I lowered it with a Makefile option to save time').")
    b.code("""# Demo 1 - Part 1 (any scheduler)
make qemu CPUS=3
$ ps
$ pstest                 # 14 PASS lines
Ctrl+P                   # compare with ps
Ctrl+A X

# Demo 2 - Part 2
make qemu SCHEDULER=MLFQ CPUS=1 AGING=100
$ ps                     # init, sh in 1-RR; ps itself in 3-FCFS
$ mlfqtest 300           # ~55 s: timeline, snapshots, shares
   (press Ctrl+P during the run to show queue/wait values live)

# Demo 3 - Part 3
make qemu SCHEDULER=CFS CPUS=1
$ cfstest                # ratio ~3.0
$ cfstest -t 150 -5 0 5 10   (Ctrl+P during the run: vruntimes close together)
make qemu SCHEDULER=RR CPUS=1
$ cfstest                # 33% each""", "Demo script")
    b.call("tip", "A nice live experiment under MLFQ: type `ps` while mlfqtest is running. ps starts in queue 3 behind "
           "the CPU-bound jobs and appears only after aging promotes it, which demonstrates starvation and aging live. "
           "Explain this before you press Enter so the delay looks intentional.")
    b.call("warn", "If QEMU does not start, check `qemu-system-riscv64 --version` (>= 7.2). If the build complains about "
           "the toolchain, see the assignment's installation section (packages for Ubuntu, Fedora, Arch, macOS, Docker).")


def ch_summary(b):
    b.h1("One-page summary: what you must know")
    b.table([["Topic", "Key points"],
             ["Project", "xv6-riscv; Part 1 getprocs+ps; Part 2 MLFQ (RR/SJF/FCFS + aging); Part 3 CFS + setnice; compile-time SCHEDULER"],
             ["System call path", "stub: a7 = number, ecall -> uservec -> usertrap (scause 8) -> syscall() -> syscalls[a7] -> sys_x -> a0 -> back"],
             ["getprocs", "argaddr/argint; wait_lock then p->lock; one proc lock at a time; copy to local pi; copyout without locks; init ppid 0; -1 on bad args"],
             ["Architecture", "mechanism (proc.c, trap.c) vs policy (sched.c); 6 hooks; -DSCHED_RR|MLFQ|CFS"],
             ["MLFQ rules", "Q1 RR (5 ticks) > Q2 SJF > Q3 FCFS; new -> Q3; init, sh -> Q1; no demotion; aging 800 ticks RUNNABLE -> up"],
             ["SJF", "sort by burst; r = rand 0..99; r <= conf -> run; last always runs; decide every tick; P = 61/31.6/7.4% for the example"],
             ["FCFS", "smallest qentry (last entry into this queue); no quantum; yields only to higher queues"],
             ["LCG", "a = 1103515245, c = 12345, m = 2^31; Hull-Dobell full period; bits 16..30; rand_lock"],
             ["Tick accounting", "every CPU: rtime++, qticks++ (+ vruntime); CPU 0: aging; yield if should_yield()"],
             ["CFS", "weight from nice (1024 at 0, x1.25/step); vruntime += 1024x1000/w per tick; smallest vruntime runs; slice = max(2, 12 w/Σw); min_vruntime for new/woken"],
             ["Locking rules", "never 2 proc locks; wait_lock before p->lock; no copyout under spinlock; no tickslock under p->lock; leaf locks ok"],
             ["Results", "pstest 14/14; usertests pass RR/MLFQ/CFS x 3 CPUs; promotions at 800/1603; SJF ±1%; CFS 3.04 vs 3.06; RR 33% each"],
             ["Limitations", "static bursts; no demotion; O(n) scans; non-atomic getprocs snapshot; tick granularity"],
             ["Interpretations", "SJF per tick; shell = child of init; qentry on queue entry only; per-entry copyout (4 KB stack)"]],
            [32, 138])


def appendix(b):
    b.h1("Appendix A - Complete source of kernel/sched.c")
    b.longcode(open(XV6 + "kernel/sched.c").read(), "kernel/sched.c")
    b.h1("Appendix B - All changes to existing xv6 files (git diff)")
    import subprocess
    diff = subprocess.run(["git", "-C", XV6, "diff", "fa2ddcb", "HEAD", "--", "kernel/proc.h", "kernel/proc.c",
                           "kernel/trap.c", "kernel/syscall.h", "kernel/syscall.c", "kernel/sysproc.c", "kernel/defs.h",
                           "user/user.h", "user/usys.pl", "Makefile"], capture_output=True, text=True).stdout
    b.p("Lines starting with `+` were added, `-` removed. Context lines show where each change lives.")
    b.longcode(diff, "git diff fa2ddcb..HEAD (existing files)")
    b.h1("Appendix C - User programs")
    for f in ["user/pslib.c", "user/pstest.c", "user/mlfqtest.c", "user/cfstest.c"]:
        b.longcode(open(XV6 + f).read(), f)
    b.h1("Appendix D - Glossary of abbreviations")
    b.table([["Abbreviation", "Meaning"],
             ["OS", "Operating System"], ["CPU", "Central Processing Unit (here: one hart/core)"],
             ["hart", "hardware thread (RISC-V term for a core)"], ["PCB", "Process Control Block (struct proc)"],
             ["PID / PPID", "Process ID / Parent Process ID"], ["RISC-V", "open Reduced Instruction Set Computer architecture, 5th generation"],
             ["U/S/M-mode", "User / Supervisor / Machine privilege mode"], ["QEMU", "Quick EMUlator, machine emulator"],
             ["FCFS", "First Come, First Served"], ["SJF", "Shortest Job First"], ["RR", "Round Robin"],
             ["MLFQ", "Multi-Level Feedback Queue"], ["CFS", "Completely Fair Scheduler (Linux 2.6.23 - 6.5)"],
             ["EEVDF", "Earliest Eligible Virtual Deadline First (Linux scheduler since 6.6)"],
             ["LCG", "Linear Congruential Generator"], ["UART", "Universal Asynchronous Receiver-Transmitter (serial console)"],
             ["PLIC", "Platform-Level Interrupt Controller"], ["ecall / sret", "RISC-V instructions: trap to higher mode / return from supervisor trap"],
             ["scause / sepc", "RISC-V registers: cause of trap / PC where it happened"],
             ["UPROGS", "Makefile list of user programs copied into fs.img"], ["fs.img", "disk image with the xv6 file system"],
             ["vruntime", "virtual runtime (CFS)"], ["min_gran", "minimum granularity: smallest CFS slice"]], [40, 130])
