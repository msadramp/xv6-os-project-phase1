# diagrams.py -- figures for the study guide (pure reportlab vector graphics)
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Circle, PolyLine
from reportlab.lib import colors
from engine import box, arrow, text, BLUE, ORANGE

W = 480


def syscall_path():
    d = Drawing(W, 300)
    # zones
    d.add(Rect(0, 205, W, 95, fillColor=colors.HexColor("#f0f7ff"), strokeColor=None))
    d.add(Rect(0, 0, W, 200, fillColor=colors.HexColor("#fff7ed"), strokeColor=None))
    text(d, 6, 288, "USER SPACE (U-mode): ps program", 7.5, "#1757ac", bold=True)
    text(d, 6, 188, "KERNEL SPACE (S-mode): xv6 kernel", 7.5, "#a15c00", bold=True)
    d.add(Line(0, 202, W, 202, strokeColor=colors.HexColor("#9aa5b1"), strokeDashArray=[3, 2]))
    text(d, W - 6, 205, "privilege boundary", 6.5, "#52606d", "end")
    box(d, 20, 240, 120, 36, "ps.c / pslib.c\ngetprocs(table, 64)", "#dbeafe")
    box(d, 180, 240, 130, 36, "usys.S stub (from usys.pl)\nli a7, SYS_getprocs\necall", "#dbeafe")
    box(d, 350, 240, 115, 36, "table[] filled\nprint rows", "#dbeafe")
    arrow(d, 140, 258, 180, 258, "call")
    box(d, 180, 150, 130, 34, "trampoline.S: uservec\nsave registers in trapframe", "#ffedd5", "#a15c00")
    box(d, 180, 100, 130, 34, "trap.c: usertrap()\nscause == 8 -> syscall()", "#ffedd5", "#a15c00")
    box(d, 20, 100, 130, 34, "syscall.c: syscall()\nsyscalls[a7]()", "#ffedd5", "#a15c00")
    box(d, 20, 45, 130, 38, "sysproc.c: sys_getprocs()\nargaddr(0), argint(1)", "#ffedd5", "#a15c00")
    box(d, 180, 45, 130, 38, "proc.c: kgetprocs()\nlocks + copy each entry", "#ffedd5", "#a15c00")
    box(d, 350, 45, 115, 38, "vm.c: copyout()\nkernel -> user memory", "#ffedd5", "#a15c00")
    box(d, 350, 150, 115, 34, "return value in a0\nuserret / sret", "#ffedd5", "#a15c00")
    arrow(d, 245, 240, 245, 184, "ecall: trap", dx=24)
    arrow(d, 245, 150, 245, 134)
    arrow(d, 180, 117, 150, 117)
    arrow(d, 85, 100, 85, 83)
    arrow(d, 150, 64, 180, 64)
    arrow(d, 310, 64, 350, 64)
    arrow(d, 407, 83, 407, 150, "count", dx=16)
    arrow(d, 407, 184, 407, 240, "back to U-mode", dx=30)
    return d


def states():
    d = Drawing(W, 200)
    pos = {"UNUSED": (0, 150), "USED": (110, 150), "RUNNABLE": (230, 150),
           "RUNNING": (395, 150), "SLEEPING": (320, 30), "ZOMBIE": (110, 30)}
    for k, (x, y) in pos.items():
        fill = {"RUNNING": "#dcfce7", "RUNNABLE": "#dbeafe", "SLEEPING": "#fef9c3",
                "ZOMBIE": "#fee2e2"}.get(k, "#f1f5f9")
        box(d, x, y, 76, 28, k, fill, "#3e4c59", 8, True)
    arrow(d, 76, 164, 110, 164, "allocproc", dy=10)
    arrow(d, 186, 164, 230, 164, "fork done", dy=10)
    arrow(d, 306, 172, 395, 172, "scheduler picks", dy=4)
    arrow(d, 395, 156, 306, 156, "yield (time is up)", dy=-11)
    arrow(d, 440, 150, 380, 58, "sleep()", dx=22)
    arrow(d, 330, 58, 280, 150, "wakeup()", dx=-22)
    arrow(d, 410, 150, 186, 50, "exit()", dx=-20, dy=-12)
    arrow(d, 110, 44, 38, 150, "parent's wait()", dx=-34)
    text(d, W / 2, 6, "Only RUNNABLE processes can be chosen by the scheduler. "
         "MLFQ counts 'waiting time' only in RUNNABLE.", 7, "#52606d", "middle")
    return d


