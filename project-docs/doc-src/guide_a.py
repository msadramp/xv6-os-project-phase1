# guide_a.py -- front matter, summary, foundations, tools, architecture
from engine import *
import diagrams as D
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.units import mm


def title_page(b):
    st = ParagraphStyle("t", fontName="Sans-B", fontSize=26, leading=32, textColor=ACCENT)
    st2 = ParagraphStyle("t2", fontName="Sans", fontSize=13, leading=18, textColor=INK)
    b.raw(Spacer(1, 40 * mm))
    b.raw(Paragraph("Operating Systems Project, Phase 1", st2))
    b.raw(Spacer(1, 4))
    b.raw(Paragraph("Complete Study Guide", st))
    b.raw(Paragraph("xv6-RISC-V: getprocs system call &amp; ps, MLFQ scheduler, CFS scheduler (bonus)", st2))
    b.raw(Spacer(1, 14 * mm))
    b.raw(Table([[""]], colWidths=[170 * mm], rowHeights=[2],
                style=[("BACKGROUND", (0, 0), (-1, -1), ACCENT)]))
    b.raw(Spacer(1, 8 * mm))
    b.p("**What this document is.** A self-contained guide that takes you from zero knowledge to being able to "
        "explain, demonstrate and defend this project in front of an examiner. It documents the analysis of the "
        "assignment, every design decision, every modification to xv6 (and why), the test results, and then gives you "
        "exam questions with answers, a slide-by-slide presentation with speaking notes, and a one-page summary.",
        "**Course context (from the assignment PDF).** Amirkabir University of Technology, Faculty of Computer "
        "Engineering, Operating Systems, Dr. Taheri Javan, first semester 1405-1406. Groups of at most 2; an in-person "
        "or online defence where every member must be able to explain the code; Part 3 (CFS) is a bonus.",
        "**Team:** Mohammad Sadra Mohammad Pour (40331425) and Sana Abdali Hassanvand (40431502).",
        "**Companion files** (folder `deliverables/`): `Proj_40331425.zip` (submission: only changed/added xv6 files), "
        "`Project_Report.pdf` (the written report the assignment asks for), `Presentation.pptx` (slides with "
        "speaker notes), `test_logs/` (raw output of every test run), `src/` (scripts that generate these documents). "
        "The modified xv6 source tree with full git history is in `xv6-riscv/` (branch `main`), published at github.com/msadramp/xv6-os-project-phase1.")
    b.raw(Spacer(1, 8 * mm))
    b.call("rec", "The submission zip is `Proj_40331425.zip` (one upload per team). If your TA wants both IDs in the name, "
           "rename it to `Proj_40331425_40431502.zip`. Both names are on the report and the title slide.")


def how_to_use(b):
    b.f.append(PageBreak())
    b.numbered = False
    p = Paragraph("How to use this guide", S["h1"]); b.raw(p)
    b.p("The guide is ordered like a course. If you are a complete beginner, read it in order; every chapter only uses "
        "ideas already explained in earlier chapters. Recommended plan:")
    b.table([["Day", "Read", "Goal"],
             ["1", "Ch. 1-3 (summary, foundations, tools)", "Understand OS basics, processes, system calls, interrupts, locks, scheduling theory"],
             ["2", "Ch. 4-5 (architecture, Part 1)", "Explain the system call path and getprocs line by line"],
             ["3", "Ch. 6 (MLFQ)", "Explain the three levels, aging, the SJF lottery and the LCG"],
             ["4", "Ch. 7-9 (CFS, tests, change log)", "Explain vruntime, weights, slices; quote the results"],
             ["5", "Ch. 10-11 (analysis, exam questions)", "Answer questions out loud; learn the limitations"],
             ["6", "Ch. 12-14 (presentation, demo, summary)", "Rehearse the talk with the script and do a live demo"]],
            [14, 62, 94])
    b.p("Throughout the guide, coloured boxes mark the kind of statement, because the assignment asked to distinguish "
        "facts, assumptions and recommendations:")
    b.call("fact", "Something that was actually done and checked in this project (for example: a test that was run, "
           "with its real output).")
    b.call("assume", "An interpretation of an unclear point in the assignment, or an assumption about your environment. "
           "Know these well: an examiner may ask why you chose this interpretation.")
    b.call("rec", "Advice: something you should do, or a possible improvement.")
    b.call("tip", "How a topic is likely to be asked in an exam or defence, and what a strong answer contains.")
    b.call("analogy", "An everyday picture that makes an abstract idea easier to remember.")
    b.call("warn", "A frequent misunderstanding that costs points.")
    b.raw(PageBreak())
    b.raw(Paragraph("Contents", S["h1"]))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    b.raw(toc)
    b.numbered = True


