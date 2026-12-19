#!/usr/bin/env python3
"""Builds project-docs/Project_Report.pdf (reportlab). Run from the project root:
   python3 project-docs/doc-src/build_report.py"""
import csv, statistics as st
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                KeepTogether, PageBreak)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'project-docs' / 'Project_Report.pdf'
BLUE = colors.HexColor('#1a5fb4'); ORANGE = colors.HexColor('#fdf0dc'); OEDGE = colors.HexColor('#c98a2b')
LBLUE = colors.HexColor('#e3eefb'); GREY = colors.HexColor('#f3f4f6')

ss = getSampleStyleSheet()
body = ParagraphStyle('b', parent=ss['BodyText'], fontName='Helvetica', fontSize=9.2, leading=12.4, spaceAfter=4)
small = ParagraphStyle('s', parent=body, fontSize=8, leading=10)
h1 = ParagraphStyle('h1', parent=ss['Heading1'], fontName='Helvetica-Bold', fontSize=13.5, textColor=BLUE, spaceBefore=8, spaceAfter=4)
h2 = ParagraphStyle('h2', parent=ss['Heading2'], fontName='Helvetica-Bold', fontSize=10.5, spaceBefore=5, spaceAfter=2)
title = ParagraphStyle('t', parent=ss['Title'], fontName='Helvetica-Bold', fontSize=20, textColor=BLUE, alignment=0, spaceAfter=2)
sub = ParagraphStyle('st', parent=body, fontName='Helvetica-Bold', fontSize=11.5, leading=15)
cap = ParagraphStyle('cap', parent=small, textColor=colors.HexColor('#555555'), alignment=1)

def P(t, s=body): return Paragraph(t, s)
def C(t): return f'<font name="Courier" color="#a02b0e">{t}</font>'
def bullets(items): return [P('&bull;&nbsp;' + i, ParagraphStyle('li', parent=body, leftIndent=10, firstLineIndent=-7, spaceAfter=1.5)) for i in items]

def table(rows, widths, header=True, fs=8.2):
    data = [[Paragraph(str(c), ParagraphStyle('tc', parent=small, fontSize=fs, leading=fs + 2.2,
             fontName='Helvetica-Bold' if (header and i == 0) else 'Helvetica')) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c8c8c8')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('TOPPADDING', (0, 0), (-1, -1), 2.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2)]
    if header: style.append(('BACKGROUND', (0, 0), (-1, 0), GREY))
    t.setStyle(TableStyle(style)); return t

def box(d, x, y, w, h, text, fill=ORANGE, edge=OEDGE):
    d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=fill, strokeColor=edge, strokeWidth=0.8))
    lines = text.split('\n')
    for i, ln in enumerate(lines):
        d.add(String(x + w / 2, y + h / 2 + (len(lines) / 2 - i - 0.75) * 9.5, ln, fontName='Helvetica', fontSize=7.6, textAnchor='middle'))

def arrow(d, x1, y1, x2, y2, label=None, dash=None):
    d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor('#444444'), strokeWidth=0.9, strokeDashArray=dash))
    import math
    a = math.atan2(y2 - y1, x2 - x1); s = 4.5
    d.add(Polygon([x2, y2, x2 - s * math.cos(a - 0.4), y2 - s * math.sin(a - 0.4), x2 - s * math.cos(a + 0.4), y2 - s * math.sin(a + 0.4)],
                  fillColor=colors.HexColor('#444444'), strokeColor=None))
    if label: d.add(String((x1 + x2) / 2, (y1 + y2) / 2 + 3, label, fontName='Helvetica-Oblique', fontSize=6.6, textAnchor='middle', fillColor=colors.HexColor('#555555')))