def architecture():
    d = Drawing(W, 260)
    text(d, 8, 248, "MECHANISM (how to switch) -- kernel/proc.c, kernel/trap.c", 7.5, "#3e4c59", bold=True)
    text(d, 8, 118, "POLICY (who runs, how long) -- kernel/sched.c (new)", 7.5, "#1757ac", bold=True)
    box(d, 10, 180, 105, 52, "timer interrupt\nclockintr()\n(trap.c)", "#ffedd5", "#a15c00")
    box(d, 130, 180, 105, 52, "usertrap()/kerneltrap()\nif should_yield:\n  yield()", "#ffedd5", "#a15c00")
    box(d, 250, 180, 105, 52, "sched() -> swtch\nback to the\nscheduler", "#ffedd5", "#a15c00")
    box(d, 370, 180, 100, 52, "scheduler()\nrun(c, p):\nswtch to p", "#ffedd5", "#a15c00")
    arrow(d, 115, 206, 130, 206)
    arrow(d, 235, 206, 250, 206)
    arrow(d, 355, 206, 370, 206)
    box(d, 10, 40, 105, 60, "sched_tick()\nrtime, qticks,\nvruntime;\naging (CPU 0)", "#dbeafe")
    box(d, 130, 40, 105, 60, "sched_should_yield()\nRR: qticks>=5\nSJF: every tick\nFCFS: higher queue?\nCFS: qticks>=slice", "#dbeafe", fs=6.8)
    box(d, 250, 40, 105, 60, "sched_wakeup()\nsched_proc_init()\nsched_dispatch()", "#dbeafe")
    box(d, 370, 40, 100, 60, "sched_pick()\nmlfq_pick() or\ncfs_pick()\n(+ LCG random)", "#dbeafe")
    arrow(d, 62, 180, 62, 100, "calls", dx=14, dash=[2, 2])
    arrow(d, 182, 180, 182, 100, "asks", dx=12, dash=[2, 2])
    arrow(d, 420, 180, 420, 100, "asks", dx=12, dash=[2, 2])
    arrow(d, 302, 180, 302, 100, "wakeup/alloc", dx=26, dash=[2, 2])
    text(d, W / 2, 14, "RR keeps xv6's original loop; MLFQ and CFS call sched_pick(). "
         "Selected at compile time: SCHEDULER=RR|MLFQ|CFS", 7, "#52606d", "middle")
    return d


def mlfq_queues():
    d = Drawing(W, 230)
    rows = [("Queue 1  -  Round Robin (quantum 5 ticks)", "highest priority", "#dcfce7", 160),
            ("Queue 2  -  approximate SJF (burst + confidence lottery, every tick)", "", "#dbeafe", 95),
            ("Queue 3  -  FCFS (non-preemptive; earliest arrival in queue first)", "lowest priority", "#fef9c3", 30)]
    for name, pr, fill, y in rows:
        box(d, 90, y, 280, 42, name, fill, "#3e4c59", 7.4, True)
        if pr:
            text(d, 375, y + 18, pr, 7, "#52606d")
        for k in range(4):
            d.add(Rect(110 + k * 22, y + 4, 18, 12, fillColor=colors.white,
                       strokeColor=colors.HexColor("#9aa5b1"), strokeWidth=0.5))
    box(d, 2, 160, 70, 42, "init, sh\n(exceptions)", "#f1f5f9", "#3e4c59", 7)
    arrow(d, 72, 181, 90, 181)
    box(d, 2, 30, 70, 42, "every new\nprocess", "#f1f5f9", "#3e4c59", 7)
    arrow(d, 72, 51, 90, 51)
    arrow(d, 420, 72, 420, 95, "aging: waited 800 ticks", dx=50, color="#1e7b34")
    arrow(d, 420, 137, 420, 160, "aging: waited 800 ticks", dx=50, color="#1e7b34")
    text(d, 230, 8, "Scheduler always serves the highest non-empty queue. "
         "Priorities never decrease in this project.", 7, "#52606d", "middle")
    return d


