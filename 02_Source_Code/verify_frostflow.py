"""Independent event replay of the unchanged simulator. Default: synthetic fixture, NOT research results.
--real: locally audit existing input files, no raw records exported. Requires numpy/pandas.
"""
import argparse, importlib.util, json, os, shutil, tempfile, warnings, hashlib
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
POLICIES=['RANDOM','NEAREST','ABC_CLASS','SAW_EQUAL','ENTROPY','PROPOSED','CRITIC_STATIC']

def fixture(d):
    loc=[]
    for z in 'ABC':
        for a in (1,2):
            for lev in (1,2):
                for slot in (1,2,3):
                    loc.append(dict(code=f'{z}{a}-{lev}-{slot}',zone=z,aisle=a,level=lev,slot=slot,x=slot,y=3*a,z=2*(lev-1),max_kg=1000 if lev==1 else 700,max_m3=2 if lev==1 else 1.5))
    (d/'warehouse_layout.json').write_text(json.dumps(dict(meta={'fill_thresholds':{'yellow':.8,'red':.9}},locations=loc)))
    (d/'compatibility.json').write_text(json.dumps(dict(groups=['G1','G2'],matrix=[[1,0],[0,1]],neighbor_rule={'horizontal_offset':1,'same_column_any_level':True})))
    sk=[]; p=[]
    def add(t,z,k,group,kg,m3,stay,expiry):
        p.append(dict(pallet_id=len(p)+1,item_nbr=f'{z}{k}',zone=z,group=group,kg=kg,m3=m3,arrive_day=t,depart_day=t+stay,expiry_day=t+expiry))
    for z in 'ABC':
        for k in range(3): sk.append(dict(item_nbr=f'{z}{k}',pallets_per_day=[.1,.6,1.0][k],abc='ABC'[k]))
        add(27,z,0,'G1',400,1,2,30)
        for t in (28,31,34):
            for j in range(16):
                k=j%3; add(t,z,k,'G1' if j<12 else 'G2',500,1,2,[30,1,0][k])
            add(t,z,0,'G1',500,3,2,30) # impossible volume
            add(t,z,1,'G2',1500,1,2,1) # impossible mass
            add(t,z,2,'G1',500,1,0,0) # crossdock
        for j in range(5): add(36,z,j%3,'G2' if j%2 else 'G1',800,1.8,1,[30,1,0][j%3])
    pd.DataFrame(sk).to_csv(d/'sku_master.csv',index=False); pd.DataFrame(p).to_csv(d/'pallet_flows.csv',index=False)

