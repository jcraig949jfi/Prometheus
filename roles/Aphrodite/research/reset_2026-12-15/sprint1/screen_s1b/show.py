import json,sys
r=json.load(open("lists/%s.json"%sys.argv[1]))
for k,v in r["solutions"].items(): print(k,v[:2])
for x in r["ranked"][:14]: print(x["score"],x["support"],x["text"])
