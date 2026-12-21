import json,sys,statistics as st
from collections import defaultdict
rows=[json.loads(l) for l in open(sys.argv[1])]
print(len(rows), sorted(set(r['arm'] for r in rows)), sorted(set(str(r['cap']) for r in rows)), sorted(set(r['seed'] for r in rows)), set(r['world'] for r in rows), set(r['pevict'] for r in rows))
g=defaultdict(list)
for r in rows: g[(r['cap'],r['arm'])].append(r)
def med(xs): return int(st.median(xs))
print("cap arm n | err_CDE ydepcrit decoy unrel(+inv) other | bet_B | bytes_peak maxpeak | N_endB N_endE P_endE | cells projneg rawneg | welds refused newcell retract pevict nevict negstored | ops(M) cpu_s")
for k in sorted(g, key=lambda k:(str(k[0]),k[1])):
    rs=g[k]; e=[r['endpoints'] for r in rs]
    ev=[x['events_phase']['F'] for x in e]
    print(k[0],k[1],len(rs),'|',med([x['err_CDE'] for x in e]),med([x['ydep_crit_CDE'] for x in e]),med([x['decoy_CDE'] for x in e]),med([x['unrel_CDE'] for x in e]),med([x['err_CDE']-x['decoy_CDE']-x['unrel_CDE'] for x in e]),'|',med([x['bet_B'] for x in e]),'|',med([x['bytes_peak'] for x in e]),max(x['bytes_peak'] for x in e),'|',med([x['bytes_end']['B']['N'] for x in e]),med([x['bytes_end']['E']['N'] for x in e]),med([x['bytes_end']['E']['P'] for x in e]),'|',med([r['summary']['cells'] for r in rs]),med([r['summary']['proj_neg'] for r in rs]),med([r['summary']['raw_neg'] for r in rs]),'|',med([v['weld'] for v in ev]),med([v['weld_refused'] for v in ev]),med([v['new_cell'] for v in ev]),med([v['retract'] for v in ev]),med([v['p_evicted'] for v in ev]),med([v['evicted'] for v in ev]),med([v['neg_stored'] for v in ev]),'|',round(st.median([x['ops_total'] for x in e])/1e6,2),round(st.median([r['cpu_ms'] for r in rs])/1000,1))
print('total cpu h', sum(r['cpu_ms'] for r in rows)/3.6e6)
