"""Audit archived FrostFlow outputs without original demand data; no source/results overwritten."""
from pathlib import Path
import argparse, tempfile, shutil, subprocess, sys, hashlib, json, platform
import pandas as pd
import numpy as np


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--package', type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument('--out', type=Path, required=True)
    args=ap.parse_args(); root=args.package.resolve(); out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    result=[]
    def record(test,status,detail): result.append(dict(test=test,status=status,detail=str(detail)))
    manifest=pd.read_csv(root/'07_Reproducibility_Audit/UPDATE_MANIFEST.csv')
    mismatches=[r.relative_path for r in manifest.itertuples() if not (root/r.relative_path).is_file() or hashlib.sha256((root/r.relative_path).read_bytes()).hexdigest()!=r.sha256]
    record('Update manifest (not entire repository)','FAIL' if mismatches else 'PASS',f'{len(manifest)-len(mismatches)}/{len(manifest)} matched; mismatches: {mismatches}')
    arc=root/'04_Analysis_Results'
    with tempfile.TemporaryDirectory(prefix='frostflow_audit_') as tmp:
        w=Path(tmp)
        for dirname in ('02_Source_Code','04_Analysis_Results'):
            for f in (root/dirname).iterdir():
                if f.is_file(): shutil.copy2(f,w/f.name)
        sys.path.insert(0,str(w))
        from replications import summarise, METRICS
        r=pd.read_csv(w/'replications_raw.csv'); extra=pd.read_csv(w/'extra_raw.csv')
        for name,df,key,n in [('Primary',r,'policy',7),('Additional',extra,'config',13)]:
            counts=df.groupby(key).seed.agg(lambda s: set(s)==set(range(1,31)))
            ok=len(df)==30*n and len(counts)==n and counts.all() and not df.duplicated(['seed',key]).any()
            record(name+' seed grid','PASS' if ok else 'FAIL',f'{len(df)} rows, {len(counts)} configurations')
        s,t=summarise(r); s.round(4).to_csv(w/'replications_summary.csv',index=False); t.round(6).to_csv(w/'replications_tests.csv',index=False)
        def run(script):
            p=subprocess.run([sys.executable,script],cwd=w,capture_output=True,text=True,encoding='utf-8',errors='replace')
            (out/(script+'.log')).write_text(p.stdout+'\n'+p.stderr,encoding='utf-8')
            record(script,'PASS' if p.returncode==0 else 'FAIL',f'exit code {p.returncode}')
            return p.returncode==0
        run('extra_analysis.py')
        comparisons=[]
        for name in ['replications_summary','replications_tests','factorial_raw','factorial_summary','factorial_tests','ablation_raw','ablation_summary','ablation_tests','precal_summary','precal_tests','extra_consistency']:
            a=pd.read_csv(arc/(name+'.csv')); b=pd.read_csv(w/(name+'.csv'))
            ok=a.shape==b.shape and list(a.columns)==list(b.columns); maxci=0.; diff_other=0; ci_cells=0
            if ok:
                for c in a:
                    if pd.api.types.is_numeric_dtype(a[c]) and pd.api.types.is_numeric_dtype(b[c]) and not pd.api.types.is_bool_dtype(a[c]):
                        d=(a[c]-b[c]).abs(); different=(d>1e-10)|(a[c].isna()!=b[c].isna())
                        if c in ['ci95_low','ci95_high']:
                            ci_cells+=int(different.sum()); maxci=max(maxci,float(d.max()) if d.notna().any() else 0.)
                        else: diff_other+=int(different.sum())
                    else: diff_other+=int((~((a[c]==b[c])|(a[c].isna()&b[c].isna()))).sum())
            status='FAIL' if not ok or diff_other or maxci>0.000300001 else ('PASS_WITH_CI_ROUNDING_DIFFERENCE' if ci_cells else 'PASS')
            comparisons.append(dict(file=name+'.csv',rows=len(a),columns=len(a.columns),status=status,non_CI_different_cells=diff_other,CI_different_cells=ci_cells,max_abs_CI_difference=f'{maxci:.10g}'))
            record(name,status,f'{len(a)} rows; non-CI differences {diff_other}; maximum CI endpoint difference {maxci:.10g}')
        pd.DataFrame(comparisons).to_csv(out/'archived_comparisons.csv',index=False)
        # Compare independently retained KPI copies against matching saved records.
        for f,ref,keys in [('check_raw_KPI.csv',r,{'CHECK_PROPOSED':'PROPOSED','CHECK_FIXED_ON':'CRITIC_STATIC'}),('precal_raw_KPI.csv',extra,{'PRECAL_ON':'PRECAL_ON','PRECAL_OFF':'PRECAL_OFF'})]:
            k=pd.read_csv(arc/'KPI_seed_level'/f); dif=[]
            for cfg,target in keys.items():
                x=k[k.config==cfg].set_index('seed').sort_index()[list(METRICS)]
                col='policy' if 'policy' in ref else 'config'; y=ref[ref[col]==target].set_index('seed').sort_index()[list(METRICS)]
                if list(x.index)!=list(y.index) or len(x)!=30: raise ValueError('Seed grid mismatch')
                dif.extend((x-y).abs().to_numpy().ravel())
            record(f,'PASS' if max(dif)<1e-10 else 'FAIL',f'{len(dif)} KPI values; maximum absolute difference {max(dif):.10g}')
        # Table 14, same policy order and rounding used in the manuscript.
        rng=np.random.default_rng(20261203); boot=[]
        for pol in ['RANDOM','NEAREST','ABC_CLASS','SAW_EQUAL','ENTROPY','PROPOSED','CRITIC_STATIC']:
            x=r[r.policy==pol].sort_values('seed').overflow_rate_pct.to_numpy(float)
            q=np.quantile(x,[.25,.75]); ci=np.quantile(rng.choice(x,(10000,30),replace=True).mean(axis=1),[.025,.975])
            vals=[x.mean(),x.std(ddof=1),np.median(x),*q,x.min(),x.max(),*ci]
            boot.append([pol,*[f'{z:.3f}' for z in vals]])
        pd.DataFrame(boot,columns=['policy','mean','sd','median','q1','q3','min','max','bootstrap_low','bootstrap_high']).to_csv(out/'table14_recalculated.csv',index=False)
        record('Table 14 overflow distribution','CALCULATED','7 policies, 10,000 bootstrap draws per policy, generator seed 20261203; compare with manuscript')
        if run('verify_frostflow.py'):
            vr=pd.read_csv(w/'verification_report_synthetic.csv'); shutil.copy2(w/'verification_report_synthetic.csv',out/'verification_report_synthetic.csv'); counts=vr.status.value_counts().to_dict(); record('Synthetic verification status','PASS' if counts.get('FAIL',0)==0 else 'FAIL',counts)
        needed=['train.csv','items.csv','stores.csv','FoodKeeper Data.json']; missing=[f for f in needed if not (root/'01_Raw_Data'/f).exists()]
        record('End-to-end demand regeneration','NOT_RUN',f'Missing local source files: {missing}; no new 30-seed or calibration simulation performed')
    pd.DataFrame(result).to_csv(out/'audit_status.csv',index=False)
    versions={'python':platform.python_version(),'pandas':pd.__version__,'numpy':np.__version__}
    for mod in ['scipy','matplotlib','openpyxl']:
        try: versions[mod]=__import__(mod).__version__
        except ImportError: versions[mod]='not installed'
    (out/'environment.json').write_text(json.dumps(versions,indent=2)+'\n')
    print(pd.DataFrame(result).to_string(index=False))
    return int(any(x['status']=='FAIL' for x in result))
if __name__=='__main__': raise SystemExit(main())