def ch_summary(b, R):
    b.h1("Executive summary")
    b.h2("The assignment in one paragraph")
    b.p("Take the xv6 teaching operating system (RISC-V version), and (1) add a system call `getprocs` that copies "
        "information about all processes from the kernel to a user program, plus a `ps` program that prints it; "
        "(2) replace the default Round Robin scheduler with a three-level Multi-Level Feedback Queue (Round Robin, an "
        "approximate Shortest-Job-First with a confidence value, and First-Come-First-Served) with aging against "
        "starvation; (3, bonus) implement a simplified Linux Completely Fair Scheduler with a `setnice` system call. "
        "The scheduler is chosen at compile time with `make qemu SCHEDULER=RR|MLFQ|CFS`, must work with one or many "
        "CPUs, and each part needs a user-level test program.")
    b.h2("What was delivered")
    b.table([["Requirement (from the PDF)", "Status", "Where"],
             ["getprocs(struct pinfo*, int) system call, -1 on bad args", "Done, tested", "kernel/proc.c kgetprocs, sysproc.c"],
             ["struct pinfo shared by kernel and user", "Done", "kernel/pinfo.h, included in user/user.h"],
             ["ps program, state as text", "Done, matches Ctrl+P", "user/ps.c (+ user/pslib.c)"],
             ["Test: children with fork/sleep, PID/PPID, max smaller/larger", "Done: 14 checks pass", "user/pstest.c"],
             ["RR quantum of several ticks (RR_QUANTUM = 5), clock unchanged", "Done", "kernel/sched.h, sched.c"],
             ["MLFQ: 3 queues RR > SJF > FCFS; new processes in queue 3; init & shell in queue 1", "Done", "sched.c, proc.c"],
             ["Approximate SJF with burst + confidence, LCG random generator", "Done, shares match theory", "sched.c mlfq_pick, krand"],
             ["FCFS by last time entering the queue", "Done", "p->qentry"],
             ["Aging: 800 ticks waiting -> up one queue", "Done, verified at t=+800", "sched.c mlfq_age"],
             ["New fields shown in pinfo and ps", "Done", "pinfo.h, pslib.c"],
             ["SCHEDULER variable in Makefile (default RR) -> macro", "Done (+ auto rebuild)", "Makefile"],
             ["Works with CPUS=1 and CPUS>=2; uses p->lock", "Done: usertests pass on 3 CPUs", "all"],
             ["Test mlfqtest", "Done", "user/mlfqtest.c"],
             ["Bonus CFS: nice/weight/vruntime, slices, min_vruntime, setnice, procdump", "Done, ratio 3.04 vs 3.06", "sched.c cfs_pick, proc.c"],
             ["Test cfstest, compared with RR", "Done", "user/cfstest.c"]],
            [78, 40, 52])
    b.h2("Headline results")
    b.call("fact", ["`pstest`: **14/14** checks pass (RR, MLFQ, CFS; 1 and 3 CPUs).",
                    "xv6 official `usertests -q` (69 tests): **ALL TESTS PASSED** on RR, MLFQ and CFS, each with 3 CPUs.",
                    "MLFQ, 1 CPU, aging 800: P2/P3 promoted at **t=+800/+809**, P1 at **t=+1603** (exactly as predicted).",
                    "SJF level CPU shares, measured vs expected: P2 **60.6% vs 61.0%**, P1 **32.3% vs 31.5%**, P3 **7.0% vs 7.4%** "
                    "(1000-tick window: 60.1 / 31.6 / 8.3).",
                    "CFS, nice 0/0/5: shares **43.3 / 42.7 / 14.0%** (expected 43.0 / 43.0 / 14.1); work ratio nice0:nice5 = "
                    "**3.04** (expected 3.06). Same test on RR: **33.3%** each.",
                    "The submission zip, unpacked over a fresh clone of xv6, builds for all three schedulers and boots."])
    b.h2("Important things missing from the materials")
    b.call("assume", ["The assignment format is `Proj_StuId.zip` but does not say whose ID a team uses: the zip is named "
                      "`Proj_40331425.zip`; ask the TA if both IDs are wanted.",
                      "The assignment says 'explain in the report' in several places but gives **no report template**. "
                      "`Project_Report.pdf` is written in English in a standard academic structure; translate or adapt it if your "
                      "course expects Persian.",
                      "The assignment targets 'xv6-riscv' without a version. The code was developed on the current MIT "
                      "version (commit `fa2ddcb`). In this version some names differ from older tutorials: the user-level "
                      "`sleep()` is now called `pause()`, kernel functions are `kfork/kexit/kwait`, kernel printing is `printk`, "
                      "and sleeping is split into `sleep_prepare()` + `sleep()`. If your course repository is older, a few names "
                      "must be adapted (see Chapter 10).",
                      "The deadline printed in the PDF is 3 Azar; check with your instructor whether late submission is accepted."])


