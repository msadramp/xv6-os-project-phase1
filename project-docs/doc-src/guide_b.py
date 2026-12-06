# guide_b.py -- implementation chapters (Part 1, Part 2, Part 3)
from engine import *
import diagrams as D

XV6 = "/home/user/xv6-riscv/"


def src(path, start, end=None, include_end=True):
    """Extract source text from the real file between two marker lines."""
    s = open(XV6 + path).read()
    i = s.index(start)
    if end is None:
        return s[i:]
    j = s.index(end, i + len(start))
    if include_end:
        j += len(end)
    return s[i:j]


def ch_part1(b, R):
    b.h1("Part 1 - the getprocs system call and ps")
    b.h2("Goal and why it is needed")
    b.p("The process table `proc[NPROC]` lives in kernel memory. User programs cannot read it (protection), so before "
        "this project the only way to see processes was Ctrl+P, which calls the kernel's debugging function "
        "`procdump()` and prints to the console. Part 1 adds a proper interface: a system call that copies a safe "
        "summary of each process into a buffer provided by the user program, and the classic Unix tool `ps` on top of it. "
        "Later parts reuse it to observe the schedulers.")
    b.h2("Step 1 - a structure shared by kernel and user: kernel/pinfo.h")
    b.p("The kernel and the user program must agree byte-for-byte on the layout of the data being copied. The safest way "
        "is a single header compiled by both sides. It is included by `kernel/proc.h` and by `user/user.h` (as the "
        "assignment suggests).")
    b.code(src("kernel/pinfo.h", "enum procstate", "};\n\n#endif"), "kernel/pinfo.h (essential part)")
    b.bl(["The five fields of the assignment come first (`pid, ppid, state, sz, name`). Part 2 asks for `queue, wait, burst, "
          "confidence`; `nice, weight, vruntime, rtime` were added for Part 3 and for measurements.",
          "`enum procstate` was **moved** here from `proc.h`, so `ps` can translate `state` using the very same numbering "
          "as the kernel. Changing the order of states in one place can no longer break the other.",
          "`#ifndef PINFO_H ... #endif` is an **include guard**: if the header is included twice, the second copy is skipped."])
    b.h2("Step 2 - registering a new system call (5 places)")
    b.table([["#", "File", "Change", "Why"],
             ["1", "`kernel/syscall.h`", "`#define SYS_getprocs 23`", "the number user space puts in register a7"],
             ["2", "`kernel/syscall.c`", "`extern uint64 sys_getprocs(void);` and `[SYS_getprocs] = sys_getprocs,`", "dispatch table: number -> handler"],
             ["3", "`kernel/sysproc.c`", "`sys_getprocs()`", "read arguments, call the implementation"],
             ["4", "`user/usys.pl`", "`entry(\"getprocs\");`", "generates the assembly stub (li a7, SYS_getprocs; ecall; ret)"],
             ["5", "`user/user.h`", "`int getprocs(struct pinfo *buf, int max);`", "C prototype so user programs compile"]],
            [7, 33, 70, 60])
    b.p("Plus: `kernel/defs.h` declares `kgetprocs()` so `sysproc.c` can call it, and the Makefile adds `ps` and "
        "`pstest` to `UPROGS` so they are copied into the file-system image. The same 5 steps were repeated for "
        "`setsjf` (number 24) and `setnice` (number 25).")
    b.code("""# generated user/usys.S for getprocs
.global getprocs
getprocs:
 li a7, SYS_getprocs     # a7 = 23
 ecall                   # trap into the kernel
 ret                     # a0 holds the return value""", "What usys.pl generates")
    b.h2("Step 3 - the handler: sys_getprocs()")
    b.code(src("kernel/sysproc.c", "// int getprocs(struct pinfo *buf, int max);", "return kgetprocs(buf, max);\n}"), "kernel/sysproc.c")
    b.p("`argaddr(0, &buf)` reads argument 0 (register a0 saved in the trapframe) as an address; `argint(1, &max)` "
        "reads argument 1 as an int. Note the type `uint64` for `buf`: inside the kernel it is just a number that "
        "means something only in the *user's* page table. The work is delegated to `kgetprocs()` in proc.c, because it "
        "needs `proc[]` and `wait_lock`, which are private to proc.c.")
    b.h2("Step 4 - the implementation: kgetprocs(), line by line")
    b.code(src("kernel/proc.c", "int\nkgetprocs(uint64 addr, int max)", "  return n;\n}"), "kernel/proc.c")
    b.nl(["**Argument check.** `max < 0` is invalid; a NULL buffer with `max > 0` is invalid; both return -1. `max == 0` "
          "legitimately returns 0. A bad (non-NULL) pointer is detected later by `copyout`.",
          "**Loop** over all 64 slots, stopping early when `max` entries were written; so `max` smaller than the number of "
          "processes returns exactly `max`, and a larger `max` returns the real count.",
          "`acquire(&wait_lock)` then `acquire(&p->lock)`: **the same order as `kwait()`**. `p->parent` is protected by "
          "`wait_lock`, the other fields by `p->lock`.",
          "UNUSED slots are skipped (locks released first!).",
          "Fields are copied into a local `struct pinfo pi` (on the kernel stack). `memset` clears padding bytes so no "
          "stale kernel stack data leaks to user space (a small security detail).",
          "`release(&p->lock)` **before** looking at the parent: we never hold two process locks at once. The parent "
          "pointer stays valid because we still hold `wait_lock` (a parent can only be freed by `kwait()` / re-parented by "
          "`kexit()`, which both need `wait_lock`). Then the parent's lock is taken alone to read its pid. init has no "
          "parent -> ppid 0, as the assignment requires.",
          "`release(&wait_lock)`: now **no spinlock is held**, so `copyout()` may safely run (it may need to fault in a "
          "lazily-allocated user page). It translates `addr + n*sizeof(pi)` through the caller's page table and copies; "
          "if the address is invalid it returns -1 and so do we.",
          "Return `n`, the number of entries written."])
    b.fig(D.lock_order(), "Figure 5.1 - Lock sequence for each process slot in getprocs().")
    b.call("assume", "The assignment suggests collecting everything into a temporary kernel array, releasing locks, then "
           "calling copyout once. A `struct pinfo[64]` is 64 x 80 = 5,120 bytes, but **an xv6 kernel stack is a single "
           "4,096-byte page**, so a local array would overflow it and corrupt memory. The implementation therefore applies "
           "the same principle per entry (a temporary of one element). Trade-off: each process is read consistently, but the "
           "table is not one atomic snapshot (a process could exit between two entries), which is also how Linux `/proc` behaves.")
    b.call("tip", "Typical defence questions here: *Why copyout and not memmove?* (user address is virtual, belongs to "
           "another address space, may be invalid or even point into the kernel; copyout checks and translates). *Why can't you "
           "call copyout while holding a spinlock?* (it may block/page-fault; and holding a spinlock disables interrupts, so "
           "long operations under it hurt the whole CPU). *Why wait_lock before p->lock?* (global lock order prevents deadlock).")
    b.h2("Step 5 - ps and the helper library")
    b.code(src("user/ps.c", "int\nmain", None), "user/ps.c")
    b.p("`ps_print()` (in `user/pslib.c`) calls `getprocs(table, NPROC)` and prints one line per entry. Three details "
        "that are easy to be asked about:")
    b.bl(["**Global array**: `static struct pinfo table[NPROC]` is global, not local, because an xv6 *user* stack is also "
          "only one 4 KB page.",
          "**No field widths in xv6 printf**: xv6's `printf` supports only `%d %x %p %s %c` (and `%l` variants), with no "
          "`%-8s`, so `lb_str/lb_int` pad columns manually.",
          "**One write() per line**: xv6's printf issues one `write()` system call per character. When several processes "
          "print at the same time, characters interleave ('PPIIDD'). `struct linebuf` assembles a full line and writes it "
          "at once. This matters for mlfqtest where three children print concurrently.",
          "The state number is translated to text (`RUNNING`, `SLEEPING`, ...) using the shared enum, as required.",
          "Extra columns appear automatically: MLFQ builds show QUEUE/WAIT/BURST/CONF/RTIME, CFS builds show "
          "NICE/WEIGHT/VRUNTIME/RTIME (the same `-DSCHED_xxx` flag reaches user code)."])
    b.h2("Step 6 - the test program pstest")
    b.p("pstest builds a known family: child A blocks reading an empty pipe (SLEEPING), child B spins (RUNNING/RUNNABLE), child C forks a "
        "grandchild D and both sleep; D's pid is sent to the parent through a pipe. It then runs `ps` (fork+exec) for a "
        "visual comparison with Ctrl+P and performs automatic checks:")
    b.code(R["part1"], "Real output: ps and pstest on the RR kernel, 3 CPUs (test_logs/part1_rr3.txt)")
    b.call("fact", "Result: 14/14 checks pass. pstest also passed on the MLFQ and CFS kernels with 3 CPUs "
           "(first lines of test_logs/usertests_mlfq.txt and usertests_cfs.txt). Ctrl+P lists the same processes as ps.")
    b.call("fact", "Why child A waits on a pipe and not in `pause()`: the final check found that with CPUS=1 child A was "
           "sometimes RUNNABLE instead of SLEEPING. The reason: `pause(n)` sleeps on `&ticks`, and every clock tick wakes "
           "ALL pausing processes so they can re-check the time and go back to sleep. On one CPU the spinning child B holds "
           "the CPU for up to 5 ticks, so A can sit in RUNNABLE until it gets the CPU. Ordinary xv6 behaves the same, so "
           "this was a test bug, not a kernel bug. An empty pipe only wakes its reader when data arrives, so A is reliably "
           "SLEEPING. Good exam question: 'is a process in pause() always SLEEPING?' (No: it is woken every tick.)")
    b.call("fact", "After the fix pstest passes 14/14 on RR, MLFQ and CFS with both CPUS=1 and CPUS=3. On MLFQ with "
           "CPUS=1 it takes about 160 s: new processes start in the non-preemptive FCFS queue behind the spinning child B, "
           "so pstest and ps only get the CPU after aging (800 ticks) promotes them. That is the spec's convoy effect.")


