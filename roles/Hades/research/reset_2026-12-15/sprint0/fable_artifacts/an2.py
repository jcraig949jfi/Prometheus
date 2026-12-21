import json,sys
dev={}
for l in open("chiasma/runs/e1b-dev-6/rows.jsonl"):
    r=json.loads(l); dev[(r['arm'],r['cap'],r['seed'])]=r
for fn in sys.argv[1:]:
    for l in open(fn):
        r=json.loads(l); k=(r['arm'],r['cap'],r['seed']); d=dev.get(k)
        print(r['arm'],r['cap'],r['seed'],'err',r['err_CDE'],'unrel',r['unrel_CDE'],'decoy',r['decoy_CDE'],'ydc',r['ydep_crit_CDE'],'peak',r['bytes_peak'],'cpu',r['cpu_ms'],
              '| dev-6 receipt match:', (d['receipt_sha256']==r['receipt_sha256']) if d else 'n/a')
        print('    per-target rand err CDE',r['per_target_err_CDE_rand'],'\n    refusals',r['refusals_by_group'],'fp',r['fp_by_group'],'raw@end',r['raw_targets_at_end'],'proj@end',r['proj_entries_by_group_at_end'],'flags',r['flags'],'subsumed',r['subsumed'],'pevict',r['events_F']['p_evicted'])