def architecture():
    d = Drawing(480, 150)
    for i, lab in enumerate(['loggen 1', 'loggen 2', None, 'loggen N']):
        if lab: box(d, 0, 118 - i * 30, 58, 24, lab + '\n(process)', fill=LBLUE, edge=BLUE)
        else: d.add(String(29, 64, '...', fontSize=9, textAnchor='middle'))
    box(d, 80, 48, 78, 80, 'collector:\nreader thread\nper connection\n(provided.c)\nparse + on_record')
    for y, ty in ((130, 118), (100, 98), (40, 58)): arrow(d, 58, y, 80, ty)
    d.add(String(69, 136, 'TCP', fontName='Helvetica-Oblique', fontSize=6.6, textAnchor='middle'))
    box(d, 198, 60, 92, 56, 'bounded queue\nhigh lane: ERROR/WARN\nnormal lane: others\nshared CAPACITY\n3 high : 1 normal')
    arrow(d, 158, 88, 198, 88, 'queue_push')
    box(d, 330, 60, 72, 56, 'worker threads\nx WORKERS\nengine_process\n(lock[server])')
    arrow(d, 290, 88, 330, 88, 'queue_pop')
    box(d, 422, 60, 58, 56, 'alert process\n(fork, no exec)\nonly writer\nof ALERT lines', fill=LBLUE, edge=BLUE)
    arrow(d, 402, 88, 422, 88)
    d.add(String(412, 92, 'pipe', fontName='Helvetica-Oblique', fontSize=6.6, textAnchor='middle'))
    box(d, 170, 6, 310, 30, 'coordinator (main thread): sigtimedwait(SIGINT/SIGTERM); monitors input_done,\ninput_failed, children_poll, audit.failed; runs the ordered shutdown', fill=GREY, edge=colors.grey)
    return d

def bench_chart(meds):
    d = Drawing(480, 150)
    bc = VerticalBarChart(); bc.x = 40; bc.y = 25; bc.width = 300; bc.height = 110
    bc.data = [[meds[(1, 1)][1] / 1000, meds[(10, 1)][1] / 1000], [meds[(1, 4)][1] / 1000, meds[(10, 4)][1] / 1000]]
    bc.categoryAxis.categoryNames = ['1 server', '10 servers']; bc.categoryAxis.labels.fontSize = 8; bc.categoryAxis.labels.fontName = 'Helvetica'; bc.valueAxis.labels.fontName = 'Helvetica'
    bc.valueAxis.valueMin = 0; bc.valueAxis.labels.fontSize = 7; bc.valueAxis.valueMax = 600; bc.valueAxis.valueStep = 100
    bc.bars[0].fillColor = colors.HexColor('#9ec5f0'); bc.bars[1].fillColor = BLUE
    bc.barLabelFormat = '%.0fk'; bc.barLabels.fontSize = 7; bc.barLabels.fontName = 'Helvetica'; bc.barLabels.nudge = 6
    d.add(bc)
    d.add(String(12, 80, 'records/s', fontSize=7, textAnchor='middle', angle=90))
    lg = Legend(); lg.x = 360; lg.y = 115; lg.fontSize = 8; lg.fontName = 'Helvetica'; lg.alignment = 'right'
    lg.colorNamePairs = [(colors.HexColor('#9ec5f0'), '1 worker'), (BLUE, '4 workers')]; d.add(lg)
    d.add(String(360, 75, f'S4 (1 server)   = {meds[(1,1)][0]/meds[(1,4)][0]:.2f}', fontSize=8))
    d.add(String(360, 62, f'S4 (10 servers) = {meds[(10,1)][0]/meds[(10,4)][0]:.2f}', fontSize=8))
    d.add(String(360, 45, 'median of 3 trials,', fontSize=7, fillColor=colors.grey))
    d.add(String(360, 35, '20 000 records/server', fontSize=7, fillColor=colors.grey))
    return d

def footer(canvas, doc):
    canvas.saveState(); canvas.setFont('Helvetica', 7.5); canvas.setFillColor(colors.grey)
    canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
    canvas.drawString(18 * mm, 10 * mm, 'OS Final Project - Multi-Server Log Collection and Parallel Processing - Report')
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f'Page {doc.page}'); canvas.restoreState()

