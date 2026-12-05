"""Recover only the four missing configurations, using authorized LOCAL inputs if needed.
No network, no upload, no modification of original data. Python + project's requirements.
Usage: python complete_missing_runs.py --project PATH --workers 4
By default it recovers cached results; if incomplete, it runs only missing configurations.
"""
import argparse, os, sys, json, shutil, subprocess, tempfile, hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
NEEDED=['PRECAL_ON','PRECAL_OFF','CHECK_PROPOSED','CHECK_FIXED_ON']
METRICS={'pct_aisle_days_red':'Critical aisle-days >=90% (%)','pct_aisle_days_yellow':'Warning aisle-days 80-90% (%)','overflow_pallets':'Unassigned pallets','overflow_rate_pct':'Unassigned pallets (% of arrivals)','travel_m_per_move':'Travel distance (m/move)','aisle_fill_std':'Inter-aisle load imbalance (std)','max_aisle_fill':'Peak aisle fill','same_group_neighbors_pct':'Same-group adjacency (%)','kg_x_height_mean':'Mean load x height (kg·m)','urgent_travel_m':'Putaway distance, urgent pallets U>=0.5 (m)','very_urgent_travel_m':'Putaway distance, very urgent pallets U>=0.8 (m)','spearman_U_travel':'Spearman rho (urgency U vs. putaway distance)'}
STEPS=['sku_attributes.py','sku_physical.py','compatibility.py','gen_flows.py']
INPUTS=['sku_selected.csv','FoodKeeper Data.json','cold_demand_daily.csv','warehouse_layout.json','fixed_weights.json']
WORKER='''import sys,json\nimport numpy as np\nimport pandas as pd\nimport simulate_putaway as sp\nnames=json.loads(sys.argv[1]); rows=[]; fixed=json.load(open('fixed_weights.json',encoding='utf-8'))['weights']\ndef run(name,pol,params=None,log=None):\n    result,_=sp.run_policy(pol,params,log=log); rows.append(dict(seed=sp.SEED,config=name,**result))\nif 'CHECK_PROPOSED' in names or 'CHECK_FIXED_ON' in names:\n    wl=[]; run('CHECK_PROPOSED','PROPOSED',log=wl)\n    if 'CHECK_FIXED_ON' in names:\n        if not wl: raise RuntimeError('Empty original weight log')\n        run('CHECK_FIXED_ON','CRITIC_STATIC',{'static_w':np.mean(wl,axis=0)})\nif 'PRECAL_ON' in names: run('PRECAL_ON','CRITIC_STATIC',{'static_w':fixed})\nif 'PRECAL_OFF' in names: run('PRECAL_OFF','CRITIC_STATIC',{'static_w':fixed,'red_on':False})\npd.DataFrame([r for r in rows if r['config'] in names]).to_csv('missing_out.csv',index=False)\n'''

