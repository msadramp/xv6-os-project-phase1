# Multi-Server Log Collection and Parallel Processing System

Operating Systems course project (final project / Phase 2), Amirkabir University of Technology, Dr. Taheri Javan, Fall 1405.

**Team:** Mohammad Sadra Mohammad Pour — محمدصدرا محمدپور (40331425) · Sana Abdali — ثنا ابدالی (40431501)

| Member | Part to explain in the defense |
|---|---|
| Mohammad Sadra Mohammad Pour | **Part A, data path:** bounded priority queue, 3:1 anti-starvation policy, workers, rule engine (10 s window, 60 s cooldown, per-server locks), performance analysis |
| Sana Abdali | **Part B, processes and IPC:** alert process and pipe, generator children (`fork`/`exec`/`waitpid`), `run_project` signals, startup and shutdown order, tests and the Ctrl+C bug fix |

N generator **processes** send log records over localhost TCP to a central collector. The collector puts them in a **bounded two-lane priority queue**, a pool of **worker threads** updates per-server statistics and evaluates two alert rules, and every alert goes through an **anonymous pipe** to a separate **alert process**, the only process that prints `ALERT` lines. A coordinator handles SIGINT/SIGTERM synchronously and shuts everything down in a fixed order.

Only the 19 `STUDENT_BEGIN … STUDENT_END` regions of `src/student.c` were changed; `lab.h`, `main.c`, `provided.c`, `generator.c`, `unit.c` and the benchmark scripts are unchanged. The Makefile only gained new targets (`check`, `integration`, `tsan`, `asan`; the existing ones are untouched), and new test files were added under `tests/`.

## What was implemented (`src/student.c`)
| Part | Functions | Key points |
|---|---|---|
| Bounded queue | `queue_init/push/pop/close/destroy` | two circular FIFO lanes (ERROR/WARN = high) sharing one logical capacity; `pthread_mutex_t` + `not_full`/`not_empty` conditions in `while` loops; ≤ 3 high pops in a row while the normal lane is non-empty (no starvation); `accepted`/`peak` updated under the lock |
| Engine | `engine_init`, `rule_update`, `engine_process`, `engine_destroy` | one mutex per server (no global lock); clock read under the server lock; window `(t−10s, t]`, keeps only the last 5 / 3 times; 60 s cooldown per (server, rule), suppressed matches counted without extending it |
| Alert IPC | `audit_start`, `audit_read_loop`, `audit_send`, `audit_finish` | `pipe()` + `FD_CLOEXEC`, `fork` before any thread or listener; one `write()` per 16-byte `Alert` (≤ `PIPE_BUF`, so it is atomic); the reader rebuilds events after short reads/EINTR and rejects truncated or invalid ones; SIGPIPE is ignored, so a dead reader gives EPIPE and sets `failed` |
| Workers | `worker` | pop → optional `sleep_us(WORK_US)` outside every lock → `engine_process`, until the queue is closed and empty |
| Children | `children_spawn/poll/stop/join` | `fork` + `execl("./bin/loggen", PORT ID RECORDS DELAY SEED)`, signals restored/unblocked before `exec`; non-blocking `WNOHANG` polling; SIGTERM only to unreaped children; exit statuses after a requested stop are not failures |
| Coordinator | `run_project` | block SIGINT/SIGTERM first, monitor with `sigtimedwait`; fixed startup and shutdown order (see the report) |

## Build, run, test
```bash
make                                   # bin/collector, bin/loggen
make test                              # public priority/fairness test
./bin/collector 10 4 256 1000 0 123 0  # SERVERS WORKERS CAPACITY RECORDS DELAY_US SEED WORK_US
make check                             # public test + 268 unit checks + 15 end-to-end scenarios
make tsan asan                         # ThreadSanitizer / ASan+UBSan builds (bin/*-tsan, bin/*-asan)
python3 benchmark.py > results.csv     # 4 required configurations x 3 trials
```
Requested stop (handout test):
```bash
./bin/collector 4 1 2 100000 0 123 20000 & pid=$!; sleep 1; kill -TERM "$pid"; wait "$pid"; echo $?
```
This prints `interrupted=1 failed=0`, `accepted == processed`, exits with 0 in ~0.1 s and leaves no child processes.

