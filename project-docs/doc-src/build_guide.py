# build_guide.py -- builds deliverables/OS_Project_Study_Guide.pdf
import sys, re
sys.path.insert(0, "/home/user/deliverables/src")
from engine import *
import guide_a, guide_b, guide_c

LOG = "/home/user/deliverables/test_logs/"


def rd(name):
    return open(LOG + name).read()


def between(text, start, end=None):
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j].rstrip()


R = {}
R["part1"] = between(rd("part1_rr3.txt"), "$ ps", "$ \n") if False else between(rd("part1_rr3.txt"), "$ ps").rstrip("$ ").rstrip()
R["mlfq800"] = between(rd("mlfq_a800.txt"), "$ mlfqtest").replace("\n$ ", "").rstrip("$ ").rstrip()
R["mlfq1000"] = between(rd("mlfq_a100_w1000.txt"), "=== SJF level results").rstrip("$ ").rstrip()
R["cfs"] = between(rd("cfs_test.txt"), "$ cfstest").rstrip("$ ").rstrip()
R["cfsrr"] = between(rd("cfs_on_rr.txt"), "$ cfstest").rstrip("$ ").rstrip()
R["cfs2"] = between(rd("cfs_test2.txt"), "$ cfstest").rstrip("$ ").rstrip()
ticks = [l for l in rd("rr_debug.txt").splitlines() if l.startswith("[tick]")]
R["rrdebug"] = "\n".join(ticks[10:26])

b = B()
guide_a.title_page(b)
guide_a.how_to_use(b)
guide_a.ch_summary(b, R)
guide_a.ch_foundations(b)
guide_a.ch_tools(b)
guide_a.ch_architecture(b)
guide_b.ch_part1(b, R)
guide_b.ch_part2(b, R)
guide_b.ch_part3(b, R)
guide_c.ch_testing(b, R)
guide_c.ch_changelog(b)
guide_c.ch_analysis(b)
guide_c.ch_exam(b)
guide_c.ch_presentation(b)
guide_c.ch_demo(b)
guide_c.ch_summary(b)
guide_c.appendix(b)

doc = Doc("/home/user/deliverables/OS_Project_Study_Guide.pdf", "OS Project Phase 1 - Study Guide")
doc.multiBuild(b.f)
print("pages:", doc.page)
