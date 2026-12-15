# second count: hits that contain a closed lambda
import json,glob,collections as C
tot=C.defaultdict(C.Counter); W=C.defaultdict(list)
for f in sorted(glob.glob('production/W*/FINAL.jsonl')):
    w=f.replace('\\','/').split('/')[1]
    for l in open(f,encoding='utf8'):
        q=json.loads(l); r=q['rung']; b=q.get('base1e6') or {}; s=q.get('small')
        if not s and not b: continue
        p=b.get('first_dev_consistent') or (s or {}).get('found')
        if isinstance(p,dict): p=p.get('program')
        ok=(b.get('solved') or (s or {}).get('selected_solved'))
        tot[r]['runnable']+=1; tot[r]['1e6_run']+=bool(b)
        if p:
            tot[r]['hit']+=1; tot[r]['wrong']+=not ok
            if '(lam' in p: tot[r]['hit_with_lambda']+=1; W[w].append((r,p))
for r in sorted(tot): print(r,dict(tot[r]))
for w in W: print(w,[x for x in W[w] if x[0] in('R2','R3','R4','R5')])