## Added tests
- `tests/extra.c` (15 groups, 268 checks): exact priority pattern and FIFO order; the streak resetting when only one lane has data; one lane using the full shared capacity; blocking on a full or empty queue and being woken by `queue_close`; 8×8 producer/consumer contention with capacity 1, 8 and 64 (every record exactly once); injected clock at **exactly 10 s** (outside the window) and **exactly 60 s** (new alert allowed), with suppression not extending the cooldown; exact rule matching; concurrent engine updates; 8 threads × 500 alerts through the pipe concurrently; byte-by-byte and 5+11-byte fragmented events; truncated and invalid events; EPIPE after the alert process dies; normal, stopped and failing generator children with no zombies left.
- `tests/integration.py` (15 scenarios on the real binary): per-server totals, ERROR and WARN counts match the generator's xorshift sequence exactly; one `ALERT` line per counted alert; capacity 1; zero records; paced producers; 64 workers; rich workload; 500 000 records; SIGTERM; process-group SIGINT (Ctrl+C); SIGTERM 50 ms after start; missing generator binary → non-zero exit with no hang.
- TSan, ASan/UBSan and valgrind runs: no data races, no memory errors, no leaks (`project-docs/test_logs/`).

## Results (4 vCPU Intel Xeon @ 2.1 GHz, Linux 6.18, 20 000 records/server)
| servers | workers | median time | throughput | CPU | 
|---|---|---|---|---|
| 1 | 1 | 0.061 s | 326 k rec/s | 103 % |
| 1 | 4 | 0.262 s | 76 k rec/s | 136 % |
| 10 | 1 | 1.389 s | 144 k rec/s | 184 % |
| 10 | 4 | 0.384 s | 521 k rec/s | 271 % |

S4 = 0.23 with 1 server (a single TCP reader is the bottleneck, so more workers only add lock and futex contention) and S4 = 3.62 with 10 servers. Raw data: `results.csv`, `benchmark_results/`, `pressure_results/`.

## Documentation
`project-docs/Study_Guide.pdf` is the study guide for the defense (concepts, code walkthrough, demo, questions and answers, who presents what). `project-docs/Project_Report.pdf` is the report (design, starvation argument, locks, pipe and shutdown life cycle, a real bug and its fix, performance analysis, contributions, AI-usage statement). `project-docs/test_logs/` holds the raw output of every test run.

---

# پروژهٔ سیستم‌عامل — راهنمای کد پایه

گروه‌های دو نفره، دو هفته. این کد به زبان C11 و با POSIX threads برای لینوکس است. تنها بخش‌های TODO در `src/student.c` را تکمیل کنید؛ فایل‌های آماده و قرارداد خروجی را تغییر ندهید. نسخهٔ پایه کامپایل می‌شود ولی عمداً آزمون‌ها را نمی‌گذراند.

## Docker (recommended; Windows / macOS / Linux)

For a ready-made Linux environment, install Docker Desktop (Linux containers) or Docker Engine with Compose. From the project folder on your host, run:

```sh
docker compose build  # or: docker load -i os-project-student.tar
docker compose run --rm oslab
```

Then use the commands below **inside the container**. The project is mounted at `/workspace`; edit files normally on your host. See [راهنمای فارسی اجرای پروژه با Docker](WINDOWS_SETUP.md) for Windows setup, VS Code, testing, shutdown and troubleshooting. The Dockerfile pulls Ubuntu from ArvanCloud; apt still needs Ubuntu repository access. Use the instructor image archive if supplied, instead of building. WSL 2 and native Linux are also supported; see the Persian setup guide.

## Build and run

