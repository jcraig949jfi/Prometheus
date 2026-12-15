import json,glob,collections as C
for root in('production','pilot_v2'):
    R=C.defaultdict(C.Counter); W=C.defaultdict(lambda:C.defaultdict(int)); cls=C.defaultdict(C.Counter); hits=[]
    for f in sorted(glob.glob(root+'/W*/FINAL.jsonl')):
        w=f.replace('\\','/').split('/')[1]
        for l in open(f,encoding='utf8'):
            q=json.loads(l); r=q['rung']; b=q.get('base1e6'); s=q.get('small')
            if b: st='wrong_first' if b.get('first_dev_consistent') and not b.get('solved') else 'correct(hindsight)' if b.get('solved') else 'no_hit'
            elif s: st='only100k:'+('correct_first' if s.get('selected_solved') else 'wrong_first' if s.get('found') or s.get('n_dev_consistent') else 'no_hit')
            else: st='not_run:'+str(q.get('gen_class') or q.get('class'))
            R[r][st]+=1; cls[r][q.get('class')]+=1
            if 'hit' not in st.replace('no_hit','hit') and 'not_run' not in st:
                W[w][r]+=1
                if r in('R3','R4','R5'):
                    hits.append((w,q['family_id'],st,q.get('class'),(b or s).get('first_dev_consistent') or (s or {}).get('found'),q.get('solved_by')))
    print('==',root)
    for r in sorted(R): print(r,sum(R[r].values()),dict(R[r])); 
    for r in ('R2','R3'): print('  class',r,dict(cls[r]))
    print('dev hits per world',{w:dict(v) for w,v in W.items()})
    for h in hits: print('  ',h)