def tick_flow():
    d = Drawing(W, 120)
    xs = [5, 100, 195, 290, 385]
    labels = ["timer fires\n(every ~0.1 s)", "clockintr():\nticks++ (CPU 0)\nsched_tick()",
              "should_yield()?\nno -> keep\nrunning", "yes -> yield():\nstate=RUNNABLE\nsched()",
              "scheduler():\nsched_pick()\nrun(next)"]
    for x, lb in zip(xs, labels):
        box(d, x, 40, 88, 56, lb, "#eef2ff", "#3e4c59", 7)
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(d, a + 88, 68, b, 68)
    text(d, W / 2, 16, "Per-tick flow in this project. 'ticks' is the global clock; "
         "each CPU still accounts its own running process.", 7, "#52606d", "middle")
    return d


def timeline(A_label="A = 800"):
    d = Drawing(W, 150)
    left, right = 60, W - 10
    span = right - left
    # phases: 0..A, A..2A, 2A..end
    xA = left + span * 0.33
    x2A = left + span * 0.62
    rows = [("P1 (10/80)", [(left, xA, "#257de0", "runs alone (FCFS)"), (xA, x2A, "#e4e7eb", "waits in Q3"),
                            (x2A, right, "#9dc8f7", "shares SJF: ~31.5%")]),
            ("P2 (8/60)", [(left, xA, "#e4e7eb", "waits in Q3"), (xA, x2A, "#9dc8f7", "SJF with P3 (61%)"),
                           (x2A, right, "#257de0", "shares SJF: ~61%")]),
            ("P3 (12/90)", [(left, xA, "#e4e7eb", "waits in Q3"), (xA, x2A, "#9dc8f7", "SJF (39%)"),
                            (x2A, right, "#cce3fd", "shares SJF: ~7.4%")])]
    for i, (name, segs) in enumerate(rows):
        y = 105 - i * 30
        text(d, 4, y + 7, name, 7.2, "#1f2933", bold=True)
        for a, b, col, lb in segs:
            d.add(Rect(a + 1, y, b - a - 2, 20, fillColor=colors.HexColor(col), strokeColor=None, rx=3, ry=3))
            tc = "#ffffff" if col == "#257de0" else "#1f2933"
            text(d, (a + b) / 2, y + 7, lb, 6.8, tc, "middle")
    for x, lb in ((left, "t=0"), (xA, "t=A: P2,P3 promoted"), (x2A, "t=2A: P1 promoted")):
        d.add(Line(x, 22, x, 132, strokeColor=colors.HexColor("#52606d"), strokeDashArray=[2, 2], strokeWidth=0.6))
        text(d, x + 2, 12, lb, 6.8, "#1f2933")
    text(d, right, 140, A_label + " ticks;  dark = running most, grey = waiting", 6.8, "#52606d", "end")
    return d