def ch_part2(b, R):
    b.h1("Part 2 - the MLFQ scheduler")
    b.h2("Specification, restated simply")
    b.bl(["Three queues, highest priority first: **(1) Round Robin, (2) approximate SJF, (3) FCFS**.",
          "At any moment, pick from the highest queue that has a RUNNABLE process, using that queue's algorithm.",
          "**New processes start in queue 3.** Exceptions: `init` and the **shell** start in queue 1.",
          "**Priorities never decrease.** The only movement is up, by **aging**: 800 ticks of waiting -> one queue up.",
          "RR quantum = a few ticks (`RR_QUANTUM`, e.g. 5); do **not** change the timer interval.",
          "SJF: estimate + confidence, random choice using your own LCG. FCFS: order of the last entry into the queue.",
          "Choose at compile time (`SCHEDULER=MLFQ`); work on 1 and on several CPUs; protect fields with `p->lock`."])
    b.fig(D.mlfq_queues(), "Figure 6.1 - The three queues, where processes enter, and how aging moves them up.")
    b.h2("New per-process fields")
    b.code(src("kernel/proc.h", "  // Scheduling fields", "  int slice;"), "kernel/proc.h - added to struct proc")
    b.p("All are protected by `p->lock`, like the other fields above them. `struct cpu` also gained `rr_last`: the index "
        "in `proc[]` of the last RR process this CPU ran, so the next RR search continues after it (the assignment's hint). "
        "Being per-CPU, it needs no lock: only its own CPU touches it.")
    b.h2("Constants: kernel/sched.h")
    b.code(src("kernel/sched.h", "// ---------------- Round Robin", "#define DEFAULT_CONFIDENCE 50 // initial confidence of a new process"), "kernel/sched.h (MLFQ part)")
    b.h2("Initial values and the two exceptions")
    b.code(src("kernel/sched.c", "void\nsched_proc_init(struct proc *p)", "  p->vruntime = cfs_min() + CFS_START_DEBIT;\n}"), "kernel/sched.c - called by allocproc() with p->lock held")
    b.p("Every new process starts in `Q_FCFS` with burst 2 and confidence 50 (assignment defaults); `qentry` records "
        "the tick it entered the queue. The exceptions are handled in proc.c:")
    b.code("""// userinit(): the very first process
  p->queue = Q_RR; // init is an exception: it starts in the RR queue

// kfork(): np is the child, p the parent, np->lock is held here
  if (p == initproc)
    np->queue = Q_RR;   // the only child init forks is the shell""", "kernel/proc.c")
    b.call("assume", "**How the shell is recognised.** init (user/init.c) forks exactly one child and execs `sh` in it. "
           "So 'child of init' is the shell. This is decided at `fork` time from a pointer comparison, instead of comparing "
           "the program name in `exec`, which would be fragile (any program called `sh` would get top priority). "
           "If the shell exits, init starts a new one, which again gets queue 1.")
    b.call("warn", "Reading `ticks` in `sched_proc_init` without `tickslock` is **deliberate**. An aligned 32-bit read is "
           "atomic on RISC-V, and taking `tickslock` here (while `p->lock` is held) would create the order "
           "p->lock -> tickslock, while `sys_pause` uses tickslock -> p->lock: a potential deadlock.")
    b.h2("Counting time: sched_tick() and aging")
    b.code(src("kernel/sched.c", "void\nsched_tick(void)", "    mlfq_age();\n#endif\n}"), "kernel/sched.c - called from clockintr() on every CPU")
    b.code(src("kernel/sched.c", "static void\nmlfq_age(void)", "    release(&p->lock);\n  }\n}"), "kernel/sched.c - aging")
    b.bl(["Each CPU has its own timer, so each CPU charges one tick to **its own** running process: `rtime` (total "
          "CPU time, for statistics) and `qticks` (ticks used in the current quantum).",
          "Only **CPU 0** runs the aging pass, so waiting time advances exactly once per global tick (otherwise with 3 CPUs "
          "waiting would count 3 times as fast).",
          "`wait` grows **only while RUNNABLE** (not while SLEEPING or RUNNING), as the assignment says.",
          "At `AGING_THRESHOLD` (800) a process moves up one queue, `wait` restarts at 0 and `qentry` becomes 'now', so in "
          "the new queue it is ordered by its arrival there (important for FCFS order).",
          "`wait` is also reset to 0 when the process is dispatched (`sched_dispatch`) and when it wakes up. So a process "
          "that ran or blocked starts counting again from zero, as required."])
    b.call("tip", "*Is it safe to take p->lock inside an interrupt handler?* Yes, here: interrupts are disabled on a CPU "
           "whenever it holds any spinlock, so the interrupted code cannot be holding p->lock on this CPU. The original "
           "`clockintr` already does the same thing through `wakeup(&ticks)`, which acquires every process lock.")
    b.h2("Choosing the next process: mlfq_pick()")
    b.code(src("kernel/sched.c", "static struct proc *\nmlfq_pick(void)", "  return 0; // nothing to run\n}"), "kernel/sched.c")
    b.h3("Level 1 - Round Robin")
    b.p("Scan circularly starting after `c->rr_last`; the first RUNNABLE process in `Q_RR` is returned **with its lock "
        "still held** (the scheduler needs it locked to switch). The quantum is enforced elsewhere: `sched_should_yield()` "
        "returns true when `qticks >= RR_QUANTUM`.")
    b.h3("Snapshot for levels 2 and 3")
    b.p("SJF needs to compare many processes, but we may hold only one process lock at a time. So each process is locked "
        "briefly, its relevant fields are copied into a small `struct cand`, and it is unlocked. Decisions are made on "
        "the snapshot. Because another CPU may have changed the chosen process in the meantime, the winner is "
        "**re-locked and re-checked** (`state == RUNNABLE` and still in that queue); if the check fails we `goto retry`. "
        "This 'snapshot, decide, re-validate' pattern is the standard way to make multi-object decisions without holding "
        "many locks.")
    b.h3("Level 2 - approximate SJF with confidence")
    b.nl(["Sort the RUNNABLE SJF candidates by `burst` ascending (ties: smaller pid). Insertion sort: at most 64 items.",
          "Walk the sorted list. For each process draw r = random 0..99. If **r <= confidence**, choose it. Otherwise "
          "move to the next one.",
          "The **last** process is chosen regardless of confidence (the assignment's rule)."])
    b.p("**Worked example (the assignment's table).** P1: burst 10, conf 80; P2: burst 8, conf 60; P3: burst 12, conf 90. "
        "Sorted: P2, P1, P3. P2 runs if r <= 60: 61 of the 100 possible values (0..60), probability 0.61. Otherwise "
        "(0.39), P1 runs if r <= 80: 0.81. Otherwise P3 runs. So P(P2)=0.61, P(P1)=0.39 x 0.81 = 0.316, P(P3)=0.39 x 0.19 = 0.074.")
    b.fig(D.sjf_tree(), "Figure 6.2 - Probability tree of one SJF decision for the example table.")
    b.call("assume", "**When does SJF decide?** The assignment says 'at the beginning of each decision round' and that "
           "'in queue 2 the process with smaller burst time runs more'. If SJF were non-preemptive, the winner of a single "
           "lottery would run until it finished and 'runs more' would not be a matter of degree. The implementation therefore "
           "makes a **new decision every tick** (`SJF_QUANTUM = 1`, configurable): the probabilities above become long-run CPU "
           "shares, which is exactly what the expected output describes. FCFS, in contrast, is non-preemptive within its level.")
    b.h3("Level 3 - FCFS")
    b.p("Pick the RUNNABLE FCFS process with the smallest `qentry` (the tick it last entered queue 3; ties: smaller pid). "
        "It runs until it blocks or exits, i.e. `sched_should_yield()` does not apply a quantum to FCFS. It is preempted "
        "only when a process in a higher queue becomes RUNNABLE (`higher_runnable()`), because the scheduler must always "
        "serve the highest non-empty queue.")
    b.call("assume", "`qentry` is changed only when the process enters a queue (creation, promotion), not when it wakes up "
           "from sleep. The assignment specifies 'the last time the process entered *this queue*', and sleeping does not "
           "change the queue.")
    b.h2("When to give up the CPU: sched_should_yield()")
    b.code(src("kernel/sched.c", "int\nsched_should_yield(void)", None), "kernel/sched.c")
    b.code("""// trap.c, usertrap() and kerneltrap(): originally "if (which_dev == 2) yield();"
  if (which_dev == 2 && sched_should_yield())
    yield();""", "kernel/trap.c")
    b.h2("The random number generator (LCG)")
    b.code(src("kernel/sched.c", "#define LCG_A 1103515245ULL", "  return krand() % 100;\n}"), "kernel/sched.c")
    b.p("**Choice of constants and justification** (the assignment asks you to justify a, c, m):")
    b.bl(["**m = 2^31**: large period possible, and `mod 2^31` is a cheap bit operation.",
          "**Hull-Dobell theorem**: an LCG with c != 0 has the full period m for every seed if and only if (1) c and m are "
          "coprime, (2) a-1 is divisible by all prime factors of m, (3) a-1 is divisible by 4 if m is. Check: c = 12345 is odd, "
          "so coprime with 2^31; the only prime factor of m is 2, and a-1 = 1103515244 = 4 x 275878811, divisible by 2 and by 4. "
          "**So the period is 2^31 (about 2.1 billion).**",
          "These are the well-known ANSI C / glibc `rand()` constants, so they are widely tested.",
          "**Known weakness** of power-of-two moduli: low bits have short periods (bit 0 alternates 0,1,0,1). Therefore "
          "`krand()` returns bits 16-30, like glibc, before reducing modulo 100. The modulo bias (32768 = 327 x 100 + 68) "
          "is about 0.3% for some values: negligible here.",
          "**Seed** fixed to 1: runs are reproducible, which helps debugging. **Lock** `rand_lock` because several CPUs may "
          "draw numbers at the same time (the read-modify-write of the state must be atomic)."])
    b.h2("Choosing the scheduler at compile time")
    b.code(src("kernel/proc.c", "    int found = 0;\n#ifdef SCHED_RR", "#endif\n    if (found == 0) {"), "kernel/proc.c scheduler()")
    b.p("`run(c, p)` is the original switching code moved into a helper so both branches share it, with one addition: "
        "`sched_dispatch(p)` gives the process a fresh quantum and resets its waiting time.")
    b.h2("Results")
    b.p("The test `mlfqtest` runs three CPU-bound jobs with the assignment's example values. Each job prints when it "
        "notices it was promoted, two jobs print ps snapshots at checkpoints, and the parent compares measured CPU shares "
        "in a measurement window (after all jobs reached SJF) with the theoretical probabilities.")
    b.fig(D.timeline(), "Figure 6.3 - Expected timeline for mlfqtest on one CPU.")
    b.code(R["mlfq800"], "Real output: make qemu SCHEDULER=MLFQ CPUS=1 (aging 800), $ mlfqtest  (test_logs/mlfq_a800.txt)")
    b.fig(grouped_bars("SJF level, 300-tick window, aging 800", ["P2 (burst 8)", "P1 (burst 10)", "P3 (burst 12)"],
                       [60.6, 32.3, 7.0], [61.0, 31.5, 7.4], "Measured share", "Expected share", ymax=80),
          "Figure 6.4 - CPU share in the SJF level: measured vs probability model (values from the run above).")
    b.p("How to read the output (this is what the assignment wants explained in the report):")
    b.bl(["**t=+400 snapshot**: all three jobs in `3-FCFS`, the shell and init in `1-RR`. P1 (first arrival) is RUNNING "
          "and has used 400 ticks; P2 and P3 are RUNNABLE with WAIT=400: FCFS lets P1 run without preemption.",
          "**t=+800/+809**: P2 and P3 waited 800 ticks and were promoted to SJF. (P3 prints 9 ticks later simply because it "
          "first had to get the CPU to notice; the promotion itself happened in the same tick.) P1 is preempted because a "
          "higher queue has work.",
          "**t=+1200 snapshot**: P1 waits in queue 3 (WAIT=400 since it was preempted), P2 and P3 share the CPU in SJF.",
          "**t=+1603**: P1 has waited 800 ticks since being preempted and is promoted.",
          "**Results table**: in SJF, P2 (smallest burst) gets ~61%, P1 ~32%, P3 ~7%: the smaller the burst, the more CPU, "
          "with shares matching the probability model. None reaches queue 1: each job is picked often enough that its "
          "waiting time keeps resetting before 800."])
    b.code(R["mlfq1000"], "Real output: longer 1000-tick window, AGING=100 (test_logs/mlfq_a100_w1000.txt)")
    b.call("fact", "Statistical check: with n = 300 decisions, the standard deviation of a measured share is "
           "sqrt(p(1-p)/n), about 2.8% for p = 0.61. All differences are within one standard deviation; with n = 1000 the "
           "agreement is even closer (60.1 vs 61.0).")
    b.call("fact", "A real-world MLFQ effect seen in xv6's own test suite: usertests 'preempt' forks three processes that "
           "spin forever. Under MLFQ they sit in non-preemptive FCFS and occupy all 3 CPUs (convoy effect), so the test "
           "process (RUNNABLE in FCFS) cannot run until aging promotes it after 800 ticks (~80 s). Then it preempts a spinner "
           "and kills them all; the test prints OK. Starvation, then rescue by aging, in a real workload.")
    b.h2("Step 4-1 of the assignment: observing the RR quantum")
    b.p("The assignment suggests temporarily printing the running PID on each clock interrupt with CPUS=1. This is "
        "built in as an option: `make qemu SCHEDULER=RR SCHED_DEBUG=1 CPUS=1`. Two CPU-bound children alternate every 5 ticks:")
    b.code(R["rrdebug"], "Real output excerpt (test_logs/rr_debug.txt)")