Dependencies: Linux, GCC or Clang, GNU Make, Python 3 (standard library only). Run commands from the project directory.

```sh
make
make test     # one public priority/fairness test; initially fails
./bin/collector 10 4 256 1000 0 123 0
```

Positional arguments: `SERVERS WORKERS CAPACITY RECORDS_PER_SERVER DELAY_US SEED WORK_US`.
The producer delay is in microseconds (0 = unpaced). `WORK_US` injects a test-only delay per record; leave it 0 for benchmarks. All connections use localhost and an ephemeral port. No external servers are needed.

## Responsibilities

- `src/main.c`: provided CLI validation.
- `src/generator.c`: provided deterministic TCP log producer (`bin/loggen`).
- `src/provided.c`: provided TCP receiver, parsing, monotonic clock, metrics/output helpers.
- `src/lab.h`: fixed API and structs. Records are fixed-size values, not borrowed strings. Server IDs are 1–10.
- `src/student.c`: implement all marked regions. Do not use ready-made synchronized queues or pools.

### Contract and suggested development order

1. Queue: initialize all resources or unwind partial initialization; two FIFO lanes (ERROR/WARN high, all other severities normal), sharing a single logical capacity; push copies the record and increments `accepted` and `peak` under lock; full waits on `not_full`, empty waits on `not_empty`; close wakes all, rejects subsequent pushes, and permits draining. Pop returns 0 only when closed and empty. When both lanes contain data, pop three high-priority records at most, then one normal record; preserve FIFO inside each lane. If only one lane contains data, pop it and reset the high streak. Track occupancy across both lanes and never reserve capacity per lane. Two arrays of CAPACITY elements are allowed; at most CAPACITY records may be queued in total. Destroy only after all users finish. Test with `make test`.
2. Engine: update per-server counts and the two rules. `engine_init` accepts an injected clock (NULL uses `monotonic_ns`). Evaluate the clock under the corresponding server lock (one mutex per server; no global engine mutex). The clock returns nondecreasing nanoseconds. Rule 0: exact ERROR, threshold 5; rule 1: exact WARN/auth/Login failed, threshold 3. Window `(t−10s,t]`, 60s cooldown per server/rule. Count suppressed threshold matches; do not extend cooldown on suppression. In standalone engine tests (`e.audit == NULL`) print directly; in the integrated program send an `Alert` through the pipe only after releasing the server mutex. Emit exactly one `ALERT server=N rule=ERROR time_ns=T` or `rule=LOGIN` line per new alert. Retain at most the last threshold timestamps. `rule_update` returns 1 for a new alert, 0 otherwise.
3. Worker: a loop that pops, optionally applies `sleep_us(delay_us)` outside the queue lock, and processes until drained. Thread arguments remain valid until joined.
4. Children: spawn N separate generator processes before creating any threads. Each exec receives `PORT ID RECORDS DELAY_US SEED` (program path `./bin/loggen`); restore/unblock termination signals in children before exec. Reap using `waitpid`; preserve failure status, terminate only unreaped children, handle partial spawn failure. `children_poll` is nonblocking; `children_join` reaps remaining children. Report abnormal exit unless shutdown was requested.
5. Alert IPC: `audit_start` creates a blocking anonymous pipe and forks one dedicated alert process before the listener or any worker threads are created. Both pipe ends must be close-on-exec (`FD_CLOEXEC`); close the unused end in each process. The child inherits blocked SIGINT/SIGTERM so group interruption does not discard queued alerts; only EOF terminates it normally. `audit_read_loop` reconstructs each fixed-size `Alert` (short reads and EINTR), rejects invalid/truncated events, prints and flushes exactly one line per event. `audit_send` writes an entire `Alert` in a single blocking write (size <= PIPE_BUF), retrying EINTR; do not split concurrent events across writes. Ignore SIGPIPE in the collector, return nonzero and set `audit.failed` atomically on EPIPE or other write failures. `audit_finish` closes the write endpoint and reaps the child, returning nonzero on any recorded failure or abnormal child exit. Initialize `Audit` to safe values and unwind partial startup failures. Never hold queue/server locks while writing to the pipe. All workers must join before closing the write end. No extra thread or TCP work is required for IPC.
6. Orchestration: use the provided `input_open` before forking generator children to bind/listen and return a port (listener is close-on-exec). Set up signal handling before forking or creating threads; `sigwait`/`sigtimedwait` is appropriate. Initialize the queue and engine, start the audit child (before opening the listener), set `engine.audit`, open the listener, spawn generators, start processing workers, then `input_start(in,on_record,&queue)`. Emit `READY` to stderr after successful startup. Main monitors `input_done`, `input_failed`, child failures, `audit.failed` and SIGINT/SIGTERM. On stop, request `stop_input` and terminate children; keep processing threads alive while `join_input` waits for callbacks. Then close the queue, join all consumers, reap generator children, close the pipe and reap the audit child using `audit_finish`, print final summary, and release initialized resources. Do not lock or join from a signal handler. Handle partial startup and normal completion. `input_free` is only safe after `join_input` if started.
7. Output: use `print_summary` after all joins and before queue/engine destruction. Include 10 server rows and one summary. Return 0 for normal/requested clean shutdown, nonzero for startup or runtime failure. Report `seconds` as elapsed wall time covering receipt/processing and `cpu_seconds` as collector CPU time (not children), using `getrusage(RUSAGE_SELF)`; `rss_kb` is collector peak RSS on Linux. Use `CLOCK_MONOTONIC` for elapsed time.

