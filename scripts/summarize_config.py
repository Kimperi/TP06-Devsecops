import json,sys,collections
d=json.load(open(sys.argv[1]))
m=[x for r in d.get("Results",[]) for x in (r.get("Misconfigurations") or [])]
c=collections.Counter(x.get("Severity","UNKNOWN") for x in m if x.get("Status")=="FAIL")
print("Rapport:",sys.argv[1])
print(" | ".join(f"{s}={c[s]}" for s in ["CRITICAL","HIGH","MEDIUM","LOW","UNKNOWN"]))
for r in d.get("Results",[]):
 for x in r.get("Misconfigurations") or []:
  if x.get("Status")=="FAIL":
   print(x.get("ID"),x.get("AVDID"),x.get("Severity"),x.get("Title"))
print("Nombre total de constats:",sum(c.values()))
