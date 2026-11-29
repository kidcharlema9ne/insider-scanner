"""C51 small-cap test, report on 21-session returns (D-070; menu in research_docs/CANDIDATES.md C51). NEW CODE, PROVISIONAL.

Returns come from refined_baseline.py `year` (unchanged, committed code) run on small_cap_dev.json. This file only SUMMARISES them.
`dev` reads development rows only (entry <= 2020-12-31, assert_allowed). A confirming read is NOT implemented here yet (needs the guarded switch,
added only after the development run is logged, per C51).
Declared details beyond the menu text (fixed before any return was seen): 'week-shuffle chance' = one-sided week-level SIGN-FLIP test (each entry week's
summed excess gets a random sign, 10,000 draws, seed 20261129; chance = share of draws whose mean >= the observed mean); the week-block bootstrap 95% range
is printed beside it. Cost model = cost_stops_f.table_spread (Collver 2013) and impact_rt_atr; MILD (spread x1, 0.1% of daily volume, Y 0.5), REALISTIC
(x2, 1%, 0.5), HARSH (x2, 5%, Y 1.0; WITHOUT the Corwin-Schultz max-term of Entry 70, which needs bar data: HARSH here is a little lower than Entry 70's).
Dollar volume in cost = the event's own 15-session mean (dv). Wipe-out: Entry 65 method (m = h*n extra events at -p*mean(entry_open/ATR) - mean(SPY leg)).
Usage: python small_cap_report.py dev RETURNS_FOLDER SMALL_CAP_DEV.json  |  confirm RETURNS_FOLDER SMALL_CAP_CONFIRM.json (needs SMALLCAP_CONFIRM=1)  |  --selftest
"""
import argparse, json, math, random, statistics, sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refined_baseline import DEV_END, EPISODES, assert_allowed, quarter, week_bootstrap, stats, independence  # noqa: E402
from cost_stops_f import table_spread, impact_rt_atr, TICK  # noqa: E402

SCEN = {'MILD': (1.0, 0.001, 0.5), 'REALISTIC': (2.0, 0.01, 0.5), 'HARSH': (2.0, 0.05, 1.0)}
HS = (0.0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15, 0.20)
P_LOSS = (0.55, 1.0)
BANDS = ('0.5-1M', '1-2M', '2-3M')
mean = lambda xs: statistics.fmean(xs) if xs else float('nan')


def cost(r, scen):
    mult, phi, Y = SCEN[scen]
    ap = r['atr'] / r['entry_open']
    spr = max(table_spread(r['entry_open'], r['dv']) * mult, TICK / r['entry_open'])
    return spr / ap + impact_rt_atr(phi, Y)


def week(r):
    return date.fromisoformat(r['entry']).isocalendar()[:2]


def sign_flip_chance(rows, draws=10000, seed=20261129):
    wk = defaultdict(float)
    for r in rows:
        wk[week(r)] += r['excess_atr']
    tot = list(wk.values())
    n = len(rows)
    obs = sum(tot) / n
    rng = random.Random(seed)
    hit = sum(sum(t if rng.random() < 0.5 else -t for t in tot) / n >= obs for _ in range(draws))
    return hit / draws


