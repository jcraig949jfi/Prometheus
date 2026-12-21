import json,sys,statistics as st
from collections import defaultdict
S=sys.argv[1]
R={}
for l in open("chiasma/runs/e1b-dev-6/rows.jsonl"):
    r=json.loads(l); e=r['endpoints']
    R[(r['arm'],r['cap'],r['seed'])]=dict(err=e['err_CDE'],unrel=e['unrel_CDE'],decoy=e['decoy_CDE'],peak=e['bytes_peak'],ops=e['ops_total'],cpu=r['cpu_ms'],pev=e['events_phase']['F']['p_evicted'],src='dev6')
for l in open("chiasma/runs/e1b-dev-8/rows.jsonl"):
    r=json.loads(l); e=r['endpoints']
    if r['arm']=='O0F': R[('UNCAPPED',0,r['seed'])]=dict(err=e['err_CDE'],unrel=e['unrel_CDE'],decoy=e['decoy_CDE'])
extra=defaultdict(dict)
for fn in sys.argv[2:]:
    for l in open(S+"/"+fn):
        r=json.loads(l)
        if r.get('short'): continue
        k=(r['arm'],r['cap'],r['seed'])
        if k in R and R[k].get('src')=='dev6':
            assert R[k]['err']==r['err_CDE'],k
            continue
        R[k]=dict(err=r['err_CDE'],unrel=r['unrel_CDE'],decoy=r['decoy_CDE'],peak=r['bytes_peak'],ops=r['ops_total'],cpu=r['cpu_ms'],pev=r['events_F']['p_evicted'],pt=r['per_target_err_CDE_rand'],ref=r['refusals_by_group'],fp=r['fp_by_group'],src='pilot')
seeds=list(range(910001,910011))
arms=sorted(set(k[0] for k in R if k[1] in (650,700)))
for cap in (650,700):
    print('\n== cap',cap,' per-seed err_CDE (seeds 910001..910010) ==')
    print('UNCAPPED'.ljust(6),[R[('UNCAPPED',0,s)]['err'] for s in seeds])
    for a in arms:
        if all((a,cap,s) in R for s in seeds):
            v=[R[(a,cap,s)] for s in seeds]
            print(a.ljust(6),[x['err'] for x in v],'med',int(st.median(x['err'] for x in v)),'med unrel',int(st.median(x['unrel'] for x in v)),'maxpeak',max(x['peak'] for x in v),'med ops M',round(st.median(x['ops'] for x in v)/1e6,1),'med cpu s',round(st.median(x['cpu'] for x in v)/1000,1),'pevict med',int(st.median(x['pev'] for x in v)), 'decoy==S0F', all(x['decoy']==R[('S0F',cap,s)]['decoy'] for x,s in zip(v,seeds)), 'n==uncapped', sum(1 for x,s in zip(v,seeds) if x['err']==R[('UNCAPPED',0,s)]['err']))
    def wins(a,b):
        w=sum(1 for s in seeds if R[(a,cap,s)]['err']<R[(b,cap,s)]['err']); t=sum(1 for s in seeds if R[(a,cap,s)]['err']==R[(b,cap,s)]['err'])
        return "%d/10 (ties %d)"%(w,t)
    for a,b in [('O0F','SRF'),('O0F','SXF'),('O0F','SXS'),('SXS','O0F'),('SXS','S0F'),('O0F','SPN'),('SPN','SRF'),('O0F','SRFP'),('SRFP','O0F'),('SRFP','SRF'),('O0FG','O0F'),('O0FG','SRFP'),('SRFP','O0FG'),('SUF','O0F'),('SUF','S0F'),('SUF','SRFP'),('SPFF','SRFP'),('SRFP','SPFF'),('O0FO','O0F'),('SRFO','SRF'),('SRFO','O0F'),('O0F','SRFO'),('O0FO','SRFO'),('SRFO','O0FO')]:
        if all((x,cap,s) in R for x in (a,b) for s in seeds): print('  ',a,'beats',b,wins(a,b))