def ch_foundations(b):
    b.h1("Foundations from zero")
    b.p("This chapter explains every idea the project relies on. Nothing here is specific to our code yet; it is the "
        "vocabulary you need to understand the code and to answer theory questions.")

    b.h2("What an operating system is")
    b.call("define", "An **operating system (OS)** is the software layer that manages the hardware (CPU, memory, disks, "
           "devices) and offers programs a simpler, safer interface to it. Its core, which runs with full hardware "
           "privileges, is called the **kernel**.")
    b.p("Three jobs of an OS matter for this project:")
    b.bl(["**Virtualising the CPU**: many programs seem to run at the same time although a CPU core executes one "
          "instruction stream at a time. The OS switches between them quickly. Deciding *who runs next* is **scheduling**.",
          "**Protection**: one program must not be able to read or destroy another program's memory or the kernel. "
          "This is why a user program cannot simply read the kernel's process table; it must ask through a system call.",
          "**Concurrency control**: on a machine with several CPU cores, kernel code runs truly in parallel, so shared "
          "data must be protected with **locks**."])
    b.call("analogy", "The OS is like a restaurant manager. Customers (programs) never walk into the kitchen (hardware) "
           "themselves: they place orders through a waiter (system calls). The manager decides which order the cooks "
           "(CPU cores) work on next (scheduling), and makes sure two cooks do not grab the same pan at once (locks).")

    b.h2("User mode, kernel mode and privilege")
    b.p("The CPU itself enforces protection with **privilege modes**. RISC-V has three: **M-mode** (machine, used only "
        "at boot and for the timer in older xv6 versions), **S-mode** (supervisor: the xv6 kernel) and **U-mode** (user "
        "programs). In U-mode, privileged instructions and kernel memory are forbidden; attempting them causes a "
        "**trap** (an exception) into the kernel.")
    b.p("Each process has its own **address space**: its own view of memory, defined by a **page table**. Address "
        "0x1000 in process A and 0x1000 in process B are different physical bytes. The kernel can reach any memory, "
        "but a *user address* only means something when translated through *that process's* page table. This is the "
        "reason for `copyout()` in Part 1.")

    b.h2("Processes and the process table")
    b.call("define", "A **process** is a program in execution: its code, its memory (address space), its registers "
           "(including the program counter), its open files, and bookkeeping data. The kernel's record of a process is "
           "the **Process Control Block (PCB)**; in xv6 it is `struct proc` (kernel/proc.h).")
    b.p("xv6 keeps all PCBs in a fixed-size array `struct proc proc[NPROC]` with `NPROC = 64`. A slot that is not in "
        "use has state `UNUSED`. Important fields of `struct proc` (original xv6):")
    b.table([["Field", "Meaning"],
             ["`lock`", "spinlock protecting most fields of this process"],
             ["`state`", "UNUSED, USED, SLEEPING, RUNNABLE, RUNNING or ZOMBIE"],
             ["`pid`", "process ID, a unique number"],
             ["`parent`", "pointer to the parent process (protected by the global `wait_lock`)"],
             ["`sz`", "size of the process's user memory in bytes (shown by ps as SIZE)"],
             ["`pagetable`, `kstack`, `trapframe`, `context`", "memory map, kernel stack, saved user registers, saved kernel registers"],
             ["`chan`, `killed`, `xstate`", "what it sleeps on; whether it was killed; exit status"],
             ["`name[16]`", "program name (for debugging and ps)"]], [55, 115])
    b.h3("Process states")
    b.fig(D.states(), "Figure 2.1 - Life cycle of an xv6 process (state names are the values of enum procstate).")
    b.bl(["**UNUSED**: free slot. **USED**: being created by `allocproc()`.",
          "**RUNNABLE**: ready to run, waiting for a CPU. Only these can be chosen by the scheduler.",
          "**RUNNING**: currently executing on some CPU.",
          "**SLEEPING**: waiting for an event (disk I/O, a child to exit, a timer via `pause`, keyboard input).",
          "**ZOMBIE**: has exited; keeps its slot until the parent calls `wait()` and collects the exit status."])
    b.h3("fork, exec, wait, exit")
    b.p("`fork()` creates a child that is an almost exact copy of the parent (it returns 0 in the child and the "
        "child's PID in the parent). `exec()` replaces the current program with a new one. `exit()` ends a process; "
        "`wait()` lets the parent wait for a child to end. The shell runs a command by `fork()` + `exec()` in the child "
        "and `wait()` in the parent. **Example:** typing `ps` in the shell: the shell (pid 2) forks a child (pid 3), the "
        "child execs `ps`, ps prints and exits, the shell's `wait()` returns. That is why ps shows `PPID 2`.")
    b.call("tip", "The first process, **init** (pid 1), is created by the kernel itself (`userinit`), has no parent (so "
           "its PPID is reported as 0), starts the shell, and adopts orphans: when a process exits, its children are "
           "re-parented to init (`reparent()`).")

    b.h2("System calls")
    b.call("define", "A **system call** is the controlled entry point through which a user program asks the kernel to "
           "do something privileged (create a process, read a file, get process information).")
    b.p("How it works on RISC-V xv6, step by step:")
    b.nl(["The user calls an ordinary C function, e.g. `getprocs(buf, 64)`. Its body is a tiny assembly **stub** generated "
          "by `user/usys.pl`: it loads the system-call number `SYS_getprocs` into register `a7` and executes `ecall`. "
          "Arguments are already in registers `a0`, `a1`, ... by the C calling convention.",
          "`ecall` makes the CPU switch to S-mode and jump to the trap handler `uservec` (in `trampoline.S`), which saves "
          "all user registers into the process's **trapframe**.",
          "`usertrap()` (trap.c) sees `scause == 8` (\"environment call from U-mode\") and calls `syscall()`.",
          "`syscall()` (syscall.c) reads the number from the saved `a7` and calls the function at that index of the table "
          "`syscalls[]`, e.g. `sys_getprocs()`.",
          "`sys_getprocs()` fetches its arguments from the trapframe with `argaddr()` / `argint()` and does the work.",
          "The return value is stored in the saved `a0`; the kernel returns to user mode (`userret`, `sret`), and the C "
          "function returns that value."])
    b.fig(D.syscall_path(), "Figure 2.2 - The path of getprocs() from the ps program into the kernel and back.")
    b.call("warn", "A system call is **not** a normal function call: the kernel runs on a different stack, in a different "
           "privilege mode, and must treat every argument as untrusted. A user pointer could point anywhere, including "
           "into the kernel. Never dereference it directly; use `copyin`/`copyout`.")

    b.h2("Interrupts, the timer and ticks")
    b.p("An **interrupt** is a hardware signal that makes the CPU stop what it is doing and jump into the kernel. The "
        "**timer interrupt** is what makes preemptive scheduling possible: even if a program loops forever, the timer "
        "fires and the kernel regains control.")
    b.p("In xv6, each CPU programs its own timer (`stimecmp`) to fire 1,000,000 cycles later, which is about 0.1 "
        "second on QEMU. Each timer interrupt is one **tick**. CPU 0 also increments the global counter `ticks` "
        "(trap.c `clockintr`), which user programs read with the `uptime()` system call. Originally xv6 called "
        "`yield()` on **every** tick, i.e. Round Robin with a one-tick quantum.")
    b.call("fact", "The assignment forbids changing the clock interrupt interval; this project only changes *what "
           "happens* on each tick (accounting and the decision to yield), never the interval.")

    b.h2("Context switching")
    b.p("Switching the CPU from process A to process B means saving A's registers and loading B's. In xv6 this happens "
        "in two hops through a per-CPU **scheduler thread**:")
    b.bl(["A calls `yield()` (or `sleep()`/`exit()`), sets its state, then `sched()` calls `swtch(&p->context, "
          "&cpu->context)`: A's callee-saved registers are stored, the scheduler's are loaded.",
          "The scheduler loop in `scheduler()` picks B and calls `swtch(&cpu->context, &B->context)`.",
          "B continues exactly where it stopped (usually inside its own `sched()` call)."])
    b.p("A subtle but important rule: the scheduler holds `p->lock` when it switches to p, and p releases it; when p "
        "switches back, it holds its lock again and the scheduler releases it. The lock protects the process while it "
        "is half-way between running and not running.")

    b.h2("Concurrency, spinlocks and deadlock")
    b.call("define", "A **race condition** happens when the result depends on the timing of concurrent operations on "
           "shared data. A **lock** (mutual exclusion) lets only one CPU at a time execute a **critical section**.")
    b.p("xv6 uses **spinlocks**: `acquire()` loops until the lock is free (it 'spins'), then takes it with an atomic "
        "instruction. While a CPU holds a spinlock, `acquire()` also **disables interrupts on that CPU** (`push_off`). "
        "Why? If an interrupt handler on the same CPU tried to take the same lock, it would spin forever, because the "
        "code holding the lock cannot continue until the handler returns.")
    b.p("**Deadlock**: CPU 1 holds lock X and waits for Y while CPU 2 holds Y and waits for X; both wait forever. The "
        "standard prevention is a **global lock order**: everyone acquires locks in the same order. xv6 documents: "
        "`wait_lock` must be acquired **before** any `p->lock`. Rules used by this project:")
    b.bl(["Never hold two `p->lock`s at the same time (there is no defined order between processes).",
          "Take `wait_lock` before `p->lock` (as `kwait()` does) when reading `p->parent`.",
          "Never call `copyout()` (which may fault in pages) while holding a spinlock.",
          "Never take `tickslock` while holding a `p->lock` (sys_pause takes `tickslock` then `p->lock`; the opposite "
          "order could deadlock).",
          "Small 'leaf' locks (`rand_lock`, `cfs_lock`) are allowed under `p->lock` because nothing is ever acquired "
          "while holding them."])
    b.call("analogy", "Two people need both the salt and the pepper. If one always grabs the salt first and the other "
           "the pepper first, they can block each other forever. If the house rule is 'salt before pepper', it can never "
           "happen. Lock ordering is that house rule.")

    b.h2("CPU scheduling theory")
    b.p("A **CPU burst** is the time a process computes before it blocks (for I/O) or finishes. **I/O-bound** processes "
        "have short bursts (an editor waiting for keys); **CPU-bound** processes have long bursts (a compiler, our test "
        "loops). Scheduling metrics:")
    b.table([["Metric", "Definition", "Who cares"],
             ["Turnaround time", "completion time - arrival time", "batch jobs"],
             ["Waiting time", "total time spent RUNNABLE (ready but not running)", "everyone; SJF minimises the average"],
             ["Response time", "time from arrival to first run", "interactive users"],
             ["Throughput", "jobs completed per unit of time", "servers"],
             ["Fairness", "each process gets its (weighted) share", "multi-user systems, CFS"],
             ["Overhead", "time spent switching instead of working", "short quanta increase it"]], [32, 78, 60])
    b.p("**Preemptive** schedulers can take the CPU away from a running process (using the timer); **non-preemptive** "
        "ones wait until the process blocks or exits.")
    b.h3("FCFS - First Come, First Served")
    b.p("Run processes in arrival order, without preemption. Simple and fair in a queue sense, but suffers from the "
        "**convoy effect**: one long job makes all the short ones behind it wait. Example: jobs of 24, 3, 3 ticks "
        "arriving in that order have waiting times 0, 24, 27 (average 17); in the order 3, 3, 24 it would be 0, 3, 6 "
        "(average 3).")
    b.h3("SJF - Shortest Job First")
    b.p("Run the job with the shortest next CPU burst. It is **provably optimal for average waiting time** (exchange "
        "argument: swapping a long job ahead of a short one always increases the total wait). Problem: the next burst "
        "length is unknown. Real systems *estimate* it, classically with **exponential averaging**: "
        "τ(n+1) = α·t(n) + (1-α)·τ(n). The assignment instead gives each process a fixed estimate (`burst`) and a "
        "`confidence` from 0 to 100 and makes the choice probabilistic (Chapter 6). Pure SJF can starve long jobs.")
    b.h3("RR - Round Robin")
    b.p("Each process runs for at most a **quantum** (time slice), then goes to the back of the line. Good response "
        "time and fairness. If the quantum is too small, overhead from switching dominates; if too large, RR becomes "
        "FCFS. xv6 originally used a 1-tick quantum; this project uses `RR_QUANTUM = 5` ticks.")
    b.h3("MLFQ - Multi-Level Feedback Queue")
    b.p("Several queues with different priorities and possibly different algorithms. The scheduler always serves the "
        "highest non-empty queue. 'Feedback' means processes move between queues based on their behaviour. Classic MLFQ "
        "(Corbató, 1962; used by many Unix systems) demotes CPU-heavy processes and keeps interactive ones on top; it also "
        "uses **aging** (or a periodic 'priority boost') so that low-priority processes eventually run.")
    b.call("define", "**Starvation**: a RUNNABLE process waits indefinitely because others always have priority. "
           "**Aging**: gradually increasing the priority of a process the longer it waits, which guarantees it runs eventually.")
    b.h3("CFS - Completely Fair Scheduler")
    b.p("Linux's default scheduler from 2007 (kernel 2.6.23) until it was replaced by EEVDF in 2023 (6.6). Instead of "
        "priority queues it aims at **proportional sharing**: with weights w1..wn, process i should receive "
        "wi / Σw of the CPU. It tracks a **virtual runtime** per process that advances more slowly for heavier "
        "processes, and always runs the process with the smallest vruntime. Details in Chapter 7.")

    b.h2("Pseudo-random numbers and the LCG")
    b.p("Computers are deterministic, so 'random' numbers in a kernel are **pseudo-random**: a formula produces a "
        "sequence that looks random. The **Linear Congruential Generator** is the classic one: "
        "x(n+1) = (a·x(n) + c) mod m. The starting value x(0) is the **seed**. Its quality depends entirely on a, c, m; "
        "Chapter 6 shows how the constants were chosen and justified (Hull-Dobell theorem).")


