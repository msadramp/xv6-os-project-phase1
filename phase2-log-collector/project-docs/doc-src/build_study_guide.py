#!/usr/bin/env python3
"""Builds project-docs/Study_Guide.pdf. Run from the project root:
   python3 project-docs/doc-src/build_study_guide.py
Code excerpts are read from src/student.c, so the guide always matches the code."""
import csv, re, statistics as st, sys
from pathlib import Path
from xml.sax.saxutils import escape
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_report as R
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
                                Preformatted, KeepTogether, CondPageBreak)

ROOT = R.ROOT
OUT = ROOT / 'project-docs' / 'Study_Guide.pdf'
SRC = (ROOT / 'src' / 'student.c').read_text()
A_COL = colors.HexColor('#1a5fb4')   # Part A (Sadra)
B_COL = colors.HexColor('#26a269')   # Part B (Sana)

body, small, h1, h2, cap, C, P = R.body, R.small, R.h1, R.h2, R.cap, R.C, R.P
h3 = ParagraphStyle('h3', parent=h2, fontSize=9.6, spaceBefore=4, spaceAfter=1)
code_st = ParagraphStyle('code', fontName='Courier', fontSize=6.9, leading=8.3, backColor=colors.HexColor('#f6f8fa'),
                         borderColor=colors.HexColor('#d0d7de'), borderWidth=0.5, borderPadding=3, spaceBefore=3, spaceAfter=6)
qst = ParagraphStyle('q', parent=body, fontName='Helvetica-Bold', spaceAfter=0, spaceBefore=3)
ast = ParagraphStyle('a', parent=body, leftIndent=10)

def region(name):
    m = re.search(r'/\* STUDENT_BEGIN %s \*/\n(.*?)/\* STUDENT_END %s \*/' % (name, name), SRC, re.S)
    return m.group(1).rstrip('\n')

def signature(name):
    """The function header line(s) just above a region."""
    i = SRC.index('/* STUDENT_BEGIN %s */' % name)
    line = SRC.rfind('\n', 0, i - 1)
    return SRC[line + 1:i - 1].strip()

def code(text):
    return Preformatted(text, code_st, maxLineLength=118, newLineChars='    ')

def fn(name):
    return code(signature(name) + '\n' + region(name) + '\n}')

def callout(kind, text):
    colours = {'why': ('#e8f1fb', '#1a5fb4', 'Why'), 'exam': ('#fff4e0', '#c98a2b', 'Examiner may ask'),
               'warn': ('#fdecea', '#c01c28', 'Common mistake'), 'demo': ('#e9f7ef', '#26a269', 'Demo'),
               'say': ('#f3eefb', '#613583', 'Say it like this')}
    bg, edge, label = colours[kind]
    t = Table([[Paragraph('<b>%s.</b> %s' % (label, text), ParagraphStyle('c', parent=body, spaceAfter=0))]], colWidths=[174 * mm])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(bg)), ('LINEBEFORE', (0, 0), (0, -1), 2.5, colors.HexColor(edge)),
                           ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
    return [t, Spacer(1, 4)]

def owner_bar(part):
    col, txt = (A_COL, 'PART A - presented by Mohammad Sadra Mohammad Pour') if part == 'A' else \
               (B_COL, 'PART B - presented by Sana Abdali')
    t = Table([[Paragraph('<font color="white"><b>%s</b></font>' % txt, small)]], colWidths=[174 * mm])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), col), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    return [t, Spacer(1, 3)]

def qa(pairs):
    out = []
    for i, (q, a) in enumerate(pairs, 1):
        out.append(KeepTogether([Paragraph('Q%d. %s' % (i, q), qst), Paragraph(a, ast)]))
    return out

B = R.bullets

