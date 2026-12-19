#!/usr/bin/env python3
"""End-to-end tests for bin/collector (team-written). Run from the project
directory after `make`:  python3 tests/integration.py"""
import os, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = 0


def expected(i, n, seed):
    """Same xorshift32 sequence as src/generator.c: (total, errors, warns, logins)."""
    mask = 2**32 - 1
    s = (seed ^ (i * 0x9e3779b9)) & mask or 1
    e = w = l = 0
    for _ in range(n):
        s ^= (s << 13) & mask; s ^= s >> 17; s ^= (s << 5) & mask
        k = s % 10; e += k < 4; w += 4 <= k < 7; l += 4 <= k < 6
    return n, e, w, l


def kv(line):
    return {k: float(v) if '.' in v else int(v) for k, v in re.findall(r'(\w+)=([\d.]+)', line)}


def parse(out):
    rows = {int(l.split()[1]): kv(l) for l in out.splitlines() if l.startswith('SERVER ')}
    sums = [kv(l) for l in out.splitlines() if l.startswith('SUMMARY ')]
    alerts = [l for l in out.splitlines() if l.startswith('ALERT ')]
    return rows, sums, alerts


def check(name, cond, detail=''):
    global fails
    if not cond:
        fails += 1
        print(f'  FAIL {name} {detail}')
    return cond


def no_leftovers():
    out = subprocess.run(['ps', '-eo', 'stat,comm'], capture_output=True, text=True).stdout
    return not any(c.strip() in ('loggen', 'collector') for _, c in
                   (l.split(None, 1) for l in out.splitlines()[1:] if len(l.split(None, 1)) == 2))


def run(args, env=None, cwd=ROOT, timeout=120):
    e = os.environ.copy(); e.update(env or {})
    t = time.monotonic()
    p = subprocess.run(['./bin/collector', *map(str, args)], cwd=cwd, env=e,
                       capture_output=True, text=True, timeout=timeout)
    return p, time.monotonic() - t


def full_run(name, args, env=None):
    n, w, cap, rec, delay, seed, work = args
    p, _ = run(args, env)
    rows, sums, alerts = parse(p.stdout)
    ok = check(name + ': exit 0', p.returncode == 0, p.stderr[-500:])
    ok &= check(name + ': READY', 'READY' in p.stderr)
    ok &= check(name + ': 10 SERVER + 1 SUMMARY', set(rows) == set(range(1, 11)) and len(sums) == 1)
    if not ok:
        return
    s = sums[0]
    check(name + ': accepted=processed=N*R', s['accepted'] == s['processed'] == n * rec, str(s))
    check(name + ': peak<=capacity', 0 <= s['peak'] <= cap, str(s))
    check(name + ': failed=0 interrupted=0', s['failed'] == 0 and s['interrupted'] == 0)
    for i in range(1, 11):
        want = expected(i, rec, seed)[:3] if i <= n else (0, 0, 0)
        got = (rows[i]['total'], rows[i]['errors'], rows[i]['warns'])
        check(f'{name}: server {i} counts', got == want, f'{got} != {want}')
        # one ALERT line per recorded alert, per server and rule
        for rule, key in (('ERROR', 'error_alerts'), ('LOGIN', 'login_alerts')):
            lines = sum(1 for a in alerts if a.startswith(f'ALERT server={i} rule={rule} '))
            check(f'{name}: server {i} {rule} alert lines', lines == rows[i][key], f'{lines} != {rows[i][key]}')
    for a in alerts:
        check(name + ': ALERT format', re.fullmatch(r'ALERT server=([1-9]|10) rule=(ERROR|LOGIN) time_ns=\d+', a), a)
    print(f'{name:40s} ok' if not fails else f'{name:40s} (see failures)')


def stop_run(name, args, sig, delay=1.0, group=False):
    p = subprocess.Popen(['./bin/collector', *map(str, args)], cwd=ROOT, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=group)
    time.sleep(delay)
    t = time.monotonic()
    if group:
        os.killpg(p.pid, sig)
    else:
        p.send_signal(sig)
    out, err = p.communicate(timeout=30)
    took = time.monotonic() - t
    rows, sums, alerts = parse(out)
    check(name + ': exit 0', p.returncode == 0, err[-300:])
    check(name + ': stopped within 5 s', took < 5, f'{took:.2f}s')
    if check(name + ': summary', len(sums) == 1 and len(rows) == 10):
        s = sums[0]
        check(name + ': interrupted=1 failed=0', s['interrupted'] == 1 and s['failed'] == 0, str(s))
        check(name + ': accepted==processed', s['accepted'] == s['processed'], str(s))
        check(name + ': rows sum to processed', sum(r['total'] for r in rows.values()) == s['processed'])
        check(name + ': alert lines == alert counters',
              len(alerts) == sum(r['error_alerts'] + r['login_alerts'] for r in rows.values()))
    time.sleep(0.2)
    check(name + ': no leftover children', no_leftovers())
    print(f'{name:40s} done ({took:.2f}s to stop)')


def main():
    os.chdir(ROOT)
    if not (ROOT / 'bin/collector').exists():
        sys.exit('run make first')
    full_run('handout small 1x1 cap2', (1, 1, 2, 20, 0, 123, 0))
    full_run('handout 10 servers cap2', (10, 4, 2, 100, 0, 123, 0))
    full_run('capacity 1 (max contention)', (10, 4, 1, 2000, 0, 123, 0))
    full_run('sample 10x4 cap256', (10, 4, 256, 1000, 0, 123, 0))
    full_run('zero records', (3, 2, 4, 0, 0, 1, 0))
    full_run('paced producers', (2, 3, 8, 200, 500, 5, 0))
    full_run('work_us with 8 workers', (4, 8, 3, 200, 0, 77, 200))
    full_run('64 workers', (10, 64, 16, 2000, 0, 9, 0))
    full_run('rich workload', (5, 4, 32, 5000, 0, 123, 0), {'OSLAB_WORKLOAD': 'rich'})
    full_run('large 10x4 cap256 50k', (10, 4, 256, 50000, 0, 123, 0))
    stop_run('SIGTERM (handout command)', (4, 1, 2, 100000, 0, 123, 20000), signal.SIGTERM)
    stop_run('SIGINT to process group (Ctrl+C)', (10, 2, 4, 100000, 1000, 7, 0), signal.SIGINT, group=True)
    stop_run('SIGTERM, cap1, 10 servers', (10, 4, 1, 1000000, 0, 3, 5000), signal.SIGTERM, 0.5)
    stop_run('SIGTERM right after start', (10, 4, 8, 1000000, 0, 3, 0), signal.SIGTERM, 0.05)
    # startup/runtime failure: generator binary missing -> nonzero exit, no hang
    with tempfile.TemporaryDirectory() as d:
        os.mkdir(Path(d) / 'bin'); shutil.copy(ROOT / 'bin/collector', Path(d) / 'bin/collector')
        p, took = run((3, 2, 4, 100, 0, 1, 0), cwd=d, timeout=30)
        rows, sums, _ = parse(p.stdout)
        check('missing loggen: nonzero exit', p.returncode != 0)
        check('missing loggen: failed=1', len(sums) == 1 and sums[0]['failed'] == 1)
        check('missing loggen: quick', took < 5)
        print(f'{"missing generator -> failure":40s} done')
    time.sleep(0.2)
    check('no leftover processes at end', no_leftovers())
    print('integration:', 'ALL PASSED' if not fails else f'{fails} FAILED')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