def sjf_tree():
    d = Drawing(W, 150)
    box(d, 10, 60, 90, 34, "SJF decision\n(each tick)", "#f1f5f9", "#3e4c59", 7.5, True)
    box(d, 150, 100, 105, 30, "P2 (burst 8)\nrand <= 60 ?", "#dbeafe")
    box(d, 150, 20, 105, 30, "P1 (burst 10)\nrand <= 80 ?", "#dbeafe")
    box(d, 330, 112, 135, 26, "run P2:  61/100 = 61.0%", "#dcfce7", "#1e7b34", 7.2)
    box(d, 330, 52, 135, 26, "run P1: 0.39 x 0.81 = 31.6%", "#dcfce7", "#1e7b34", 7.2)
    box(d, 330, 6, 135, 26, "run P3 (last): 0.39 x 0.19 = 7.4%", "#dcfce7", "#1e7b34", 7.2)
    arrow(d, 100, 77, 150, 115)
    arrow(d, 255, 120, 330, 125, "yes (61%)", dy=4)
    arrow(d, 202, 100, 202, 50, "no (39%)", dx=20)
    arrow(d, 255, 40, 330, 65, "yes (81%)", dy=2)
    arrow(d, 255, 28, 330, 19, "no (19%)", dy=-9)
    return d


def vruntime_chart():
    d = Drawing(W, 170)
    left, bottom, w, h = 50, 30, 400, 120
    d.add(Line(left, bottom, left + w, bottom, strokeColor=colors.HexColor("#9aa5b1")))
    d.add(Line(left, bottom, left, bottom + h, strokeColor=colors.HexColor("#9aa5b1")))
    text(d, left + w, bottom - 14, "real time (ticks)", 7, "#52606d", "end")
    text(d, left - 4, bottom + h + 6, "vruntime", 7, "#52606d", "start")
    # simulate CFS with 2 procs: A weight 1024 (+1 per tick), B weight 335 (+3.06 per tick)
    va, vb = 0.0, 0.0
    pa, pb = [(left, bottom)], [(left, bottom)]
    T = 40
    sx, sy = w / T, h / 40.0
    for t in range(T):
        if va <= vb:
            va += 1.0
        else:
            vb += 1024 / 335
        pa.append((left + (t + 1) * sx, bottom + va * sy))
        pb.append((left + (t + 1) * sx, bottom + vb * sy))
    d.add(PolyLine(sum(pa, ()), strokeColor=BLUE, strokeWidth=2))
    d.add(PolyLine(sum(pb, ()), strokeColor=ORANGE, strokeWidth=2))
    d.add(Rect(left + 12, bottom + h - 8, 14, 3, fillColor=BLUE, strokeColor=None))
    text(d, left + 30, bottom + h - 9, "A: nice 0, weight 1024 (+1 per tick run)", 7, "#1f2933")
    d.add(Rect(left + 12, bottom + h - 22, 14, 3, fillColor=ORANGE, strokeColor=None))
    text(d, left + 30, bottom + h - 23, "B: nice 5, weight 335 (+3.06 per tick run)", 7, "#1f2933")
    text(d, W / 2, 6, "Simulation of the rule 'run the smallest vruntime': the curves stay together, "
         "so A gets ~3x more real CPU time than B.", 7, "#52606d", "middle")
    return d


def lock_order():
    d = Drawing(W, 110)
    steps = ["acquire\nwait_lock", "acquire\np->lock", "copy fields\nto local pi;\nsave p->parent",
             "release\np->lock", "acquire/release\nparent->lock\n(read ppid)", "release\nwait_lock",
             "copyout(pi)\nNO locks held"]
    x = 4
    for i, s in enumerate(steps):
        fill = "#dcfce7" if i == 6 else "#eef2ff"
        box(d, x, 36, 62, 50, s, fill, "#3e4c59", 6.6)
        if i < len(steps) - 1:
            arrow(d, x + 62, 61, x + 68, 61)
        x += 68
    text(d, W / 2, 14, "getprocs(): repeated for every slot of proc[]; at most ONE p->lock "
         "held at any time; same order as kwait() (wait_lock before p->lock).", 7, "#52606d", "middle")
    return d
