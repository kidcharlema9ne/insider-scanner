"""C51 small-cap test (D-070; menu declared in research_docs/CANDIDATES.md C51 BEFORE any return). NEW CODE, PROVISIONAL.

STEP 1 (this file, `counts`): COUNTS ONLY. No return of any kind is computed or read; safe on every year (D-061).
Input: the year_*.json files of a refined-study run (they now carry dv = mean 15-session dollar volume and nwin).
Rule: base rule unchanged (refined set = D-064 routine exclusion, identity fine = ok or split_ok, option C collapse) with the 15-session
average daily dollar volume in [FLOOR_LO, FLOOR_HI) = [$0.5M, $3M), bars == 15 prior sessions. Nothing at or above $3M (that is the base test).
Writes small_cap_dev.json (entries <= 2020-12-31, D-068) and small_cap_confirm.json (2021-04-01 .. 2025-12-31); the confirm file is only a LIST of
events (no returns). Returns for the dev list use refined_baseline.py `year` unchanged; the confirming read needs a separate guarded switch that
is NOT in the code yet (added only after the development run is logged, per C51).
Prints: events per year and sub-band ($0.5-1M, $1-2M, $2-3M); price-coverage census (all refined-set events by status); missing-price share by
sub-band (only events with some bars have a dollar volume, so events with NO price at all cannot be placed in a band: reported separately as a
share of all events and by year/era; this is a limit of the archive, stated in advance).
Usage:  python small_cap_scan.py counts FOLDER --out-dir DIR   |   --selftest
"""
import argparse, json, sys
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

FLOOR_LO, FLOOR_HI = 500_000, 3_000_000
BANDS = (('0.5-1M', 500_000, 1_000_000), ('1-2M', 1_000_000, 2_000_000), ('2-3M', 2_000_000, 3_000_000))
DEV_END, CONF_START, CONF_END = '2020-12-31', '2021-04-01', '2025-12-31'   # D-068
LIQ_WINDOW = 15


def band_of(dv):
    for name, lo, hi in BANDS:
        if lo <= dv < hi:
            return name
    return None


def is_small_cap(r):
    return (r.get('dv') is not None and r.get('bars') == LIQ_WINDOW and r.get('nwin') == LIQ_WINDOW
            and FLOOR_LO <= r['dv'] < FLOOR_HI)


def era(entry):
    return '2006-10' if entry < '2011-01-01' else '2011-20' if entry <= DEV_END else '2021-25' if entry <= CONF_END else '2026'