def audit(d,seed,scope):
    os.environ['FF_SEED']=str(seed); os.environ['FF_LOG_FRAC']='1' if scope=='synthetic' else '0.02'
    spec=importlib.util.spec_from_file_location('ff_original',d/'simulate_putaway.py'); sp=importlib.util.module_from_spec(spec); spec.loader.exec_module(sp)
    layout=json.loads((d/'warehouse_layout.json').read_text(encoding='utf-8')); L=layout['locations']; n=len(L)
    comp=json.loads((d/'compatibility.json').read_text(encoding='utf-8')); G={g:i for i,g in enumerate(comp['groups'])}; M=np.array(comp['matrix'],bool)
    zone=np.array([x['zone'] for x in L]); aisle=[(x['zone'],x['aisle']) for x in L]; keys=list(dict.fromkeys(aisle)); aid=np.array([keys.index(x) for x in aisle]); vol=np.array([x['max_m3'] for x in L]); kg=np.array([x['max_kg'] for x in L]); capv=np.bincount(aid,vol); capk=np.bincount(aid,kg)
    code={x['code']:i for i,x in enumerate(L)}; locked=np.random.default_rng(seed).random(n)<sp.BLOCKED_FRAC
    nb=[[j for j,y in enumerate(L) if i!=j and aisle[i]==aisle[j] and (x['slot']==y['slot'] or (x['level']==y['level'] and abs(x['slot']-y['slot'])==comp['neighbor_rule']['horizontal_offset']))] for i,x in enumerate(L)]
    P=pd.read_csv(d/'pallet_flows.csv'); cross=P[P.depart_day==P.arrive_day]; P=P[P.depart_day>P.arrive_day].sort_values(['arrive_day','pallet_id']); groups={int(t):list(g.itertuples()) for t,g in P.groupby('arrive_day')}; departures={int(t):list(g.pallet_id) for t,g in P.groupby('depart_day')}
    T=int(P.depart_day.max()); W=sp.WARMUP_DAYS; rows=[]; log=[]
    def report(pol,test,count,bad,note=''):
        rows.append(dict(scope=scope,seed=seed,policy=pol,test=test,cases=int(count),violations=int(bad),status='FAIL' if bad else ('PASS' if count else 'NOT_EXERCISED'),note=note))
    for pol in POLICIES:
        params={'static_w':np.mean(log,axis=0)} if pol=='CRITIC_STATIC' else None
        assign=[]; res,F=sp.run_policy(pol,params,log=log if pol=='PROPOSED' else None,assign=assign)
        amap={pid:(code[c],t) for _,pid,c,t in assign}; report(pol,'V00_unique_assignment',len(assign),len(assign)-len(amap))
        active={}; last_depart={}; occ=np.full(n,-1); weights=np.zeros(n); checked={k:[0,0] for k in ['H1_temperature','H2_available_unlocked','H3_volume','H4_weight','H5_compatibility','overflow_no_feasible_slot','red_avoid_when_possible','red_fallback','daily_fill_replay','crossdock_excluded','departure_release','arrival_day']}; nput=overflow=0
        def check(k,ok): checked[k][0]+=1; checked[k][1]+=int(not ok)
        red=pol in sp.RED_POLICIES
        for t in range(T):
            for pid in departures.get(t,[]):
                if pid in active:
                    i=active.pop(pid); occ[i]=-1; weights[i]=0; last_depart[i]=t
            for p in groups.get(t,[]):
                g=G[p.group]; feasible=np.where((zone==p.zone)&(occ<0)&~locked&(vol>=p.m3)&(kg>=p.kg))[0]
                feasible=np.array([i for i in feasible if all(occ[j]<0 or M[g,occ[j]] for j in nb[i])],dtype=int)
                if p.pallet_id not in amap:
                    check('overflow_no_feasible_slot',len(feasible)==0); overflow+=int(t>=W); continue
                i,day=amap[p.pallet_id];
                if i in last_depart: check('departure_release',last_depart[i]<=t and occ[i]<0)
                check('arrival_day',day==t); check('H1_temperature',zone[i]==p.zone); check('H2_available_unlocked',occ[i]<0 and not locked[i]); check('H3_volume',vol[i]>=p.m3); check('H4_weight',kg[i]>=p.kg); check('H5_compatibility',all(occ[j]<0 or M[g,occ[j]] for j in nb[i]))
                if red and len(feasible):
                    av=np.bincount(aid,vol*(occ>=0),minlength=len(keys)); ak=np.bincount(aid,weights,minlength=len(keys)); f=np.maximum((av[aid[feasible]]+vol[feasible])/capv[aid[feasible]],(ak[aid[feasible]]+p.kg)/capk[aid[feasible]]); safe=feasible[f<sp.RED-1e-10]
                    # exclude borderline rounding ambiguity (exact threshold uses simulator floats)
                    if not np.any(np.abs(f-sp.RED)<1e-10):
                        if len(safe): check('red_avoid_when_possible',i in safe)
                        else: check('red_fallback',i in feasible)
                active[p.pallet_id]=i; occ[i]=g; weights[i]=p.kg; nput+=int(t>=W)
            if t>=W:
                fv=np.bincount(aid,vol*(occ>=0),minlength=len(keys))/capv; fk=np.bincount(aid,weights,minlength=len(keys))/capk; check('daily_fill_replay',np.allclose(np.maximum(fv,fk),F.loc[t].to_numpy(),atol=1e-9,rtol=0))
        for pid in cross.pallet_id: check('crossdock_excluded',pid not in amap)
        for k,(count,bad) in checked.items(): report(pol,k,count,bad,'Reused released slots; independent daily-fill replay also checks release effects.' if k=='departure_release' else '')
        expected=int((P.arrive_day>=W).sum()); report(pol,'V07_conservation_and_overflow_KPI',1,int(nput+overflow!=expected or nput!=res['putaways'] or overflow!=res['overflow_pallets'] or abs(res['overflow_rate_pct']-round(100*overflow/max(expected,1),3))>1e-9 or not set(amap)<=set(P.pallet_id)))
        repeat=[]; rr,FF=sp.run_policy(pol,params,assign=repeat); fields=[k for k in res if k!='ms_per_decision']; same=all(np.isclose(res[k],rr[k],equal_nan=True) for k in fields); report(pol,'V10_same_seed_repeat',1,int(not same or assign!=repeat or not np.allclose(F,FF)))
    Wts=np.asarray(log); report('PROPOSED','V06_logged_CRITIC_weights',len(log),int(np.sum(~(np.isfinite(Wts).all(axis=1)&(Wts>=-1e-12).all(axis=1)&np.isclose(Wts.sum(axis=1),1)))))
    rng=np.random.default_rng(17); mats=[rng.random((n,5)) for n in (1,2,3,20)]+[np.ones((5,5)),np.column_stack([np.ones(5),rng.random((5,4))])]
    for fn in ('critic','entropy_w'):
        bad=0
        for mat in mats:
            w=getattr(sp,fn)(mat); bad+=int(not(np.isfinite(w).all() and (w>=-1e-12).all() and np.isclose(w.sum(),1)))
        report(fn,'V06_weight_edge_cases',len(mats),bad,'Includes n=1, n=2, constant columns, all-constant matrix.')
    return pd.DataFrame(rows)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--project',type=Path,default=ROOT); ap.add_argument('--real',action='store_true'); ap.add_argument('--seed',type=int,default=42); ap.add_argument('--out',type=Path); args=ap.parse_args(); p=args.project.resolve(); out=args.out or p/('verification_report_real.csv' if args.real else 'verification_report_synthetic.csv')
    if args.real:
        for f in ['simulate_putaway.py','sku_master.csv','pallet_flows.csv','warehouse_layout.json','compatibility.json']:
            if not (p/f).is_file(): raise SystemExit('Missing local input: '+f)
        r=audit(p,args.seed,'local_real_inputs')
    else:
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); fixture(d); shutil.copy2(p/'simulate_putaway.py',d/'simulate_putaway.py'); r=audit(d,args.seed,'synthetic')
    r.to_csv(out,index=False); print(r.groupby('status').size().to_string()); print('Report:',out); print('Simulator SHA256:',hashlib.sha256((p/'simulate_putaway.py').read_bytes()).hexdigest()); print('Verification only; not external model validation.')
    return int((r.status=='FAIL').any())
if __name__=='__main__': raise SystemExit(main())