def run_one(args):
    root,seed,names=args; root=Path(root)
    with tempfile.TemporaryDirectory(prefix='ff_seed_') as td:
        d=Path(td)
        for f in STEPS+['simulate_putaway.py']+INPUTS: shutil.copy2(root/f,d/f)
        (d/'missing_worker.py').write_text(WORKER,encoding='utf-8')
        env=dict(os.environ,FF_SEED=str(seed),FF_LOG_FRAC='0.02',FF_MEAT_FROZEN='0.5',PYTHONIOENCODING='utf-8'); env.pop('FF_POLICIES',None)
        for cmd in [[f] for f in STEPS]+[['missing_worker.py',json.dumps(names)]]:
            r=subprocess.run([sys.executable,*cmd],cwd=d,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
            if r.returncode: raise RuntimeError(f'Seed {seed}, {cmd[0]}: {r.stderr[-1500:]}')
        r=pd.read_csv(d/'missing_out.csv'); r['provenance']='local_rerun'; return r

def read_cache(root):
    f=root/'extra_raw.csv'; paths=[f] if f.exists() else sorted((root/'extra_replications').glob('result_seed_*.csv'))
    if not paths: return pd.DataFrame(columns=['seed','config',*METRICS,'provenance'])
    frames=[]
    for f in paths:
        t=pd.read_csv(f); t=t[t.config.isin(NEEDED)&t.seed.isin(range(1,31))].copy(); t['provenance']='original_saved_result'; frames.append(t)
    r=pd.concat(frames,ignore_index=True)
    if r.duplicated(['seed','config']).any(): raise ValueError('Duplicate cached seed/config; inspect original files.')
    return r

def baseline(root):
    raw=root/'replications_raw.csv'; en=HERE.parent/'Data_da_xu_ly (csv)'/'replications_raw_EN.csv'
    if raw.exists(): return pd.read_csv(raw)
    if not en.exists(): raise FileNotFoundError('Need original replications_raw.csv or bundled English raw CSV')
    t=pd.read_csv(en).rename(columns={**{v:k for k,v in METRICS.items()},'Seed':'seed','Policy':'policy'}); t['policy']=t.policy.map({'Proposed (CRITIC)':'PROPOSED','CRITIC (fixed weights)':'CRITIC_STATIC'}); return t[t.policy.notna()]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--project',type=Path,default=HERE); ap.add_argument('--workers',type=int,default=1); ap.add_argument('--out',type=Path); ap.add_argument('--recover-only',action='store_true'); a=ap.parse_args(); root=a.project.resolve(); out=a.out or root/'shareable_KPI_review_v2'; out.mkdir(parents=True,exist_ok=True)
    r=read_cache(root); expected={(s,c) for s in range(1,31) for c in NEEDED}; found=set(zip(r.seed,r.config)); missing=expected-found
    print(f'Cached rows: {len(found)}, missing: {len(missing)}',flush=True)
    if missing:
        absent=[f for f in STEPS+['simulate_putaway.py']+INPUTS if not (root/f).is_file()]
        if a.recover_only or absent: raise SystemExit(f'Cannot finish missing rows. Absent local inputs: {absent}. No fabricated data exported.')
        tasks=[(str(root),s,[c for c in NEEDED if (s,c) in missing]) for s in range(1,31) if any((s,c) in missing for c in NEEDED)]
        with ProcessPoolExecutor(max_workers=max(1,a.workers)) as ex:
            for t in ex.map(run_one,tasks):
                r=pd.concat([r,t],ignore_index=True); print('Finished seed',int(t.seed.iloc[0]),flush=True)
    assert set(zip(r.seed,r.config))==expected and not r.duplicated(['seed','config']).any()
    cols=['seed','config',*METRICS,'provenance']; r=r[cols].sort_values(['config','seed']); assert np.isfinite(r[list(METRICS)].to_numpy(float)).all()
    b=baseline(root); checks=[]
    for c,pol in [('CHECK_PROPOSED','PROPOSED'),('CHECK_FIXED_ON','CRITIC_STATIC')]:
        x=r[r.config==c].set_index('seed'); y=b[b.policy==pol].set_index('seed'); assert y.index.is_unique and set(range(1,31))<=set(y.index)
        for m in METRICS:
            dif=(x[m]-y.loc[x.index,m]).abs(); checks.append(dict(check=f'{c} vs {pol}',metric=m,n_pairs=30,max_abs_diff=dif.max(),status='PASS' if dif.max()<=1e-6 else 'FAIL'))
    C=pd.DataFrame(checks)
    r[r.config.str.startswith('PRECAL')].to_csv(out/'precal_raw_KPI.csv',index=False); r[r.config.str.startswith('CHECK')].to_csv(out/'check_raw_KPI.csv',index=False); C.to_csv(out/'extra_consistency_KPI.csv',index=False)
    # Verify the reconstructed independent results against the supplied published summary.
    summary=HERE.parent/'Data_da_xu_ly (csv)'/'critic_fixed_independent_summary_EN.csv'
    summary_failures=None
    if summary.exists():
        S=pd.read_csv(summary); rows=[]
        for c in ['PRECAL_ON','PRECAL_OFF']:
            label='CRITIC-fixed (independent calibration), rule '+c.split('_')[-1]; x=r[r.config==c]
            for m,name in METRICS.items():
                y=S[(S.Configuration==label)&(S.Indicator==name)]; assert len(y)==1
                for stat,v in [('Mean',x[m].mean()),('SD',x[m].std(ddof=1)),('Median',x[m].median()),('Min',x[m].min()),('Max',x[m].max())]:
                    ref=float(y.iloc[0][stat]); diff=abs(v-ref); rows.append(dict(config=c,metric=m,statistic=stat,computed=v,published=ref,absolute_difference=diff,status='PASS' if diff<=0.000051 else 'FAIL'))
        pd.DataFrame(rows).to_csv(out/'precal_summary_consistency.csv',index=False)
        summary_failures=sum(x['status']=='FAIL' for x in rows)
    manifest={'seeds':list(range(1,31)),'n_rows':len(r),'provenance_counts':r.provenance.value_counts().to_dict(),'simulator_sha256':hashlib.sha256((root/'simulate_putaway.py').read_bytes()).hexdigest() if (root/'simulate_putaway.py').exists() else None,'fixed_weights_sha256':hashlib.sha256((root/'fixed_weights.json').read_bytes()).hexdigest() if (root/'fixed_weights.json').exists() else None,'baseline_consistency_failures':int((C.status=='FAIL').sum()),'precal_summary_failures':summary_failures,'note':'Only aggregate KPIs. Review permissions before sharing. Do not use mismatching reruns as original data.'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8'); print('Exported 60 PRECAL + 60 CHECK KPI rows. Baseline failures:',manifest['baseline_consistency_failures']); print('Review before sharing:',out)
    return int(manifest['baseline_consistency_failures']>0 or (summary_failures or 0)>0)
if __name__=='__main__': raise SystemExit(main())