def ch_tools(b):
    b.h1("Tools, environment and how to run the project")
    b.h2("The tool chain")
    b.table([["Tool", "What it is", "Role in the project"],
             ["**C**", "systems programming language", "almost all of xv6 and all our code"],
             ["**RISC-V assembly**", "low-level instructions", "trap entry/exit, context switch, syscall stubs"],
             ["**RISC-V GNU toolchain** (`riscv64-linux-gnu-gcc`, `ld`, `objdump`)", "cross-compiler: runs on x86/ARM, produces RISC-V code", "compiles the kernel and user programs"],
             ["**QEMU** (`qemu-system-riscv64`, >= 7.2)", "machine emulator", "runs xv6 on a virtual RISC-V computer with N CPUs"],
             ["**make** + `Makefile`", "build automation", "compiles only what changed; our SCHEDULER option lives here"],
             ["**Perl**", "scripting language", "`usys.pl` generates the system-call stubs"],
             ["**git** / GitHub", "version control", "the assignment requires keeping commit history"],
             ["**gdb** (optional)", "debugger", "`make qemu-gdb` lets you step through the kernel"]], [52, 50, 68])
    b.h2("Building and running")
    b.code("""# once: get the code (or your fork) and install tools (Ubuntu/Debian)
git clone https://github.com/mit-pdos/xv6-riscv.git
sudo apt install git build-essential gdb-multiarch qemu-system-misc \\
     gcc-riscv64-linux-gnu binutils-riscv64-linux-gnu

# build + boot with a chosen scheduler (default RR, 3 CPUs)
make qemu                              # Round Robin
make qemu SCHEDULER=MLFQ CPUS=1        # MLFQ on one CPU
make qemu SCHEDULER=CFS  CPUS=1        # CFS on one CPU
make qemu SCHEDULER=MLFQ CPUS=1 AGING=100   # faster demo (aging after 100 ticks)
make qemu SCHEDULER=RR SCHED_DEBUG=1 CPUS=1 # print every tick (step 4-1)

# inside xv6
$ ps          $ pstest      $ mlfqtest      $ cfstest      $ usertests -q
Ctrl+P  -> kernel process dump (procdump)        Ctrl+A then X -> quit QEMU""", "Commands")
    b.call("fact", "Development and testing for this guide used Ubuntu 24.04, `riscv64-linux-gnu-gcc` 13 and QEMU 8.2.2.")
    b.h2("Why 'make clean' is no longer strictly needed")
    b.p("`make` decides what to rebuild by comparing file timestamps. Changing only a command-line variable such as "
        "`SCHEDULER=MLFQ` changes no file, so `make` would happily keep object files compiled for RR and link them with "
        "new ones: a kernel with mixed schedulers. The assignment therefore says to run `make clean` first. This project "
        "adds a safety net: the Makefile writes the current configuration into a file `.schedconfig` (only when it "
        "changed) and makes every object file depend on it, so a configuration change automatically triggers a full "
        "rebuild. Running `make clean` as the assignment says is still fine.")
    b.h2("Submission rules from the assignment")
    b.bl(["Fork or clone xv6-riscv and keep your git commit history.",
          "Upload `Proj_StuId.zip` (here `Proj_40331425.zip`) containing **only** the xv6 files you changed or added (provided: 19 files).",
          "Individual or groups of at most 2; every member must be able to explain all code in the defence.",
          "One user-level test program per part, added to `UPROGS` in the Makefile (pstest, mlfqtest, cfstest; plus ps)."])