def main():
    rows = list(csv.DictReader(open(ROOT / 'results.csv')))
    med = {}
    for n in (1, 10):
        for w in (1, 4):
            rr = [r for r in rows if int(r['servers']) == n and int(r['workers']) == w]
            med[(n, w)] = (st.median(float(r['seconds']) for r in rr), st.median(float(r['throughput']) for r in rr),
                           st.median(float(r['cpu_percent']) for r in rr))
    s = []
    # ------------------------------------------------------------------ title
    s += [Spacer(1, 30 * mm), P('Operating Systems - Final Project', R.sub), P('Study Guide', R.title),
          P('Multi-Server Log Collection and Parallel Processing System', R.sub), Spacer(1, 6)]
    s.append(R.table([['Team member 1', 'Mohammad Sadra Mohammad Pour - 40331425 - presents Part A (data path)'],
                      ['Team member 2', 'Sana Abdali - 40431501 - presents Part B (processes, IPC, shutdown)'],
                      ['Course', 'Operating Systems, Dr. Taheri Javan - Amirkabir University of Technology, Fall 1405'],
                      ['Code', 'phase2-log-collector/ in github.com/msadramp/xv6-os-project-phase1']], [32 * mm, 142 * mm], header=False))
    s.append(Spacer(1, 6))
    s.append(P('<b>What this guide is for.</b> The handout says every member must explain the main parts of the code, the reason '
               'for each lock and condition variable, and the stop sequence, and must be able to make a <i>small change</i> during '
               'the defense. This guide gives you exactly that: the OS ideas the project uses (chapter 2), what we built and how '
               'the parts fit (chapter 1), a walkthrough of every function with the real code (chapters 3-5), how to run the '
               'demo (chapter 6), how to read the performance numbers (chapter 7), small changes you may be asked to make '
               '(chapter 8), questions with answers (chapter 9), and a one-page summary (chapter 10).'))
    s.append(P('<b>Who presents what.</b>', h2))
    s.append(R.table([['', 'Mohammad Sadra Mohammad Pour - Part A', 'Sana Abdali - Part B'],
                      ['Topic', 'Everything <i>inside</i> the collector between a record arriving and its statistics being updated',
                       'Everything about <i>processes</i>: generators, the alert process, the pipe, signals, startup and shutdown'],
                      ['Functions', 'queue_init, queue_push, queue_pop, queue_close, queue_destroy, worker, engine_init, rule_update, engine_process, engine_destroy',
                       'audit_start, audit_read_loop, audit_send, audit_finish, children_spawn, children_poll, children_stop, children_join, run_project'],
                      ['OS ideas', 'mutex, condition variables, bounded buffer (producer-consumer), starvation, fine-grained locking, monotonic time',
                       'fork / exec / waitpid, zombies, pipes, PIPE_BUF atomicity, EOF, SIGPIPE/EPIPE, FD_CLOEXEC, signal masks, sigtimedwait'],
                      ['Chapters', '3, 7 and its half of 8, 9', '4, 5, 6 and its half of 8, 9'],
                      ['Demo', 'make test; ./bin/extra (queue and engine groups); benchmark numbers', 'SIGTERM demo; Ctrl+C demo; make check; no leftover processes']],
                     [20 * mm, 77 * mm, 77 * mm]))
    s.append(Spacer(1, 4))
    s += callout('say', 'Both of you should read chapters 1, 2 and 10 completely. The examiner can ask either member about any part, '
                 'so read your partner\'s chapter once as well; you only have to know your own part in full detail.')

    # ------------------------------------------------------- 5-minute talk
    s.append(P('Five-minute presentation script', h2))
    s.append(R.table([['Time', 'Speaker', 'What to say and show'],
                      ['0:00-0:40', 'Sadra', 'The goal: N generator processes send logs over TCP; the collector queues them, workers update per-server statistics and raise alerts; alerts go through a pipe to a separate process. Show Figure 1.'],
                      ['0:40-2:00', 'Sadra', 'Queue: two FIFO lanes, one shared capacity, at most 3 high records in a row so normal records cannot starve (example B, C, D, A, E). Engine: one lock per server, clock read under the lock, window (t-10, t], 60 s cooldown. Run make test.'],
                      ['2:00-3:20', 'Sana', 'Processes: audit process forked first, pipe with FD_CLOEXEC, one atomic write per 16-byte alert. Generators: fork + exec, waitpid. Signals blocked and read with sigtimedwait - no signal handler.'],
                      ['3:20-4:20', 'Sana', 'Shutdown order (5 steps, chapter 5) and live SIGTERM demo: interrupted=1 failed=0, accepted == processed, exit 0, no processes left. Mention the Ctrl+C bug we found and fixed.'],
                      ['4:20-5:00', 'Sadra', 'Results: 10 servers 3.62x faster with 4 workers; 1 server slower (single reader, one lock); tests: 268 unit checks, 15 end-to-end, TSan/ASan/valgrind clean.']],
                     [18 * mm, 16 * mm, 140 * mm]))

    # ------------------------------------------------------------ chapter 1
    s.append(PageBreak())
    s.append(P('1. The project in one page', h1))
    s.append(P('Several <b>generator processes</b> (' + C('bin/loggen') + ', one per "server") each open a TCP connection to the '
               '<b>collector</b> on localhost and send text lines like ' + C('2026-10-01T08:24:35Z|srv-03|auth|WARN|Login failed') + '. '
               'The provided code (' + C('provided.c') + ') has one reader thread per connection that parses each line into a fixed-size '
               + C('Record') + ' and calls ' + C('on_record') + ', which calls our ' + C('queue_push') + '. Our <b>worker threads</b> '
               'take records out of the queue and call ' + C('engine_process') + ', which updates the statistics of that server and checks '
               'two alert rules. A new alert is sent through a <b>pipe</b> to the <b>alert process</b>, which is the only process that '
               'prints ' + C('ALERT') + ' lines. The main thread is the <b>coordinator</b>: it starts everything, waits for the end of input '
               'or a stop signal, and shuts everything down in a fixed order. At the end it prints 10 ' + C('SERVER') + ' lines and one '
               + C('SUMMARY') + ' line.'))
    s.append(R.architecture())
    s.append(P('Figure 1 - Processes (blue), threads and data structures (orange).', cap))
    s.append(R.table([['Command-line argument', 'Meaning', 'Range'],
                      ['SERVERS', 'number of generator processes', '1-10'], ['WORKERS', 'number of processing threads', '1-64'],
                      ['CAPACITY', 'shared capacity of the two queue lanes (records)', '1-1 000 000'],
                      ['RECORDS_PER_SERVER', 'records each generator sends', '0-10 000 000'],
                      ['DELAY_US', 'pause between records in each generator (0 = as fast as possible)', '0-1 000 000'],
                      ['SEED', 'random seed of the generator', '0-2147483647'], ['WORK_US', 'artificial processing delay per record (tests only)', '0-100 000']],
                     [42 * mm, 100 * mm, 32 * mm]))
    s.append(Spacer(1, 4))
    s.append(P('The output contract (never change it):', h3))
    s.append(code('READY                                  (stderr, after a successful startup)\n'
                  'ALERT server=3 rule=ERROR time_ns=12000000000     (printed only by the alert process)\n'
                  'SERVER 1 total=.. errors=.. warns=.. error_alerts=.. error_suppressed=.. login_alerts=.. login_suppressed=..   (x10)\n'
                  'SUMMARY accepted=.. processed=.. peak=.. interrupted=0|1 failed=0|1 seconds=.. cpu_seconds=.. rss_kb=..'))
    s.append(P('Correctness conditions from the handout: on a normal run ' + C('accepted == processed == SERVERS x RECORDS') + ', '
               + C('peak &lt;= CAPACITY') + ', ' + C('failed=0') + '. On a requested stop (SIGINT/SIGTERM): ' + C('interrupted=1') + ', '
               + C('failed=0') + ', ' + C('accepted == processed') + ', exit code 0, stop within ~5 s, no child process left.'))
    s.append(P('Files', h3))
    s.append(R.table([['File', 'Who wrote it', 'Role'],
                      ['src/student.c', 'us (19 marked regions)', 'everything in chapters 3-5'],
                      ['src/lab.h', 'given, fixed', 'structs (Record, Queue, Rule, Stats, Engine, Alert, Audit, Children) and prototypes'],
                      ['src/provided.c', 'given', 'TCP listener and reader threads, line parsing, monotonic_ns, sleep_us, print_summary'],
                      ['src/generator.c, src/main.c', 'given', 'bin/loggen (xorshift log generator) and argument checking'],
                      ['tests/unit.c', 'given', 'public priority test (make test)'],
                      ['tests/extra.c, tests/integration.py', 'us', '268 unit checks, 15 end-to-end scenarios (make check)'],
                      ['Makefile', 'given + our targets', 'check, integration, tsan, asan added; existing targets unchanged']],
                     [50 * mm, 38 * mm, 86 * mm]))

    # ------------------------------------------------------------ chapter 2
    s.append(PageBreak())
    s.append(P('2. OS ideas you must be able to explain', h1))
    concepts = [
        ('Process vs. thread', 'A <b>process</b> has its own address space, file-descriptor table and signal dispositions. '
         '<b>Threads</b> of one process share memory and file descriptors, so they need locks for shared data. Here: generators and '
         'the alert process are processes; reader threads, workers and the coordinator are threads of the collector.'),
        ('fork, exec, waitpid, zombies', C('fork()') + ' copies the calling process; it returns 0 in the child and the child PID in the '
         'parent. ' + C('execl()') + ' replaces the program of the current process (it only returns on error). ' + C('waitpid()') + ' '
         'collects the exit status of a child; until then a finished child stays a <b>zombie</b>. ' + C('WNOHANG') + ' makes '
         + C('waitpid') + ' return immediately (0 if the child is still running). ' + C('WIFEXITED/WEXITSTATUS/WIFSIGNALED') + ' decode the status.'),
        ('Mutex', 'A ' + C('pthread_mutex_t') + ' gives mutual exclusion: only one thread at a time runs the code between lock and unlock '
         '(the <b>critical section</b>). Without it, two threads doing ' + C('count++') + ' can lose an update (read-modify-write race).'),
        ('Condition variable', C('pthread_cond_wait(&amp;c, &amp;m)') + ' atomically unlocks the mutex and sleeps; when woken it locks the '
         'mutex again before returning. It must be called in a <b>while</b> loop that re-tests the condition, because (1) wake-ups can be '
         'spurious and (2) another thread may take the slot between the signal and our wake-up. ' + C('signal') + ' wakes one waiter, '
         + C('broadcast') + ' wakes all. This is how we wait without busy waiting (no CPU used while waiting).'),
        ('Bounded buffer (producer-consumer)', 'Producers wait while the buffer is full (' + C('not_full') + '), consumers wait while it '
         'is empty (' + C('not_empty') + '). The bound gives <b>back-pressure</b>: fast producers are slowed down instead of using '
         'unlimited memory. Our queue is a bounded buffer with two lanes.'),
        ('Starvation and fairness', 'Starvation = a request can wait forever although the system keeps working. A pure priority queue '
         'starves low-priority records if high-priority ones keep arriving. Our 3:1 rule bounds the wait (chapter 3).'),
        ('Deadlock', 'Needs four conditions together: mutual exclusion, hold-and-wait, no preemption and circular wait. We break '
         '<i>hold-and-wait/circular wait</i>: a thread never holds two of our locks at once, and nobody blocks on I/O while holding one.'),
        ('Fine-grained locking', 'One lock per server instead of one global engine lock: records of different servers are processed in '
         'parallel; only records of the same server are serialized. Cost: more locks; benefit: less contention.'),
        ('Pipe, EOF, PIPE_BUF', 'A pipe is a one-way kernel byte buffer with a read end and a write end. ' + C('read()') + ' returns 0 '
         '(EOF) only when <b>every</b> copy of the write end is closed - so all unused copies must be closed. A pipe is a byte stream: '
         'one ' + C('write') + ' may arrive in several ' + C('read') + 's (short reads). POSIX guarantees that a write of at most '
         + C('PIPE_BUF') + ' bytes (at least 512, 4096 on Linux) to a blocking pipe is <b>atomic</b>: it is never interleaved with '
         'writes of other threads or processes.'),
        ('SIGPIPE and EPIPE', 'Writing to a pipe with no reader sends SIGPIPE, which kills the process by default. We ignore SIGPIPE, so '
         'the write fails with errno ' + C('EPIPE') + ' instead and we can report the failure and shut down cleanly.'),
        ('FD_CLOEXEC', 'A descriptor with this flag is closed automatically by ' + C('exec') + '. Without it, every generator would keep '
         'a copy of the pipe write end and of the listener socket; the alert process would then never see EOF.'),
        ('Signals, masks, sigtimedwait', 'A signal handler runs at an arbitrary moment and may only call async-signal-safe functions '
         '(no ' + C('pthread_mutex_lock') + ', no ' + C('printf') + ', no ' + C('pthread_join') + '). Instead we <b>block</b> SIGINT and '
         'SIGTERM with ' + C('pthread_sigmask') + ' before creating threads (all threads inherit the mask), and the coordinator takes them '
         'synchronously with ' + C('sigtimedwait') + ', like reading a message. EINTR: a blocking call interrupted by a signal returns -1 '
         'with errno EINTR and must be retried.'),
        ('Monotonic clock and CPU time', C('CLOCK_MONOTONIC') + ' never jumps backwards (wall-clock time can, e.g. NTP). Durations and '
         'alert windows use it. ' + C('getrusage(RUSAGE_SELF)') + ' gives the CPU time of our process (user + system, all threads, not '
         'children) and ' + C('ru_maxrss') + ' the peak resident memory in KB on Linux.'),
    ]
    for t, d in concepts:
        s.append(KeepTogether([P(t, h3), P(d)]))

    # ------------------------------------------------------------ chapter 3
    s.append(PageBreak())
    s.append(P('3. Part A - queue, workers and engine', h1))
    s += owner_bar('A')
    s.append(P('3.1 The data structure', h2))
    s.append(code('typedef struct {\n    Record *items[2];   /* 0 = normal, 1 = high; shared logical capacity */\n'
                  '    size_t capacity, head[2], lane_count[2], count, peak;\n    unsigned high_streak;\n'
                  '    uint64_t accepted; int closed;\n    pthread_mutex_t lock; pthread_cond_t not_empty, not_full;\n} Queue;'))
    s += B(['Two <b>circular arrays</b>, one per lane, each with ' + C('capacity') + ' slots. Lane 1 = ERROR and WARN, lane 0 = everything else.',
            C('head[l]') + ' is the index of the oldest record in lane l, ' + C('lane_count[l]') + ' how many are in it. The next free slot is '
            + C('(head[l] + lane_count[l]) % capacity') + ' (wrap-around).',
            C('count = lane_count[0] + lane_count[1]') + ' is compared with ' + C('capacity') + ': the capacity is shared, so one lane may '
            'hold all of it, and the total can never be larger. Two arrays of CAPACITY slots are allowed by the handout.',
            C('accepted') + ' counts successful pushes, ' + C('peak') + ' the largest ' + C('count') + ' ever seen. ' + C('closed') + ' is set by '
            + C('queue_close') + '. All of these are protected by ' + C('lock') + '.'])
    s.append(P('3.2 queue_init', h2)); s.append(fn('queue_init'))
    s += B(['Rejects capacity 0. Allocates both arrays, then the mutex and the two condition variables.',
            '<b>Unwinding</b>: if step k fails, steps 1..k-1 are undone in reverse order with ' + C('goto') + ' labels, so there is no leak '
            'and no half-initialized queue. Returns 0 on success, -1 on failure.'])
    s.append(P('3.3 queue_push', h2)); s.append(fn('queue_push'))
    s += B(['The lane is chosen from the severity with exact, case-sensitive ' + C('strcmp') + ' ("error" is normal).',
            '<b>while</b> full and not closed: wait on ' + C('not_full') + '. After waking we re-check (spurious wake-up, or another producer '
            'took the slot).',
            'If the queue is closed: return 0 (rejected). Otherwise <b>copy</b> the record into the slot (' + C('*r') + ' belongs to the reader '
            'thread and is overwritten by the next line), update the counters under the lock, wake one consumer.'])
    s += callout('exam', 'Why copy the record instead of storing the pointer? - The reader passes a pointer to a local variable that is '
                 'reused for the next line; storing the pointer would make the worker read changed or invalid data.')
    s.append(P('3.4 queue_pop and the 3:1 policy', h2)); s.append(fn('queue_pop'))
    s += B(['<b>while</b> empty and not closed: wait on ' + C('not_empty') + '. If still empty, the queue is closed <i>and</i> drained: return 0. '
            'A closed queue still gives out the records it holds - nothing accepted is lost.',
            'Both lanes non-empty: take high while ' + C('high_streak &lt; 3') + ' (HIGH_BURST), otherwise take one normal record and reset '
            'the streak.',
            'Only one lane non-empty: take from it and reset the streak to 0 (the handout says so).',
            'Remove from the head (FIFO inside a lane), wake one producer.'])
    s.append(R.table([['Step', 'normal lane', 'high lane', 'streak before', 'popped'],
                      ['1', 'A', 'B C D E', '0', 'B (high, streak 1)'], ['2', 'A', 'C D E', '1', 'C (high, streak 2)'],
                      ['3', 'A', 'D E', '2', 'D (high, streak 3)'], ['4', 'A', 'E', '3', 'A (normal, streak 0)'],
                      ['5', '-', 'E', '0', 'E (only high has data, streak 0)']], [14 * mm, 28 * mm, 30 * mm, 30 * mm, 72 * mm]))
    s.append(P('Handout example: result B, C, D, A, E - exactly what ' + C('tests/unit.c') + ' checks.', cap))
    s += callout('why', '<b>No starvation:</b> while the normal lane is not empty, at least one of every 4 pops is a normal record. A '
                 'normal record with k records ahead of it in its lane is taken after at most 4(k+1) pops, however many ERROR/WARN records '
                 'arrive. High records are never starved either: they get 3 of every 4 pops.')
    s.append(P('3.5 queue_close and queue_destroy', h2)); s.append(fn('queue_close')); s.append(fn('queue_destroy'))
    s += B([C('queue_close') + ' uses <b>broadcast</b> on both conditions: every waiting producer returns 0, every waiting consumer drains '
            'and then returns 0. With ' + C('signal') + ' only one thread would wake and the others could sleep forever.',
            C('queue_destroy') + ' is only called after all threads that use the queue are joined; destroying a mutex or condition that '
            'someone still waits on is undefined behaviour.'])
    s.append(P('3.6 worker', h2)); s.append(fn('worker'))
    s += B(['Loops until ' + C('queue_pop') + ' returns 0 (closed and empty). The optional ' + C('sleep_us(WORK_US)') + ' is done '
            '<b>outside</b> the queue lock, so a slow worker does not block the queue.',
            'The ' + C('WorkerArgs') + ' struct lives in ' + C('run_project') + ' until all workers are joined, so the pointer stays valid.'])
    s.append(P('3.7 Engine: engine_init and engine_destroy', h2)); s.append(fn('engine_init')); s.append(fn('engine_destroy'))
    s += B(['Zeroes all statistics, installs the clock (' + C('NULL') + ' = ' + C('monotonic_ns') + '; tests inject a fake clock), and '
            'initializes one mutex per server, undoing the ones already made if one fails. ' + C('audit') + ' starts as NULL (direct '
            'printing in stand-alone tests); ' + C('run_project') + ' sets it.'])
    s.append(P('3.8 rule_update - window and cooldown', h2)); s.append(fn('rule_update'))
    s.append(code('typedef struct { int64_t recent[5], last_alert; unsigned count; int has_alert; uint64_t alerts, suppressed; } Rule;'))
    s += B([C('k') + ' is the threshold: 5 for the ERROR rule, 3 for the LOGIN rule. ' + C('recent[0..k-1]') + ' holds the times of the '
            'last k matches, oldest first; ' + C('count') + ' how many are stored (at most k). Memory is O(threshold), as required.',
            'When full, ' + C('memmove') + ' drops the oldest and the new time goes at the end.',
            'Threshold reached &lt;=&gt; there are k matches and the oldest of them is <b>strictly greater</b> than t-10 s, i.e. all k are in '
            'the window (t-10 s, t]. A match exactly 10 s old is <b>outside</b>.',
            'Cooldown: if an alert exists and t - last_alert &lt; 60 s, only ' + C('suppressed++') + ' and return 0. ' + C('last_alert') + ' is '
            '<b>not</b> updated, so suppression never extends the cooldown. At exactly 60 s a new alert is allowed.',
            'Otherwise: new alert, ' + C('last_alert = t') + ', ' + C('alerts++') + ', return 1.'])
    s.append(R.table([['time (s)', 'event', 'recent[] after', 'result'],
                      ['0,1,2,3', 'ERROR', '0 1 2 3', 'count &lt; 5: nothing'], ['4', 'ERROR', '0 1 2 3 4', 'oldest 0 &gt; 4-10: <b>ALERT</b> (last_alert=4)'],
                      ['5', 'ERROR', '1 2 3 4 5', 'threshold met, 5-4 &lt; 60: suppressed=1'],
                      ['60..63, 64-1ns', 'ERROR', '...', 'threshold met, &lt; 60 s after 4: suppressed'],
                      ['64', 'ERROR', '60 61 62 63 64', '64-4 = 60, not &lt; 60: <b>new ALERT</b>']], [26 * mm, 18 * mm, 40 * mm, 90 * mm]))
    s.append(P('These exact cases are in ' + C('test_error_rule_and_cooldown') + ' and ' + C('test_window_edge') + ' (tests/extra.c).', cap))
    s.append(P('3.9 engine_process', h2)); s.append(fn('engine_process'))
    s += B(['Exact matching: ERROR rule = severity "ERROR"; LOGIN rule = severity "WARN" <b>and</b> service "auth" <b>and</b> message '
            '"Login failed". Counters: ' + C('total') + ' always, ' + C('errors') + ' for ERROR, ' + C('warns') + ' for WARN.',
            'Locks only ' + C('lock[server-1]') + '. The clock is read <b>under that lock</b>, so for one server the times seen by '
            + C('rule_update') + ' are in the same order as the updates (two workers cannot evaluate the same server with swapped times).',
            'The alert is sent <b>after unlocking</b>: writing to a pipe can block; blocking while holding a server lock would stop every '
            'other worker that needs that server.'])
    s += callout('warn', 'The order in which records finish processing is not the order in which they left the queue: two workers can '
                 'finish in any order. The handout allows this; the counters are still exact because each update is under the lock.')

    # ------------------------------------------------------------ chapter 4
    s.append(PageBreak())
    s.append(P('4. Part B - alert process, pipe and generator children', h1))
    s += owner_bar('B')
    s.append(code('typedef struct { int server, rule; int64_t time_ns; } Alert;      /* 4 + 4 + 8 = 16 bytes, no padding */\n'
                  'typedef struct { int fd; pid_t pid; atomic_int failed; } Audit;   /* write end, alert-process PID, failure flag */\n'
                  'typedef struct { pid_t pid[MAX_SERVERS]; int n; int failed; } Children;'))
    s.append(P('4.1 audit_start', h2)); s.append(fn('audit_start'))
    s += B(['Sets safe values first (' + C('fd=-1, pid=-1, failed=0') + ') so a later ' + C('audit_finish') + ' is always safe.',
            C('pipe(p)') + ': ' + C('p[0]') + ' read end, ' + C('p[1]') + ' write end. Both get ' + C('FD_CLOEXEC') + ' so generators do '
            'not inherit them after ' + C('exec') + '.',
            C('fflush') + ' before ' + C('fork') + ': otherwise text still in the stdio buffer would be printed twice (once by each process).',
            '<b>Child</b>: closes the write end (or it would never see EOF), runs the read loop, exits with ' + C('_exit') + ' (does not run '
            'the parent\'s atexit handlers or flush its buffers again). It keeps SIGINT/SIGTERM blocked (inherited), so Ctrl+C on the '
            'process group does not kill it before it has printed the queued alerts.',
            '<b>Parent</b>: closes the read end, keeps the write end in ' + C('a->fd') + '.',
            'Called before the listener and before any thread exists: the child gets no copy of the socket and ' + C('fork') + ' in a '
            'single-threaded process is safe.'])
    s.append(P('4.2 audit_send', h2)); s.append(fn('audit_send'))
    s += B(['One ' + C('write') + ' of the whole 16-byte struct. Because 16 &lt;= PIPE_BUF and the pipe is blocking, the write is atomic: '
            'events of different workers never mix, with no lock. ' + C('_Static_assert') + ' in the code checks the size at compile time.',
            'EINTR: retry. Any other error (EPIPE because the reader died - SIGPIPE is ignored) or a short write: set '
            + C('failed') + ' with an atomic store (several workers may set it, the coordinator reads it) and return -1.'])
    s.append(P('4.3 audit_read_loop', h2)); s.append(fn('audit_read_loop'))
    s += B(['Reads into the struct at offset ' + C('got') + ' until 16 bytes are there: works with any split, e.g. 1 byte at a time or '
            '5 + 11 (tested). EINTR is retried.',
            'EOF (' + C('read') + ' returns 0): success only if no partial event is pending and nothing invalid was seen.',
            'Validates server 1-10, rule 0/1, time &gt;= 0; invalid events are not printed and make the result non-zero, but the loop '
            'continues so writers do not get EPIPE.',
            'Prints exactly one line per event and flushes, so the line appears immediately and is not lost if the process ends.'])
    s.append(P('4.4 audit_finish', h2)); s.append(fn('audit_finish'))
    s += B(['Called only after <b>all workers are joined</b> - no thread can still write. Closing the write end gives the child EOF after '
            'it has read everything in the pipe, so every alert is printed before we wait.',
            C('waitpid') + ' (retry on EINTR) reaps the child - no zombie. Failure if ' + C('failed') + ' was set, the child exited with '
            'a non-zero status or was killed.'])
    s.append(P('4.5 children_spawn', h2)); s.append(fn('children_spawn'))
    s += B(['Converts the arguments to strings once, then for each server ' + C('fork') + 's. In the child: SIGINT/SIGTERM/SIGPIPE back '
            'to default and an empty signal mask, then ' + C('execl("./bin/loggen", "loggen", PORT, ID, RECORDS, DELAY, SEED)') + '. '
            'Without unblocking, the generators would ignore our SIGTERM (blocked signals stay blocked across exec).',
            'If ' + C('exec') + ' fails the child calls ' + C('_exit(127)') + ' - the parent will see a failure status.',
            'If ' + C('fork') + ' fails the PIDs already created are kept in ' + C('c-&gt;pid') + ' / ' + C('c-&gt;n') + ', so the caller can '
            'still stop and reap them (partial failure).'])
    s += callout('why', '<b>PID encoding</b> (our design choice, the struct is fixed): ' + C('pid[i] &gt; 0') + ' running and unreaped; '
                 + C('pid[i] &lt; 0') + ' we sent SIGTERM (shutdown requested, so its exit status is not a failure - a generator whose socket '
                 'we shut down exits with status 1, which is expected); ' + C('pid[i] == 0') + ' already reaped.')
    s.append(P('4.6 children_poll, children_stop, children_join', h2))
    s.append(fn('children_poll')); s.append(fn('children_stop')); s.append(fn('children_join'))
    s += B([C('children_poll') + ': ' + C('WNOHANG') + ', never blocks; called every 20 ms by the coordinator, so a generator that crashes '
            'is noticed quickly (for example, missing ' + C('bin/loggen') + ' -&gt; exit 127 -&gt; ' + C('failed=1') + ').',
            C('children_stop') + ': SIGTERM only to children that are not reaped yet (a reaped PID may already belong to another process!).',
            C('children_join') + ': blocking ' + C('waitpid') + ' for every child that is left - after it, no zombies.'])

    # ------------------------------------------------------------ chapter 5
    s.append(PageBreak())
    s.append(P('5. Part B - run_project: startup, monitoring, shutdown', h1))
    s += owner_bar('B')
    s.append(fn('run_project'))
    s.append(P('5.1 Startup order and the reason for each step', h2))
    s.append(R.table([['#', 'Step', 'Why here'],
                      ['1', 'Block SIGINT/SIGTERM, ignore SIGPIPE', 'Before any fork/thread, so every thread and the alert process inherit the mask; no handler needed'],
                      ['2', 'queue_init, engine_init', 'Data structures must exist before anyone uses them'],
                      ['3', 'audit_start', 'Fork while single-threaded and before the listener exists, so the alert process holds no socket'],
                      ['4', 'input_open', 'Binds the listener and gives the port the generators need (listener is FD_CLOEXEC)'],
                      ['5', 'children_spawn', 'Still no threads (fork is simple); generators connect to the port'],
                      ['6', 'create WORKERS threads', 'Consumers must exist before records start arriving'],
                      ['7', 'input_start(in, on_record, &amp;q)', 'Starts the accept/reader threads; records now flow'],
                      ['8', 'print READY to stderr', 'Only after a fully successful startup']], [8 * mm, 52 * mm, 114 * mm]))
    s.append(P('5.2 Monitoring loop', h2))
    s.append(P('Every 20 ms: ' + C('sigtimedwait') + ' (returns the signal or times out); ' + C('children_poll') + '; check '
               + C('input_failed') + ', ' + C('ch.failed') + ', ' + C('audit.failed') + '; leave when ' + C('input_done') + ' (all '
               'connections finished = normal end). Before declaring a failure, a zero-timeout ' + C('sigtimedwait') + ' checks whether a '
               'stop signal is already pending (the bug fix in 5.4).'))
    s.append(P('5.3 Shutdown order (learn this by heart)', h2))
    s.append(R.table([['#', 'Step', 'What goes wrong in another order'],
                      ['1', 'stop request or failure: children_stop + stop_input', 'normal end: nothing to stop, input_done is already 1'],
                      ['2', 'join_input (workers still alive)', 'If we closed the queue or joined workers first, a reader blocked in queue_push on a full queue would never wake up: deadlock'],
                      ['3', 'queue_close, then join all workers', 'Workers drain everything accepted, so accepted == processed; closing before step 2 would reject records that readers already took'],
                      ['4', 'children_join, then audit_finish', 'audit_finish before the workers are joined: a worker could write to a closed pipe (lost alert, EPIPE)'],
                      ['5', 'print_summary, input_free, engine_destroy, queue_destroy', 'print_summary reads the queue and engine, so they are destroyed last; input_free is only safe after join_input']],
                     [8 * mm, 62 * mm, 104 * mm]))
    s.append(P('Exit code: 0 for a normal end or a requested stop, 1 for any startup or runtime failure (the summary still shows '
               + C('failed=1') + '). Partial startup failure: flags (' + C('q_ok, e_ok, audit_ok, spawned, nthreads, input_started') + ') '
               'record what exists, and the same cleanup path undoes only that.'))
    s.append(P('5.4 The bug we found and fixed', h2))
    s.append(P('With Ctrl+C in a terminal, SIGINT goes to the whole <b>process group</b>: the generators die at the same moment as the '
               'collector receives its signal. Sometimes the coordinator ran ' + C('children_poll') + ' (child killed by a signal) or saw '
               + C('input_failed') + ' (generator killed in the middle of a line) <i>before</i> it took the pending SIGINT, and it reported '
               + C('failed=1') + ' with exit code 1 for a requested stop. Fix: before declaring a failure, check for a pending stop signal '
               'with a zero timeout; after a requested stop, child statuses and partial lines are not failures. Verified with 40 Ctrl+C '
               'runs at random times: all ' + C('interrupted=1 failed=0') + ', exit 0.'))

    # ------------------------------------------------------------ chapter 6
    s.append(PageBreak())
    s.append(P('6. Tests and the live demo', h1))
    s.append(P('6.1 Commands to type in the defense (inside Docker, WSL or Linux, in phase2-log-collector/)', h2))
    s.append(code('make clean && make && make test        # builds; "Public priority and fairness test passed."\n'
                  './bin/collector 1 1 2 20 0 123 0       # accepted=20 processed=20 peak<=2 failed=0\n'
                  './bin/collector 10 4 2 100 0 123 0     # 1000 records, every SERVER total=100\n'
                  './bin/collector 10 4 1 2000 0 123 0    # capacity 1: peak=1, 20000 processed\n'
                  '\n# requested stop (handout command):\n'
                  './bin/collector 4 1 2 100000 0 123 20000 &\npid=$!; sleep 1; kill -TERM "$pid"; wait "$pid"; echo $?\n'
                  '#  -> SUMMARY ... interrupted=1 failed=0, accepted == processed, echo prints 0\n'
                  'pgrep loggen                           # prints nothing: no child left\n'
                  '\n# Ctrl+C: run ./bin/collector 10 2 4 100000 1000 7 0 and press Ctrl+C -> interrupted=1 failed=0\n'
                  'make check                             # 268 unit checks + 15 end-to-end scenarios\n'
                  'python3 benchmark.py > results.csv     # 4 configurations x 3 trials'))
    s += callout('demo', 'Check before the defense that ' + C('make check') + ' passes on the machine you will use. If you change '
                 'machines, run ' + C('make clean') + ' first. Keep a terminal open in the project folder.')
    s.append(P('6.2 What our tests check', h2))
    s.append(R.table([['Test (tests/extra.c)', 'Owner', 'What it proves'],
                      ['test_priority_pattern', 'A', '3:1 pattern, FIFO per lane, streak reset when one lane is empty, "error" is normal'],
                      ['test_shared_capacity', 'A', 'one lane may use all of CAPACITY; wrap-around; peak and accepted'],
                      ['test_blocking_and_close', 'A', 'full queue blocks a producer, pop wakes it; close wakes producers (0) and consumers (0) and still drains'],
                      ['test_contention', 'A', '8 producers x 8 consumers, capacity 1/8/64: each of 160 000 records exactly once; FIFO per producer'],
                      ['test_error_rule_and_cooldown', 'A', 'alert at 4 s, suppressed at 5 s, still suppressed at 60 s - 1 ns, new alert at exactly 60 s'],
                      ['test_window_edge', 'A', 'a match exactly 10 s old is outside the window (ERROR and LOGIN)'],
                      ['test_rule_matching', 'A', 'only exact WARN/auth/"Login failed" counts; servers independent'],
                      ['test_engine_concurrency', 'A', '8 threads x 50 000 records: exact counters with per-server locks'],
                      ['test_audit_concurrent', 'B', '8 threads x 500 alerts through the pipe: 4000 intact lines'],
                      ['test_audit_fragmented', 'B', 'an event written 1 byte at a time, another as 5 + 11 bytes'],
                      ['test_audit_truncated_invalid', 'B', 'half an event at EOF and invalid events -&gt; audit_finish fails, nothing invalid printed'],
                      ['test_audit_epipe', 'B', 'reader killed: audit_send returns an error, failed=1, no crash (SIGPIPE ignored)'],
                      ['test_children_normal/stop/failure', 'B', 'normal exit, SIGTERM stop (not a failure), failing generators (failure kept), no zombies']],
                     [52 * mm, 12 * mm, 110 * mm]))
    s.append(P(C('tests/integration.py') + ' (owner B) runs the real program: counts per server equal to a Python copy of the generator\'s '
               'xorshift sequence, one ALERT line per alert counter, capacity 1, 0 records, 64 workers, 500 000 records, SIGTERM, '
               'process-group SIGINT, SIGTERM 50 ms after start, and a missing generator binary. ' + C('make tsan') + ' / '
               + C('make asan') + ' and valgrind found no races, memory errors or leaks (logs in ' + C('project-docs/test_logs') + ').'))

    # ------------------------------------------------------------ chapter 7
    s.append(P('7. Performance - how to explain the numbers', h1))
    s += owner_bar('A')
    s.append(R.table([['servers', 'workers', 'median time', 'throughput', 'CPU %'],
                      *[[n, w, '%.3f s' % med[(n, w)][0], '%.0fk rec/s' % (med[(n, w)][1] / 1e3), '%.0f' % med[(n, w)][2]] for n in (1, 10) for w in (1, 4)]],
                     [24 * mm, 24 * mm, 34 * mm, 40 * mm, 24 * mm]))
    s.append(Spacer(1, 3))
    s += B(['Speedup S4 = T1 / T4 (median times). 10 servers: <b>%.2f</b>. 1 server: <b>%.2f</b> (a slowdown).' % (med[(10, 1)][0] / med[(10, 4)][0], med[(1, 1)][0] / med[(1, 4)][0]),
            '<b>10 servers:</b> with 1 worker the queue is always full (peak = 256): the worker is the bottleneck. With 4 workers, records '
            'of different servers use different locks and run in parallel on the 4 cores.',
            '<b>1 server:</b> there is only one TCP connection, so one reader thread produces all records - one worker already keeps up. '
            'Extra workers all fight for the <i>same</i> queue lock and the <i>same</i> server lock (every record is server 1): the '
            'threads sleep and wake in the kernel (futex) and move between cores, which costs more than the work itself.',
            'More workers than cores (8 on 4 vCPUs) helps little: the cores are shared with readers, 10 generator processes and the alert process.',
            'Capacity 1: every push and pop needs a wake-up, so even 8 workers give ~44k rec/s; capacity 256 absorbs bursts (~590k rec/s).',
            'CPU % above 100 means several cores; it is the collector only (getrusage(RUSAGE_SELF)), not the generators. Peak RSS ~15 MB, '
            'does not grow with the number of records (bounded queue).'])
    s += callout('say', '"Speed-up was not required; the handout asks for a correct analysis. Our design rule - one lock per server - '
                 'gives parallelism only across servers, and the measurements show exactly that."')

    # ------------------------------------------------------------ chapter 8
    s.append(PageBreak())
    s.append(P('8. Small changes you may be asked to make', h1))
    s.append(P('The handout says each member may have to make a small change during the defense. After each change: '
               + C('make && make test') + ' (and ' + C('./bin/extra') + '); undo with ' + C('git checkout src/student.c') + '.'))
    changes_a = [
        ('Allow 2 high records in a row instead of 3', 'In ' + C('queue_pop') + ' replace ' + C('HIGH_BURST') + ' by ' + C('2') + ' (do not edit lab.h). '
         'The public test then fails, because the expected order becomes B, C, A, D, E - explain that this is expected.'),
        ('Only ERROR is high priority (WARN normal)', 'In ' + C('queue_push') + ': ' + C('int lane = !strcmp(r-&gt;severity,"ERROR");') + '.'),
        ('Change the ERROR threshold to 4 or the window to 5 s', 'In ' + C('engine_process') + ' call ' + C('rule_update(&amp;s-&gt;rules[0],4,t)')
         + '; for the window change ' + C('10*NS') + ' to ' + C('5*NS') + ' in ' + C('rule_update') + '. Threshold must stay &lt;= 5 (size of recent[]).'),
        ('Make the window closed at both ends [t-10, t]', 'In ' + C('rule_update') + ' change ' + C('r-&gt;recent[0] &lt;= t-10*NS') + ' to '
         + C('&lt; t-10*NS') + '. test_window_edge then fails - that is the point of that test.'),
        ('Count INFO records per server', 'Not possible without changing Stats in lab.h (fixed). Explain: you would add a field under the same server lock.'),
    ]
    changes_b = [
        ('Send SIGKILL after a timeout if a generator ignores SIGTERM', 'In ' + C('children_join') + ' use ' + C('WNOHANG') + ' in a loop for ~2 s, then '
         + C('kill(pid, SIGKILL)') + ' and a blocking ' + C('waitpid') + '.'),
        ('Print a message when a generator fails', 'In ' + C('children_poll') + ', where ' + C('c-&gt;failed=1') + ' is set, add '
         + C('fprintf(stderr,"generator %d failed\\n", i+1);') + ' (stderr, so the output contract is unchanged).'),
        ('Faster reaction to a stop signal', 'In ' + C('run_project') + ' change the ' + C('sigtimedwait') + ' timeout from 20 ms to 5 ms (more '
         'wake-ups, same correctness).'),
        ('Show what happens without FD_CLOEXEC', 'Remove the ' + C('fcntl') + ' for ' + C('p[1]') + ' in ' + C('audit_start') + ': generators '
         'inherit the write end - explain that the alert process could only see EOF after all generators exit.'),
        ('Show why the alert child keeps signals blocked', 'In the child branch of ' + C('audit_start') + ' unblock SIGINT; with Ctrl+C on the '
         'group the alert process dies, alerts are lost and ' + C('audit_finish') + ' fails (failed=1).'),
    ]
    s.append(P('Mohammad Sadra (Part A)', h2))
    for t, d in changes_a: s.append(KeepTogether([P('<b>' + t + '.</b> ' + d)]))
    s.append(P('Sana (Part B)', h2))
    for t, d in changes_b: s.append(KeepTogether([P('<b>' + t + '.</b> ' + d)]))

    # ------------------------------------------------------------ chapter 9
    s.append(P('9. Questions and answers', h1))
    s.append(P('9.1 Part A - Mohammad Sadra', h2))
    s += qa([
        ('Why a while loop around pthread_cond_wait and not an if?', 'Wake-ups can be spurious, and with several producers/consumers another '
         'thread may take the slot or record between the signal and our return from wait. The while loop re-checks the condition with the lock held.'),
        ('Why does pthread_cond_wait take the mutex?', 'It releases the mutex and goes to sleep atomically, so a signal sent between our '
         'check and our sleep cannot be lost; when it returns we hold the mutex again.'),
        ('signal or broadcast?', 'Push/pop change the state by one slot, so waking one waiter is enough (signal). Close changes the state '
         'for everyone, so it must wake all (broadcast).'),
        ('Why is the capacity shared and not 128 + 128?', 'The handout requires one logical capacity; per-lane reservation would waste space '
         'and refuse records while the other lane is empty. We compare the total count with CAPACITY.'),
        ('Prove that normal records cannot starve.', 'While the normal lane is non-empty, after at most 3 high pops the next pop is normal. '
         'So a normal record with k records ahead of it waits at most 4(k+1) pops.'),
        ('Why reset the streak when only one lane has data?', 'The handout requires it; the streak measures consecutive high pops <i>while '
         'normal records were waiting</i>. Without the reset, a normal record arriving after a long high-only phase would be served too early.'),
        ('What happens to records in the queue on a stop?', 'They are processed: close only rejects new pushes; workers drain until empty. '
         'So accepted == processed.'),
        ('Why one lock per server and not one for the engine?', 'The handout forbids a global engine lock; with per-server locks different '
         'servers are processed in parallel. Stats of one server are only touched under its lock.'),
        ('Why read the clock under the server lock?', 'So that for a given server, the time values passed to rule_update are non-decreasing '
         'in the order of updates. If two workers read the time first and locked later, they could update the window with times in the wrong order.'),
        ('Why send the alert after unlocking?', 'write() to a pipe can block if the pipe is full. Holding a server lock while blocked would '
         'stall every worker that needs that server, and mixing locks with I/O risks deadlock.'),
        ('Is (t-10, t] open or closed at t-10?', 'Open: a match exactly 10 s old does not count. Code: recent[0] &gt; t - 10 s.'),
        ('Does a suppressed match extend the cooldown?', 'No, last_alert changes only on a new alert. At exactly 60 s after the alert a new alert is allowed.'),
        ('How much memory do the rules use?', 'Constant: the last k timestamps (5 or 3) per server per rule.'),
        ('Why is the speedup with 1 server below 1?', 'Single reader is the bottleneck; the extra workers only add contention on the same '
         'queue lock and server lock (kernel futex sleeps/wake-ups).'),
        ('Can a record be processed twice?', 'No: pop removes it under the lock and copies it to the worker\'s local variable; only that worker processes it.'),
    ])
    s.append(P('9.2 Part B - Sana', h2))
    s += qa([
        ('Why a separate alert process and not a thread?', 'The handout requires practising IPC with pipes; a process also isolates output: '
         'if it crashes, the collector detects EPIPE / a bad exit status and reports a failure instead of crashing.'),
        ('Why fork the alert process before threads and the listener?', 'fork in a multithreaded process copies only the calling thread '
         '(locks held by other threads stay locked forever in the child). Before the listener, the child also gets no copy of the socket.'),
        ('What is PIPE_BUF and why does it matter?', 'The largest write that POSIX guarantees to be atomic on a pipe (4096 on Linux). Our '
         'Alert is 16 bytes, so concurrent writes from many workers are never interleaved - no lock is needed.'),
        ('Why must the reader handle short reads if writes are atomic?', 'Atomic writing does not mean atomic reading: read may return fewer '
         'bytes than requested (e.g. a signal, or bytes still arriving). The loop keeps reading until 16 bytes are complete.'),
        ('When does the alert process exit?', 'When read returns 0 (EOF), which happens only after the last write end is closed - in '
         'audit_finish, after all workers are joined. That is why FD_CLOEXEC and closing the unused ends are essential.'),
        ('Why ignore SIGPIPE?', 'If the alert process dies, writing would kill the collector with SIGPIPE. Ignored, write returns EPIPE; we '
         'set failed and do a clean failure shutdown.'),
        ('Why is the alert process\' SIGINT blocked?', 'Ctrl+C reaches the whole process group. If the alert child died on it, alerts that '
         'are still in the pipe would be lost. It only exits on EOF.'),
        ('Why unblock signals in the generators before exec?', 'The signal mask survives exec. A generator with SIGTERM blocked could not be '
         'stopped by children_stop.'),
        ('What is a zombie and how do you avoid it?', 'A child that has exited but was not waited for. children_poll / children_join and '
         'audit_finish call waitpid for every child; the tests check waitpid(-1, WNOHANG) returns ECHILD.'),
        ('Why sigtimedwait and not a signal handler?', 'A handler may only call async-signal-safe functions; it cannot lock, join or print '
         'safely. With the signals blocked and taken by sigtimedwait in the main thread, the stop is handled in normal code. The timeout '
         'lets the same loop also poll children and input.'),
        ('Why join_input before queue_close?', 'Readers may be blocked in queue_push on a full queue; workers must keep consuming so those '
         'pushes complete, then the readers exit. Closing first would reject records that were already received.'),
        ('Why audit_finish only after all workers are joined?', 'A worker could still be sending an alert; closing the write end earlier '
         'would lose it or make the write fail with EBADF/EPIPE.'),
        ('What happens if bin/loggen is missing?', 'execl fails, the child exits 127, children_poll sees a non-zero status, the coordinator '
         'shuts down with failed=1 and exit code 1 within ~50 ms. No hang.'),
        ('What does the negative PID in Children mean?', 'We sent SIGTERM to that child (shutdown requested); its exit status is then not '
         'a failure. 0 means reaped, so it is never signalled again (its PID may be reused).'),
        ('Which bug did you find?', 'Ctrl+C on the group could be reported as failed=1 because children died before we took our own '
         'pending SIGINT; fixed by checking for a pending signal before declaring a failure (5.4).'),
    ])
    s.append(P('9.3 Either of you', h2))
    s += qa([
        ('What are the four deadlock conditions and which one do you break?', 'Mutual exclusion, hold-and-wait, no preemption, circular wait. '
         'No thread holds two of our locks at once and no lock is held during blocking I/O, so there is no hold-and-wait/circular wait.'),
        ('Is the processing order the same as the pop order?', 'Not necessarily; the handout allows it. Counters are still exact.'),
        ('What do seconds, cpu_seconds and rss_kb measure?', 'Wall time with CLOCK_MONOTONIC; collector CPU time (user + system, all threads) '
         'from getrusage(RUSAGE_SELF); collector peak resident memory in KB.'),
        ('How did you use AI?', 'As declared in the report: an AI assistant (Claude Code) drafted the code, tests and documents; we are each '
         'responsible for explaining and modifying our part. Answer honestly - it is required by the course.'),
    ])

    # ----------------------------------------------------------- chapter 10
    s.append(PageBreak())
    s.append(P('10. One-page summary', h1))
    s.append(R.table([['Topic', 'Remember'],
                      ['Data path', 'loggen (process) -&gt; TCP -&gt; reader thread -&gt; queue_push -&gt; queue -&gt; queue_pop -&gt; worker -&gt; engine_process -&gt; (pipe) -&gt; alert process prints ALERT'],
                      ['Queue', '2 circular lanes, shared CAPACITY via count; high = ERROR/WARN; mutex + not_full/not_empty in while loops; push copies; close = broadcast both'],
                      ['Policy', 'both lanes: up to 3 high, then 1 normal; one lane: take it, streak = 0; FIFO per lane; B, C, D, A, E'],
                      ['Engine', 'lock[server] only; clock under the lock; ERROR thr 5, LOGIN (WARN+auth+Login failed) thr 3; window (t-10 s, t]; cooldown 60 s, suppression does not extend it; send after unlock'],
                      ['Alert IPC', 'pipe + FD_CLOEXEC, fork before threads/listener; child keeps SIGINT/SIGTERM blocked, exits on EOF; 16-byte write &lt;= PIPE_BUF = atomic; read loop handles short reads; SIGPIPE ignored -&gt; EPIPE -&gt; failed'],
                      ['Children', 'fork + execl("./bin/loggen", PORT ID RECORDS DELAY SEED); reset/unblock signals before exec; poll = WNOHANG; stop = SIGTERM to unreaped; join = waitpid; pid&gt;0 running, &lt;0 stopped by us, 0 reaped'],
                      ['Startup', 'block signals -&gt; queue, engine -&gt; audit_start -&gt; input_open -&gt; children_spawn -&gt; workers -&gt; input_start -&gt; READY'],
                      ['Shutdown', 'stop children + stop_input -&gt; join_input -&gt; queue_close -&gt; join workers -&gt; children_join -&gt; audit_finish -&gt; print_summary -&gt; free'],
                      ['Results', '10 servers: S4 = %.2f; 1 server: S4 = %.2f (single reader + one lock); capacity 1 ~44k rec/s; RSS ~15 MB' % (med[(10, 1)][0] / med[(10, 4)][0], med[(1, 1)][0] / med[(1, 4)][0])],
                      ['Tests', 'public test, 268 unit checks, 15 end-to-end; TSan/ASan/valgrind clean; SIGTERM stops in ~0.1 s, no children left'],
                      ['Bug fixed', 'group Ctrl+C reported failed=1; fix: check pending stop signal before declaring failure']],
                     [24 * mm, 150 * mm], fs=8.6))

    def footer(canvas, doc):
        canvas.saveState(); canvas.setFont('Helvetica', 7.5); canvas.setFillColor(colors.grey)
        canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        canvas.drawString(18 * mm, 10 * mm, 'OS Final Project - Study Guide - Mohammad Pour (40331425), Abdali (40431501)')
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, 'Page %d' % doc.page); canvas.restoreState()
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
                            title='OS Final Project - Study Guide', author='Mohammad Pour, Abdali')
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print('wrote', OUT)

if __name__ == '__main__':
    main()