def counts(folder, out_dir):
    from refined_study import FINE, collapse
    from cluster_counts_by_year import sessions
    cal = sessions()
    idx_of = lambda d: bisect_left(cal, d)
    years = [json.loads(p.read_text()) for p in sorted(Path(folder).glob('year_*.json'))]
    refined = [r for y in years for r in y['results'] if r['set'] == 'refined']
    assert refined and all('dv' in r for r in refined), 'year files lack dv: rerun refined-study with the C51 change'
    print(f'refined-set events with an archive ticker: {len(refined)}')
    print('\n=== A. Price coverage of ALL refined events, by status and era (counts only) ===')
    for e_ in ('2006-10', '2011-20', '2021-25', '2026'):
        sub = [r for r in refined if era(r['entry']) == e_]
        c = Counter(r['status'] for r in sub)
        n = len(sub)
        print(f'{e_}: n={n}  ' + ', '.join(f'{k} {v} ({v / n:.0%})' for k, v in sorted(c.items())) if n else f'{e_}: n=0')
    print('\n=== B. Dollar-volume census, events with a 15-session window (identity fine or not), by band ===')
    have = [r for r in refined if r.get('dv') is not None and r.get('bars') == LIQ_WINDOW and r.get('nwin') == LIQ_WINDOW]
    for e_ in ('2006-10', '2011-20', '2021-25', '2026'):
        sub = [r for r in have if era(r['entry']) == e_]
        c = Counter('>=3M' if r['dv'] >= FLOOR_HI else band_of(r['dv']) or '<0.5M' for r in sub)
        print(f'{e_}: n={len(sub)}  ' + ', '.join(f'{k} {c[k]}' for k in ('<0.5M', '0.5-1M', '1-2M', '2-3M', '>=3M')))
    print('\n=== C. Missing-price share by sub-band (events with partial bars are placed by the dollar volume they have) ===')
    partial = [r for r in refined if r.get('dv') is not None and r.get('bars', 0) < LIQ_WINDOW]
    nopr = [r for r in refined if r.get('dv') is None]
    print(f'no bar at all in the 15 sessions (cannot be placed in a band): {len(nopr)} of {len(refined)} ({len(nopr) / len(refined):.1%})')
    for e_ in ('2006-10', '2011-20', '2021-25'):
        a = [r for r in refined if era(r['entry']) == e_]
        print(f'  {e_}: no bar {sum(r.get("dv") is None for r in a)} of {len(a)} ({sum(r.get("dv") is None for r in a) / max(1, len(a)):.1%})')
    for name, lo, hi in BANDS:
        full = [r for r in have if lo <= r['dv'] < hi]
        part = [r for r in partial if lo <= r['dv'] < hi]
        stat = Counter(r['status'] for r in full)
        print(f'  {name}: complete window {len(full)}, partial window {len(part)} '
              f'(partial share {len(part) / max(1, len(full) + len(part)):.1%}); identity of complete-window events: ' +
              ', '.join(f'{k} {v}' for k, v in sorted(stat.items())))
    tradable = [r for r in refined if r['status'] in FINE and is_small_cap(r)]
    prim = collapse(tradable, idx_of)
    print(f'\n=== D. Small-cap tradable events (identity fine, $0.5M <= dv < $3M, 15 bars): before option C {len(tradable)}, after option C {len(prim)} ===')
    by = defaultdict(Counter)
    for r in prim:
        by[r['entry'][:4]][band_of(r['dv'])] += 1
    for y in sorted(by):
        print(f'{y}: total {sum(by[y].values())}  ' + ', '.join(f'{b[0]} {by[y][b[0]]}' for b in BANDS))
    dev = [r for r in prim if r['entry'] <= DEV_END]
    conf = [r for r in prim if CONF_START <= r['entry'] <= CONF_END]
    gap = [r for r in prim if DEV_END < r['entry'] < CONF_START]
    print(f'development (<= {DEV_END}): {len(dev)}; confirming ({CONF_START}..{CONF_END}): {len(conf)}; 2021Q1 gap: {len(gap)}; 2026 pilot (NOT used): {sum(r["entry"] >= "2026-01-01" for r in prim)}')
    for name, lo, hi in BANDS:
        print(f'  {name}: dev {sum(lo <= r["dv"] < hi for r in dev)}, confirming {sum(lo <= r["dv"] < hi for r in conf)}')
    print(f'distinct entry weeks: dev {len({r["entry"][:4] + str(bisect_left(cal, r["entry"]) // 5) for r in dev})} (approx, 5-session blocks)')
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)
    row = lambda r: {'entry': r['entry'], 'sym': r['sym'], 'cik': r['cik'], 'via': r.get('via'), 'dv': r['dv'], 'band': band_of(r['dv'])}
    (od / 'small_cap_dev.json').write_text(json.dumps([row(r) for r in dev]))
    (od / 'small_cap_confirm.json').write_text(json.dumps([row(r) for r in conf]))
    print('\nNo return computed or read. Next: refined_baseline.py year on small_cap_dev.json (development only).')


def selftest():
    assert band_of(499_999) is None and band_of(500_000) == '0.5-1M' and band_of(2_999_999) == '2-3M' and band_of(3_000_000) is None
    ok = {'dv': 1e6, 'bars': 15, 'nwin': 15}
    assert is_small_cap(ok) and not is_small_cap({**ok, 'dv': 3e6}) and not is_small_cap({**ok, 'bars': 14}) and not is_small_cap({'dv': None, 'bars': 0, 'nwin': 0})
    assert era('2010-12-31') == '2006-10' and era('2011-01-03') == '2011-20' and era('2022-05-02') == '2021-25'
    print('small_cap_scan self-test passed')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', nargs='?', choices=['counts'])
    ap.add_argument('folder', nargs='?')
    ap.add_argument('--out-dir', default='reports/smallcap')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.cmd == 'counts':
        counts(a.folder, a.out_dir)
    else:
        ap.error('use counts FOLDER or --selftest')