def ch_part3(b, R):
    b.h1("Part 3 (bonus) - the Completely Fair Scheduler")
    b.h2("The idea")
    b.p("Imagine an ideal processor that runs all n ready processes *simultaneously*, each at 1/n of full speed. "
        "Nobody ever waits; everybody progresses equally. A real CPU runs one process at a time, so CFS approximates "
        "the ideal: it records for each process how much CPU it has received, the **virtual runtime (vruntime)**, and "
        "always runs the process that is **furthest behind** (smallest vruntime).")
    b.p("Weights make the sharing *proportional* instead of equal: a process with twice the weight should get twice "
        "the CPU. CFS achieves this by letting vruntime grow more slowly for heavier processes, so they must run longer "
        "before they stop being 'the furthest behind'.")
    b.call("analogy", "A teacher giving turns to students to speak. Each student has a counter of 'speaking time'; "
           "the teacher always calls the student with the smallest counter. For a student who deserves more time (higher "
           "weight), each real minute adds only half a minute to the counter, so that student is called on twice as often.")
    b.h2("nice and weights")
    b.p("Each process has a **nice** value from -20 (most important, 'not nice' to others) to 19 (least important). "
        "nice is mapped to a **weight** with the Linux table; nice 0 = 1024, and each step multiplies the weight by about "
        "1.25 (~20-25% CPU difference between neighbouring nice values).")
    b.code(src("kernel/sched.c", "static const int nice_to_weight[40] = {", "};"), "kernel/sched.c")
    b.table([["nice", "-20", "-5", "0", "5", "10", "19"],
             ["weight", "88761", "3121", "1024", "335", "110", "15"]], [20, 25, 25, 25, 25, 25, 25])
    b.h2("Formulas")
    b.bl(["After running Δt ticks: **vruntime += Δt x 1024 / w**. A nice-0 process advances 1 per tick; nice 5 advances "
          "1024/335 = 3.06 per tick; nice -5 advances 0.33 per tick.",
          "**Time slice** when dispatched: slice_i = max(min_gran, L x w_i / Σ w_j), with L = 12 ticks (the period), "
          "min_gran = 2 ticks, and the sum over all RUNNABLE and RUNNING processes. Example from the assignment: weights 1024, "
          "1024, 335: sum 2383; slices 12 x 1024/2383 = 5.16 -> 5, 5, and 12 x 335/2383 = 1.69 -> raised to 2.",
          "**Choice**: smallest vruntime among RUNNABLE; equal values -> smaller PID (deterministic)."])
    b.fig(D.vruntime_chart(), "Figure 7.1 - With 'run the smallest vruntime', vruntimes stay together while real CPU "
          "time is split 1024:335 (a simulation of the rule).")
    b.h2("Implementation")
    b.h3("Fixed-point arithmetic")
    b.p("The xv6 kernel has no floating point. 1024/335 in integer arithmetic is 3, losing 2% per tick and much more for "
        "large weights (1024/88761 = 0!). So vruntime is stored multiplied by `VRT_SCALE = 1000`: each tick adds "
        "`1024 * 1000 / w` (1000 for nice 0, 3056 for nice 5, 11 for nice -20). Multiply **before** dividing.")
    b.code(src("kernel/sched.c", "static struct proc *\ncfs_pick(void)", "  return best;\n}"), "kernel/sched.c - picking and the slice")
    b.h3("min_vruntime: new and waking processes")
    b.p("A process that slept for a long time has a very small vruntime. Without a correction it would monopolise the CPU "
        "after waking until it 'caught up'. A brand-new process with vruntime 0 would do the same. Rule: on creation and "
        "on wake-up, vruntime = max(own vruntime, min_vruntime).")
    b.code(src("kernel/sched.c", "void\nsched_wakeup(struct proc *p)", "  p->wait = 0; // waiting time counts only while RUNNABLE\n}"), "kernel/sched.c")
    b.call("assume", "**How min_vruntime is maintained.** Computing the true minimum inside `wakeup()` would mean locking "
           "other processes while holding the waking process's lock (two process locks: deadlock risk). Instead, like "
           "Linux, a global **monotonic** `cfs_min_vruntime` is kept: whenever `cfs_pick()` dispatches a process (which has "
           "the smallest vruntime among RUNNABLE ones), the global value is raised to that vruntime, never lowered. It is "
           "protected by a leaf lock `cfs_lock`. It can lag slightly behind the exact minimum, which is harmless.")
    b.call("fact", "**A bug found in the final check, and its fix (START_DEBIT).** The first version placed a new process at "
           "exactly min_vruntime. xv6's own `usertests reparent` (fork a child, the child forks and exits, 200 times) then "
           "failed about 1 run in 5 on CFS with CPUS=1, while RR always passed. Why: vruntime only grows when a clock tick "
           "lands on a running process, and these processes live less than one tick, so they are never charged. A newcomer was "
           "always sitting exactly at min_vruntime, so min_vruntime never advanced. init had been charged a little earlier, "
           "so it was just above the minimum and never got the CPU. The zombies it should reap filled the 64-slot proc[] "
           "table and fork() failed. Fix, as in Linux: a new process starts at min_vruntime + CFS_START_DEBIT (one "
           "min_gran slice of a nice-0 process, 2 x 1000). Every newcomer is now slightly behind, min_vruntime keeps "
           "advancing, and init gets its turn. After the fix reparent passed 10/10 runs and usertests passed fully. "
           "Woken processes still use the rule from the assignment (max(own, min_vruntime)).")
    b.h3("Accounting and preemption")
    b.p("In `sched_tick()` the running process gets `vruntime += 1024*1000/weight`; `sched_should_yield()` returns true "
        "when `qticks >= slice`. A linear scan of 64 slots replaces Linux's red-black tree (O(n) vs O(log n)), which the "
        "assignment explicitly allows.")
    b.h3("setnice")
    b.code(src("kernel/proc.c", "int\nksetnice(int pid, int nice)", "  return -1;\n}"), "kernel/proc.c")
    b.p("Registered exactly like getprocs (number 25). Returns 0 on success, -1 for an unknown PID or a nice outside "
        "-20..19. `procdump` (Ctrl+P) shows nice and vruntime (divided by the scale) in the CFS build.")
    b.call("assume", "A forked child starts with nice 0 (the assignment: 'default nice is 0'), not the parent's nice as in "
           "Linux. In cfstest each child sets its own nice with `setnice(getpid(), n)`.")
    b.h2("Results")
    b.code(R["cfs"], "Real output: SCHEDULER=CFS CPUS=1, $ cfstest  (test_logs/cfs_test.txt)")
    b.code(R["cfsrr"], "Real output: the same program on SCHEDULER=RR CPUS=1 (test_logs/cfs_on_rr.txt)")
    b.call("warn", "Run these tests with more busy children than CPUs. With CPUS=3 and 3 children each child has its "
           "own CPU, nothing is shared, and every child shows about 33% on any scheduler. That is correct, not a bug. "
           "Measured on CFS with CPUS=3 and `cfstest 0 0 0 5 5 5`: nice-0 children 25.11% each (expected 25.11%), "
           "nice-5 children 8.22% each (expected 8.21%), ratio 2.94-3.19 (expected 3.05). The same applies to mlfqtest: run it with CPUS=1.")
    b.fig(grouped_bars("cfstest, nice 0 / 0 / 5, 300 ticks", ["child 0 (nice 0)", "child 1 (nice 0)", "child 2 (nice 5)"],
                       [43.3, 42.7, 14.0], [33.3, 33.3, 33.3], "CFS kernel", "RR kernel", ymax=50),
          "Figure 7.2 - CPU share per child: CFS follows the weights (expected 43.0 / 43.0 / 14.1), RR splits equally.")
    b.code(R["cfs2"], "Real output: four nice values and a Ctrl+P snapshot during the run (test_logs/cfs_test2.txt)")
    b.bl(["**CFS**: the nice-0 child did 3.04x the work of the nice-5 child (theory 1024/335 = 3.06); the two nice-0 "
          "children got equal shares.",
          "**RR**: 33.3% each, because Round Robin ignores nice entirely.",
          "**Ctrl+P**: vruntimes of the competing children are close (10, 12, 12, 18) although their real run times "
          "differ a lot (32, 12, 4, 2 ticks): this is the defining property of CFS.",
          "Small shares (2.4%) are less precise in short runs: 4 ticks of a 150-tick run; tick granularity and the minimum "
          "slice of 2 ticks dominate. Longer runs reduce this error."])