def ch_architecture(b):
    b.h1("Project structure and architecture")
    b.h2("The xv6 source tree (files relevant to this project)")
    b.table([["File", "Role in xv6", "Changed?"],
             ["`kernel/proc.h`", "struct proc, struct cpu, enum procstate", "yes: new fields; enum moved to pinfo.h"],
             ["`kernel/proc.c`", "process table, allocproc, fork, exit, wait, scheduler, sleep/wakeup, procdump", "yes: hooks, init/sh queue, getprocs, setnice, setsjf"],
             ["`kernel/trap.c`", "usertrap, kerneltrap, clockintr (timer)", "yes: sched_tick, yield only if policy says so"],
             ["`kernel/syscall.h/.c`", "system-call numbers and dispatch table", "yes: 3 new calls"],
             ["`kernel/sysproc.c`", "process-related system-call handlers", "yes: sys_getprocs, sys_setsjf, sys_setnice"],
             ["`kernel/defs.h`", "prototypes of kernel functions", "yes"],
             ["`kernel/param.h`", "NPROC=64, NCPU=8, ...", "no"],
             ["`kernel/vm.c`", "page tables, copyin/copyout", "no (used)"],
             ["`kernel/pinfo.h`", "-", "**new**: struct pinfo + enum procstate, shared with user space"],
             ["`kernel/sched.h`", "-", "**new**: all scheduler constants (#define)"],
             ["`kernel/sched.c`", "-", "**new**: scheduling policy (MLFQ, CFS, LCG, aging)"],
             ["`user/usys.pl`, `user/user.h`", "syscall stubs generator, user prototypes", "yes"],
             ["`user/ps.c`, `user/pslib.c/.h`", "-", "**new**: ps and table-printing helpers"],
             ["`user/pstest.c`, `mlfqtest.c`, `cfstest.c`", "-", "**new**: test programs for parts 1, 2, 3"],
             ["`Makefile`", "build rules", "yes: SCHEDULER, AGING, SCHED_DEBUG, new files"]], [45, 70, 55])
    b.h2("Architecture: mechanism versus policy")
    b.p("A classic OS design principle is to **separate mechanism from policy**. The *mechanism* is how a context switch "
        "happens (locks, `swtch`, the scheduler loop, sleep/wakeup). The *policy* is the decision: which process runs "
        "next and for how long. The original xv6 mixes both in `scheduler()`. This project keeps xv6's mechanism almost "
        "untouched and moves all policy into a new file, `kernel/sched.c`, which `proc.c` and `trap.c` call through six "
        "small **hook functions** at precise moments:")
    b.table([["Hook (sched.c)", "Called from", "When", "What it does"],
             ["`sched_proc_init(p)`", "`allocproc()`", "a slot becomes a new process", "queue = FCFS, burst 2, conf 50, nice 0, vruntime = min_vruntime"],
             ["`sched_wakeup(p)`", "`wakeup()`, `kkill()`", "SLEEPING -> RUNNABLE", "CFS: lift vruntime to min_vruntime; wait = 0"],
             ["`sched_pick()`", "`scheduler()`", "CPU looks for work", "MLFQ or CFS choice; returns p with p->lock held"],
             ["`sched_dispatch(p)`", "`run()` in proc.c", "just before switching to p", "qticks = 0 (fresh quantum), wait = 0"],
             ["`sched_tick()`", "`clockintr()`", "every timer interrupt, every CPU", "rtime++, qticks++, vruntime; CPU 0: aging"],
             ["`sched_should_yield()`", "`usertrap()`, `kerneltrap()`", "after a timer interrupt", "true if quantum/slice used up, or higher MLFQ queue waiting"]],
            [33, 32, 40, 65])
    b.fig(D.architecture(), "Figure 4.1 - Mechanism (top, existing xv6 files) calls policy (bottom, new sched.c).")
    b.call("rec", "In the defence, say this sentence: *\"I kept xv6's switching mechanism and isolated the policy behind "
           "six hooks, so each scheduler is a few self-contained functions and RR keeps the original code path.\"* It "
           "shows design thinking, not just coding.")
    b.h2("Data flow per timer tick")
    b.fig(D.tick_flow(), "Figure 4.2 - What happens on every timer interrupt after the modifications.")
    b.h2("Compile-time selection")
    b.p("The Makefile turns `SCHEDULER=MLFQ` into the compiler flag `-DSCHED_MLFQ`. The C preprocessor then keeps or "
        "removes code with `#ifdef SCHED_MLFQ ... #endif` before compilation, so the final kernel contains exactly one "
        "policy. The same flag reaches user programs (they use the same CFLAGS), which lets `ps` show MLFQ columns "
        "or CFS columns automatically.")
    b.code("""SCHEDULER ?= RR                              # default
ifeq ($(filter $(SCHEDULER),RR MLFQ CFS),)   # reject typos
$(error SCHEDULER must be RR, MLFQ or CFS (got '$(SCHEDULER)'))
endif
CFLAGS += -DSCHED_$(SCHEDULER)
ifdef AGING
CFLAGS += -DAGING_THRESHOLD=$(AGING)         # optional, default 800 in sched.h
endif""", "Makefile (excerpt)")