def main():
    rows = list(csv.DictReader(open(ROOT / 'results.csv')))
    meds = {}
    for n in (1, 10):
        for w in (1, 4):
            rr = [r for r in rows if int(r['servers']) == n and int(r['workers']) == w]
            meds[(n, w)] = (st.median(float(r['seconds']) for r in rr), st.median(float(r['throughput']) for r in rr),
                            st.median(float(r['cpu_percent']) for r in rr), int(rr[0]['peak_rss_kb']))
    ext = {(int(r['servers']), int(r['workers']), int(r['capacity'])): r for r in csv.DictReader(open(ROOT / 'benchmark_results/summary.csv'))}
    prs = {(int(r['servers']), int(r['workers']), int(r['capacity'])): r for r in csv.DictReader(open(ROOT / 'pressure_results/summary.csv'))}

    s = []
    s += [P('Operating Systems - Final Project', sub), P('Project Report', title),
          P('Multi-Server Log Collection and Parallel Processing System (C11, POSIX threads, processes, pipes)', sub), Spacer(1, 5)]
    s.append(table([['Team member 1', 'Mohammad Sadra Mohammad Pour - 40331425'], ['Team member 2', 'Sana Abdali - 40431501'],
                    ['Course', 'Operating Systems, Dr. Taheri Javan - Amirkabir University of Technology'],
                    ['Scope', 'the 19 STUDENT regions of src/student.c, plus tests/extra.c, tests/integration.py and new Makefile targets']],
                   [32 * mm, 142 * mm], header=False))
    s.append(Spacer(1, 4))
    s.append(P('<b>Abstract.</b> All required functions were implemented: a bounded two-lane priority queue, a per-server-locked rule engine, '
               'worker threads, generator child processes, a separate alert process fed through an anonymous pipe, and a coordinator with '
               'synchronous signal handling and an ordered shutdown. The public test, 268 added unit checks and 15 end-to-end scenarios pass; '
               'ThreadSanitizer, ASan/UBSan and valgrind report no races, memory errors or leaks. A requested stop finishes in about 0.1 s '
               'with ' + C('interrupted=1 failed=0') + ' and no remaining children. With 10 servers, 4 workers are 3.62x faster than 1; '
               'with a single server they are 4.3x <i>slower</i> (explained in section 6).'))

    s.append(P('1. Architecture and data path', h1))
    s.append(architecture()); s.append(P('Figure 1 - Processes (blue), collector threads and data structures (orange).', cap))
    s.append(P('Startup order in ' + C('run_project') + ': block SIGINT/SIGTERM with ' + C('pthread_sigmask') + ' and ignore SIGPIPE &rarr; '
               + C('queue_init') + ', ' + C('engine_init') + ' &rarr; ' + C('audit_start') + ' (forks the alert process while the collector '
               'still has a single thread and no listener) &rarr; ' + C('input_open') + ' (listener with FD_CLOEXEC) &rarr; ' + C('children_spawn')
               + ' (still no threads) &rarr; worker threads &rarr; ' + C('input_start') + ' &rarr; ' + C('READY') + ' on stderr. Every thread '
               'inherits the blocked mask, so only the coordinator receives the stop signals, via ' + C('sigtimedwait') + ' with a 20 ms timeout. '
               'Nothing locks or joins inside a signal handler, because there is no handler.'))

    s.append(P('2. Bounded queue, scheduling and why there is no starvation', h1))
    s.append(P('Each lane is a circular array of CAPACITY records (' + C('items[lane][(head+lane_count) % capacity]') + '). Only the shared '
               + C('count') + ' is compared with CAPACITY, so neither lane reserves space and the total can never exceed the capacity. '
               + C('queue_push') + ' copies the record (the reader\'s record is temporary), and updates ' + C('accepted') + ' and '
               + C('peak') + ' under the lock. ' + C('queue_pop') + ' chooses the lane under the same lock: if both lanes have data and '
               + C('high_streak &lt; 3') + ' it takes a high record and increments the streak, otherwise it takes a normal record and resets '
               'the streak to 0; if only one lane has data it takes from that lane and resets the streak to 0.'))
    s.append(P('<b>Starvation bound.</b> While the normal lane is non-empty, every block of at most four consecutive pops contains a normal '
               'record. A normal record with k records ahead of it in its lane is therefore removed after at most 4(k+1) pops, however many '
               'ERROR/WARN records keep arriving. Inside a lane the order is FIFO, so no record is ever overtaken by a later one of the same '
               'lane. With the handout example (A normal, then B, C, D, E high) the order is B, C, D, A, E, as the public test checks.'))
    s.append(P('<b>Waiting.</b> Full producers wait on ' + C('not_full') + ' and empty consumers on ' + C('not_empty') + ', always in a '
               + C('while') + ' loop that re-checks ' + C('count') + ' and ' + C('closed') + ' (spurious wake-ups and races between waiters are '
               'harmless). ' + C('queue_close') + ' sets ' + C('closed') + ' and broadcasts both conditions: blocked pushes return 0, and pops '
               'keep returning records until the queue is empty, then return 0. There is no busy waiting and no record is dropped.'))

    s.append(P('3. Engine, rules and locks', h1))
    s.append(P(C('engine_process') + ' locks only ' + C('lock[server-1]') + ', reads the clock <i>under that lock</i>, updates '
               + C('total/errors/warns') + ' and calls ' + C('rule_update') + ', then unlocks and only <i>after</i> that sends the '
               + C('Alert') + '. Different servers are processed in parallel. ' + C('rule_update(r,k,t)') + ' keeps only the last k match times '
               'in ' + C('recent[]') + ' (k = 5 for ERROR, 3 for WARN/auth/"Login failed", all compared exactly). The threshold is met when the '
               'oldest of those k times is &gt; t&minus;10 s, i.e. inside the window (t&minus;10 s, t]. A match during the cooldown '
               '(t &minus; last_alert &lt; 60 s) only increments ' + C('suppressed') + '; ' + C('last_alert') + ' is not changed, so the '
               'cooldown is never extended. With errors at 0-4 s the alert fires at 4 s, a match at 5 s is suppressed, and with a full window '
               'at 64 s a new alert is allowed (tested with an injected clock at exactly 10 s and 60 s).'))
    s.append(P('<b>Lock discipline.</b> A thread never holds two locks at the same time: queue lock and server lock are never nested, the '
               'pipe write and the optional ' + C('WORK_US') + ' sleep happen with no lock held, and the alert process takes no lock at all, '
               'so lock-order deadlock is impossible. A slow alert reader can only make ' + C('write()') + ' block in a worker that holds no '
               'lock; the queue and the other workers continue.'))

    s.append(P('4. Alert process and pipe life cycle', h1))
    s += bullets([
        C('audit_start') + ': ' + C('pipe()') + ', then FD_CLOEXEC on both ends (no generator inherits them after ' + C('exec') + '), '
        + C('fflush') + ' and ' + C('fork') + '. The child closes the write end and runs ' + C('audit_read_loop') + '; it keeps SIGINT/SIGTERM '
        'blocked, so a Ctrl+C on the process group cannot discard queued alerts. Only EOF ends it. The parent closes the read end.',
        C('audit_send') + ': one ' + C('write()') + ' of the 16-byte ' + C('Alert') + ' (&le; PIPE_BUF, so it is atomic and events from several '
        'workers never interleave), retried on EINTR. EPIPE (SIGPIPE is ignored) or a short write sets the atomic ' + C('failed') + ' flag; '
        'the coordinator then starts a failure shutdown.',
        C('audit_read_loop') + ': accumulates bytes until a whole ' + C('Alert') + ' has arrived (short reads, EINTR), validates server 1-10, '
        'rule 0/1 and time &ge; 0, prints and flushes exactly one line, and returns non-zero for an EOF in the middle of an event or for an '
        'invalid event (it keeps reading after an invalid event, so writers do not get EPIPE).',
        C('audit_finish') + ': called only after <i>all</i> workers have been joined, so no worker can still write. It closes the write end '
        '(the child sees EOF and exits after printing everything), reaps the child with ' + C('waitpid') + ' and fails on any recorded '
        'failure or abnormal exit. Every accepted alert is therefore printed before the collector exits.'])

    s.append(P('5. Child processes and controlled shutdown', h1))
    s.append(P(C('children_spawn') + ' forks N generators before any thread exists. Each child restores SIGINT/SIGTERM/SIGPIPE to SIG_DFL, '
               'unblocks all signals and runs ' + C('execl("./bin/loggen", PORT, ID, RECORDS, DELAY_US, SEED)') + ', or ' + C('_exit(127)')
               + ' if exec fails. PIDs are kept even after a partial failure, so they can still be stopped and reaped. Encoding of '
               + C('pid[i]') + ': &gt; 0 = running, &lt; 0 = SIGTERM sent by ' + C('children_stop') + ' (shutdown requested, exit status is '
               'not a failure), 0 = reaped. ' + C('children_poll') + ' uses ' + C('WNOHANG') + '; ' + C('children_join') + ' blocks.'))
    s.append(table([['#', 'Shutdown step (requested stop, failure, or normal end of input)'],
                    ['1', 'On a stop request or failure: ' + C('children_stop') + ' and ' + C('stop_input') + '. On a normal finish, ' + C('input_done') + ' became 1.'],
                    ['2', C('join_input') + ': the workers are still running, so readers blocked in ' + C('queue_push') + ' on a full queue are released and finish their callbacks.'],
                    ['3', C('queue_close') + ' (wakes all waiters), then join every worker: the accepted records are drained, none is processed twice.'],
                    ['4', C('children_join') + ' (no zombies), then ' + C('audit_finish') + ' (close the pipe, reap the alert process).'],
                    ['5', C('print_summary') + ' (elapsed CLOCK_MONOTONIC time, ' + C('getrusage(RUSAGE_SELF)') + ' CPU and peak RSS), then ' + C('input_free') + ', ' + C('engine_destroy') + ', ' + C('queue_destroy') + '. Exit 0 for a normal or requested stop, 1 for a failure.']],
                   [8 * mm, 166 * mm]))
    s.append(Spacer(1, 3))
    s.append(P('Partial startup failures follow the same path: flags record what was initialized, and only those parts are undone. Without '
               'the generator binary the collector prints ' + C('failed=1') + ' and exits with 1 in about 50 ms. During a requested stop, '
               'records not yet received may be lost (as the handout allows), but every accepted record is processed exactly once '
               '(' + C('accepted == processed') + ' in every stop test).'))

    s.append(P('Real bug found and fixed', h2))
    s.append(P('<b>Symptom.</b> With Ctrl+C on the whole process group, the generators die from SIGINT at the same time as the collector. '
               'Depending on timing, the coordinator\'s loop could run ' + C('children_poll') + ' (child killed by a signal) or see '
               + C('input_failed') + ' (a generator killed in the middle of a line leaves a partial record) <i>before</i> it consumed its own '
               'pending SIGINT, and then reported a requested stop as ' + C('failed=1') + ' with exit code 1. <b>Fix.</b> Before declaring '
               'any runtime failure, the coordinator calls ' + C('sigtimedwait') + ' with a zero timeout; if SIGINT/SIGTERM is pending, the '
               'run is treated as interrupted, and child statuses and partial lines after a requested stop are not counted as failures. '
               '<b>Check.</b> 40 group SIGINTs at random times (50-600 ms) all give ' + C('interrupted=1 failed=0') + ' and exit 0. ThreadSanitizer '
               'also found a data race in our <i>test harness</i> (a plain ' + C('int done') + ' flag polled by the main thread), fixed with '
               + C('_Atomic') + '; no race was reported in ' + C('student.c') + '.'))

    s.append(P('Tests', h2))
    s.append(table([['Test', 'What it shows'],
                    ['make test (public)', 'priority/fairness order B, C, D, A, E'],
                    ['tests/extra.c (15 groups, 268 checks)', 'exact 3:1 pattern and FIFO; streak reset; one lane using the full shared capacity; blocking on full/empty + wake-up by close; 8 producers x 8 consumers, capacity 1/8/64, every record exactly once; window edge at exactly 10 s; cooldown at exactly 60 s; no extension on suppression; exact matching; concurrent engine counters; 8 threads x 500 pipe events; byte-by-byte and split events; truncated/invalid events; EPIPE after the reader dies; children normal/stopped/failing, no zombies'],
                    ['tests/integration.py (15 scenarios)', 'per-server totals/ERROR/WARN equal to the xorshift reference; ALERT lines = alert counters; capacity 1; 0 records; paced; 64 workers; rich workload; 500 000 records; SIGTERM (handout command, stops in 0.14 s); group SIGINT; SIGTERM 50 ms after start; missing generator binary'],
                    ['make tsan / asan, valgrind', 'no data races, no memory errors, no leaks (project-docs/test_logs)']],
                   [48 * mm, 126 * mm]))

    s.append(P('6. Performance', h1))
    s.append(P('Environment: Linux 6.18 (cloud VM), 4 vCPU Intel Xeon @ 2.10 GHz (1 thread per core), 16 GB RAM, GCC 13.3 with -O2. '
               + C('python3 benchmark.py') + ': 20 000 records per server, capacity 256, seed 123, unpaced producers, WORK_US = 0, 3 trials each. '
               'CPU% and RSS are for the collector process only (no generators or alert process); CPU% can be above 100 % on several cores.'))
    s.append(table([['servers', 'workers', 'median time (s)', 'median throughput (rec/s)', 'median CPU %', 'peak RSS (KB)'],
                    *[[n, w, f'{meds[(n,w)][0]:.3f}', f'{meds[(n,w)][1]:,.0f}', f'{meds[(n,w)][2]:.0f}', meds[(n,w)][3]] for n in (1, 10) for w in (1, 4)]],
                   [20 * mm, 20 * mm, 30 * mm, 44 * mm, 28 * mm, 32 * mm]))
    s.append(bench_chart(meds))
    s.append(P('Figure 2 - Median throughput of the four required configurations (results.csv).', cap))
    e = lambda n, w, c=256: ext[(n, w, c)]
    s.append(P('<b>Analysis.</b> <i>10 servers:</i> S4 = T1/T4 = %.2f. With one worker, ten reader threads keep the queue full (peak = 256) '
               'and the single consumer is the bottleneck; with four workers the per-server locks let different servers be processed '
               'in parallel, and the collector uses %.0f%% CPU instead of %.0f%%. The extended benchmark (rich workload, 50 000 records, '
               '5 trials) gives the same picture: 1/2/4/8 workers reach %.0fk, %.0fk, %.0fk and %.0fk rec/s (speedup %.2f with 8 workers, '
               'efficiency %.2f); 4 vCPUs are shared by the readers, the workers, 10 generator processes and the alert process, so the gain '
               'flattens out after 4 workers. <i>1 server:</i> S4 = %.2f, a slowdown. Only one TCP reader produces records, so the input '
               'side is the limit and 1 worker already keeps up (%.0fk rec/s). With more workers, all of them compete for the same queue '
               'mutex <i>and</i> the same server mutex (every record has server = 1), so most lock acquisitions go to the kernel (futex '
               'sleep/wake-up), and each condition signal wakes a thread on another core. The extended run confirms this (%.0fk rec/s with '
               '2, 4 or 8 workers against %.0fk with 1). The design rule (one mutex per server) gives parallelism only <i>across</i> '
               'servers, as expected.'
               % (meds[(10,1)][0]/meds[(10,4)][0], meds[(10,4)][2], meds[(10,1)][2],
                  float(e(10,1)['median_throughput'])/1e3, float(e(10,2)['median_throughput'])/1e3, float(e(10,4)['median_throughput'])/1e3,
                  float(e(10,8)['median_throughput'])/1e3, float(e(10,8)['speedup_vs_1']), float(e(10,8)['parallel_efficiency']),
                  meds[(1,1)][0]/meds[(1,4)][0], meds[(1,1)][1]/1e3,
                  float(e(1,4)['median_throughput'])/1e3, float(e(1,1)['median_throughput'])/1e3)))
    pr = lambda w, c: float(prs[(10, w, c)]['median_throughput']) / 1e3
    s.append(P('<b>Queue capacity (pressure experiment, 10 servers).</b> Capacity 1 / 16 / 256 gives %.0fk / %.0fk / %.0fk rec/s with 4 '
               'workers and %.0fk / %.0fk / %.0fk with 8. With capacity 1 every push and pop goes to sleep and needs a wake-up, so extra '
               'workers do not help (S = %.2f); a larger buffer absorbs bursts and lets producers and consumers run at the same time. '
               'Peak RSS is about 15-17 MB in every configuration: the queue (2 x 256 x 212 bytes) is tiny next to the thread stacks and the '
               'C library, and memory does not grow with the number of records.'
               % (pr(4,1), pr(4,16), pr(4,256), pr(8,1), pr(8,16), pr(8,256), float(prs[(10,4,1)]['speedup_vs_1']))))

    s.append(P('7. Team contributions and use of AI', h1))
    s.append(table([['Member', 'Contribution'],
                    ['Mohammad Sadra Mohammad Pour (40331425)<br/>Part A: the data path inside the collector',
                     'Bounded two-lane queue (' + C('queue_init/push/pop/close/destroy') + '), the 3:1 scheduling policy and the starvation '
                     'argument; worker threads (' + C('worker') + '); rule engine (' + C('engine_init') + ', ' + C('rule_update') + ', '
                     + C('engine_process') + ', ' + C('engine_destroy') + ') with per-server locks, the 10 s window and the 60 s cooldown; '
                     'queue and engine unit tests; benchmarks and the performance analysis (section 6).'],
                    ['Sana Abdali (40431501)<br/>Part B: processes, IPC and shutdown',
                     'Alert process and pipe (' + C('audit_start/read_loop/send/finish') + '); generator children (' + C('children_spawn/poll/stop/join')
                     + '); the coordinator ' + C('run_project') + ': signal handling with ' + C('sigtimedwait') + ', startup and shutdown order, '
                     'partial failures; pipe/children unit tests, the end-to-end tests and the Ctrl+C bug fix (section 5).']],
                   [52 * mm, 122 * mm]))
    s.append(Spacer(1, 3))
    s.append(P('<b>AI usage statement (required by the course).</b> An AI coding assistant (Claude Code, Anthropic) was used in this phase. '
               'It drafted the implementation of the student regions in ' + C('src/student.c') + ', the added tests (' + C('tests/extra.c')
               + ', ' + C('tests/integration.py') + '), the README section and this report, and ran the builds, tests, sanitizers and '
               'benchmarks whose real output is in ' + C('project-docs/test_logs') + ', ' + C('results.csv') + ', ' + C('benchmark_results/')
               + ' and ' + C('pressure_results/') + '. Example requests: "implement the project requirements", "add tests for the 10 s and '
               '60 s edges and for fragmented pipe events". Each member is responsible for explaining, running and modifying the parts '
               'listed in the table above; the full walkthrough we studied is in ' + C('project-docs/Study_Guide.pdf') + '.'))
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
                            title='OS Final Project - Report', author='Mohammad Pour, Abdali')
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print('wrote', OUT)

if __name__ == '__main__':
    main()