def section(label, rows):
    done = [r for r in rows if r['status'] == 'complete']
    print(f'\n##### {label}: entries {len(rows)}, status {dict(Counter(r["status"] for r in rows))} #####')
    if not done:
        print('no completed trades')
        return
    print(f'completed: {stats(done)}')
    print(f'    independence: {independence(done)}')
    if len(done) > 1:
        lo, hi, p = week_bootstrap(done)
        print(f'week-block bootstrap: mean {mean([r["excess_atr"] for r in done]):+.3f}, 95% range {lo:+.3f} to {hi:+.3f}, share of draws <= 0 {p:.1%}')
        print(f'week sign-flip chance (one-sided, 10,000 draws): {sign_flip_chance(done):.1%}')
    inc = [r for r in rows if r['status'] == 'incomplete']
    print(f'delisted/ended inside the hold (incomplete, valued at last close): {len(inc)} of {len(done) + len(inc)} ({len(inc) / (len(done) + len(inc)):.1%}); '
          f'completed + incomplete: {stats(done + inc)}')
    print('--- by year ---')
    by = defaultdict(list)
    for r in done:
        by[r['entry'][:4]].append(r)
    for y in sorted(by):
        print(f'{y}: {stats(by[y])}')
    print('--- eras ---')
    for nm, sel in (('2006-10', lambda r: r['entry'] < '2011-01-01'), ('2011-20', lambda r: r['entry'] >= '2011-01-01')):
        print(f'{nm}: {stats([r for r in done if sel(r)])}')
    print('--- episodes ---')
    for q in EPISODES:
        print(f'without {q}: {stats([r for r in done if quarter(r["entry"]) != q])}')
    print(f'without all three: {stats([r for r in done if quarter(r["entry"]) not in EPISODES])}')
    print('--- sub-bands (descriptive, no separate pass/fail) ---')
    for b in BANDS:
        print(f'{b}: {stats([r for r in done if r["band"] == b])}')
    ex = [r['excess_atr'] for r in done]
    gross = mean(ex)
    print('--- concentration ---')
    ranked = sorted(done, key=lambda r: -r['excess_atr'])
    for k in (1, 3, 5, 10):
        print(f'mean excess without top {k}: {mean([r["excess_atr"] for r in ranked[k:]]):+.3f}')
    print('top 5: ' + '; '.join(f'{r["sym"]} {r["entry"]} {r["excess_atr"]:+.2f}' for r in ranked[:5]) + '   bottom 5: ' +
          '; '.join(f'{r["sym"]} {r["entry"]} {r["excess_atr"]:+.2f}' for r in ranked[-5:]))
    print('--- costs (extra column; model estimates, not fills) ---')
    print(f'{"":22s}{"mean cost ATR":>14s}{"net mean excess":>17s}{"net week-boot lo..hi":>24s}')
    print(f'{"gross":22s}{0:14.3f}{gross:+17.3f}')
    for sc in ('MILD', 'REALISTIC', 'HARSH'):
        cs = [cost(r, sc) for r in done]
        net = [r['excess_atr'] - c for r, c in zip(done, cs)]
        tmp = [{**r, 'excess_atr': n_} for r, n_ in zip(done, net)]
        lo, hi, _ = week_bootstrap(tmp)
        print(f'{sc:22s}{mean(cs):14.3f}{mean(net):+17.3f}{lo:+12.3f}..{hi:+.3f}')
    print(f'{"flat 0.10 (standing)":22s}{0.10:14.3f}{gross - 0.10:+17.3f}')
    print(f'break-even round-trip cost (mean excess reaches zero): {gross:.3f} ATR; mean REALISTIC cost {mean([cost(r, "REALISTIC") for r in done]):.3f}')
    for size in (10_000, 25_000):
        sh = sorted(size / r['dv'] for r in done)
        print(f'${size:,} order as share of daily dollar volume: median {sh[len(sh) // 2]:.1%}, 90th percentile {sh[int(0.9 * len(sh))]:.1%}')
    print('--- wipe-out sensitivity (Entry 65 method; mean excess net of REALISTIC cost; n extra wiped-out events = h x n) ---')
    n = len(done)
    k = mean([r['entry_open'] / r['atr'] for r in done])
    s = mean([r['spy_atr'] for r in done])
    c_real = mean([cost(r, 'REALISTIC') for r in done])
    for p in P_LOSS:
        x = -p * k - s
        cells = [(h, (n * (gross - c_real) + h * n * x) / (n + h * n)) for h in HS]
        print(f'terminal loss {p:.0%}: wiped event = {x:+.1f} ATR (entry_open/ATR avg {k:.1f}, SPY leg {s:+.2f}); ' + ' | '.join(f'h {h:.0%} {v:+.3f}' for h, v in cells))
        be = (gross - c_real) / -(x - (gross - c_real)) if (gross - c_real) > 0 else 0.0
        print(f'    break-even h (net of REALISTIC cost reaches zero): {be:.1%}')


