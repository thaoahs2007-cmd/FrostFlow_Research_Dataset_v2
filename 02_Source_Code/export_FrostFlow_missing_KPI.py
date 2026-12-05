"""Run locally in the original FrostFlow project. Exports only per-seed aggregate KPIs.
No uploads or network access. Review licensing before sharing output.
Usage: python export_FrostFlow_missing_KPI.py [project_folder]
"""
import csv
import math
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
OUT = ROOT / 'shareable_KPI_review'
METRICS = ['pct_aisle_days_red','pct_aisle_days_yellow','overflow_pallets','overflow_rate_pct',
           'travel_m_per_move','aisle_fill_std','max_aisle_fill','same_group_neighbors_pct',
           'kg_x_height_mean','urgent_travel_m','very_urgent_travel_m','spearman_U_travel']
CONFIGS = ['CHECK_PROPOSED','CHECK_FIXED_ON','EQUAL_ON','ENTROPY_OFF','FIXED_OFF','CRITIC_OFF',
           'PRECAL_ON','PRECAL_OFF'] + [f'ABL_NO_S{i}' for i in range(1,6)]
NEEDED = ['PRECAL_ON','PRECAL_OFF','CHECK_PROPOSED','CHECK_FIXED_ON']
SEEDS = set(range(1,31))

def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def number(x):
    v = float(x)
    if not math.isfinite(v): raise ValueError('Non-finite KPI')
    return v

def metric(r,m):
    if m == 'overflow_rate_pct' and not r.get(m):
        n = number(r['putaways']) + number(r['overflow_pallets'])
        if n <= 0: raise ValueError('Invalid arrival count')
        return round(100 * number(r['overflow_pallets']) / n, 3)
    return number(r[m])

def index(rows, field):
    d = {}
    for r in rows:
        key = (int(r['seed']),r[field])
        if key in d: raise ValueError(f'Duplicate {key}')
        d[key] = r
    return d

def write(name, fields, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print('Created:', OUT/name)

def main():
    p=ROOT/'extra_raw.csv'
    if p.exists(): rows=read(p)
    else:
        paths=[ROOT/'extra_replications'/f'result_seed_{s:02d}.csv' for s in sorted(SEEDS)]
        if not all(p.exists() for p in paths):
            raise SystemExit('Missing extra_raw.csv and/or saved results. Recover original files or run extra_replications.py locally first.')
        rows=[r for p in paths for r in read(p)]
    d=index(rows,'config')
    absent=[(s,c) for c in NEEDED for s in sorted(SEEDS) if (s,c) not in d]
    if absent: raise SystemExit(f'Missing required seed/config pairs: {absent}')
    fields=['seed','config']+METRICS
    result=[{'seed':s,'config':c,**{m:metric(d[s,c],m) for m in METRICS}} for c in NEEDED for s in sorted(SEEDS)]
    write('precal_raw_KPI.csv',fields,[r for r in result if r['config'].startswith('PRECAL_')])
    write('check_raw_KPI.csv',fields,[r for r in result if r['config'].startswith('CHECK_')])
    p=ROOT/'replications_raw.csv'
    if p.exists():
        b=index(read(p),'policy'); checks=[]
        for c,pol in [('CHECK_PROPOSED','PROPOSED'),('CHECK_FIXED_ON','CRITIC_STATIC')]:
            for m in METRICS:
                diffs=[abs(metric(d[s,c],m)-metric(b[s,pol],m)) for s in sorted(SEEDS)]
                mx=max(diffs)
                checks.append({'check':f'{c} vs {pol}','metric':m,'n_pairs':30,'max_abs_diff':mx,'pass_1e-6':mx<=1e-6})
        write('extra_consistency_KPI.csv',['check','metric','n_pairs','max_abs_diff','pass_1e-6'],checks)
        print('Checks failing tolerance:',sum(not r['pass_1e-6'] for r in checks))
    else: print('No replications_raw.csv: consistency report not generated.')
    print('Review files and data-use permissions before sharing. This is not full model V&V.')

if __name__=='__main__': main()