### Test and benchmark

```sh
./bin/collector 10 4 1 2000 0 123 0
./bin/collector 4 1 2 100000 0 123 20000 &
pid=$!; sleep 1; kill -TERM "$pid"; wait "$pid"
python3 benchmark.py > results.csv
```

The benchmark runs the 4 required configurations × 3 trials. Record your hardware and OS, median throughput, elapsed time, CPU utilization (can exceed 100% on multicore), and peak RSS. Discuss the measured speedup; improvement is not required. Use identical input for each worker-count comparison. Unpaced input measures system capacity; optionally set `--delay-us` for a controlled producer interval. Report it accurately. A short timing result can be noisy; choose enough records.

Add at least three original correctness tests, including priority fairness, fragmented or concurrent pipe events, and injected times exactly at 10 and 60 seconds. Also exercise contention, full/empty queue shutdown, and child cleanup. The public priority test is not the complete grader.

## اصالت علمی

اشتراک کد تنها درون گروه مجاز است. استفاده از هوش مصنوعی برای توضیح مفاهیم، راهنمایی رفع اشکال، پیشنهاد آزمون و بازبینی کد مجاز است؛ تولید بخش‌های الزامی و تحویل آن به‌عنوان کار دانشجو مجاز نیست. استفاده را در گزارش ثبت کنید. هر عضو باید در دفاع فردی کد و روند توقف را توضیح دهد. گزارش، سهم اعضا، آزمون‌ها و تحلیل کارایی بخشی از ارزیابی هستند.

## Extended benchmark (integrated)

The enhanced generator, extended benchmark runner and 500,000-record synthetic corpus are already included. No replacement or extra download is needed. The original `benchmark.py` remains available for the four configurations in the project handout. For the larger experiment, after implementing the TODOs and building the project:

```sh
python3 benchmark_extended.py --profile rich --records 50000 --trials 5 --output benchmark_results
```

This runs 12 configurations × 5 measured trials, plus 12 warmups, validating exact per-server counters and queue occupancy. See [BENCHMARK.md](BENCHMARK.md) for a shorter run, reproducible corpus generation, and interpretation of metrics. The included compressed corpus is for offline inspection; the live benchmark generates the same workload on demand. Do not modify the supplied generator or benchmarking tools when comparing implementations. The extended experiment is recommended; the original handout's requirements remain unchanged unless the instructor announces otherwise.