def verdict(rows):
    """C51 PASS RULE, declared before any return: (a) >= 40 completed events; (b) mean excess net of REALISTIC cost > 0;
    (c) week sign-flip chance of the gross mean <= 10%; (d) net of REALISTIC cost stays > 0 at h = 3% wipe-out at -55%.
    FAIL if (a) holds and (b) fails. Otherwise NOT SHOWN; fewer than 40 events = INCONCLUSIVE."""
    done = [r for r in rows if r['status'] == 'complete']
    n = len(done)
    print('\n=== C51 PASS RULE (declared in advance) ===')
    if n < 40:
        print(f'(a) n={n} < 40: INCONCLUSIVE')
        return
    gross = mean([r['excess_atr'] for r in done])
    c = mean([cost(r, 'REALISTIC') for r in done])
    net = gross - c
    chance = sign_flip_chance(done)
    k = mean([r['entry_open'] / r['atr'] for r in done])
    s = mean([r['spy_atr'] for r in done])
    h = 0.03
    net_w = (n * net + h * n * (-0.55 * k - s)) / (n + h * n)
    ok = [True, net > 0, chance <= 0.10, net_w > 0]
    print(f'(a) n={n} >= 40: {ok[0]}')
    print(f'(b) net of REALISTIC cost {net:+.3f} > 0: {ok[1]}')
    print(f'(c) week sign-flip chance {chance:.1%} <= 10%: {ok[2]}')
    print(f'(d) net at 3% wipe-out, -55% loss {net_w:+.3f} > 0: {ok[3]}')
    print('VERDICT: ' + ('PASS' if all(ok) else 'FAIL' if not ok[1] else 'NOT SHOWN'))


def load(folder, lst):
    meta = {(e['cik'], e['sym'], e['entry']): e for e in json.loads(Path(lst).read_text())}
    rows = []
    for p in sorted(Path(folder).glob('returns_*.json')):
        for r in json.loads(p.read_text())['rows']:
            assert_allowed(r['entry'])
            m = meta.get((r['cik'], r['sym'], r['entry']))
            if m is not None:
                rows.append({**r, 'dv': m['dv'], 'band': m['band']})
    return rows, len(meta)


def selftest():
    r = {'atr': 1.0, 'entry_open': 10.0, 'dv': 1e6}
    assert cost(r, 'MILD') < cost(r, 'REALISTIC') < cost(r, 'HARSH')
    from datetime import timedelta
    rows = [{'entry': (date(2015, 3, 2) + timedelta(days=7 * i)).isoformat(), 'excess_atr': 1.0, 'status': 'complete'} for i in range(30)]
    assert sign_flip_chance(rows) < 0.01
    assert week(rows[0]) == (2015, 10)
    print('small_cap_report self-test passed')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', nargs='?', choices=['dev', 'confirm'])
    ap.add_argument('folder', nargs='?')
    ap.add_argument('lst', nargs='?')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.cmd == 'dev':
        rows, n_list = load(a.folder, a.lst)
        assert all(r['entry'] <= DEV_END for r in rows)
        print(f'development list {n_list} events; return rows joined {len(rows)}')
        section('SMALL CAPS $0.5M-$3M a day, DEVELOPMENT 2006-2020 (exploratory; cannot pass anything)', rows)
    elif a.cmd == 'confirm':
        import os
        assert os.environ.get('SMALLCAP_CONFIRM') == '1', 'SMALLCAP_CONFIRM=1 required'
        rows, n_list = load(a.folder, a.lst)
        assert all('2021-04-01' <= r['entry'] <= '2025-12-31' for r in rows)
        print(f'confirming list {n_list} events; return rows joined {len(rows)}')
        section('SMALL CAPS $0.5M-$3M a day, CONFIRMING 2021-04-01 to 2025-12-31 (one read; the C51 pass rule applies)', rows)
        verdict(rows)
    else:
        ap.error('use dev|confirm FOLDER LIST or --selftest')
