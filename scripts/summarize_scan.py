import json,sys,collections
p=sys.argv[1]
d=json.load(open(p))
v=[x for r in d.get("Results",[]) for x in (r.get("Vulnerabilities") or [])]
c=collections.Counter(x.get("Severity","UNKNOWN") for x in v)
print("Rapport:",p)
print("Image:",d.get("ArtifactName","configuration"))
print(" | ".join(f"{s}={c[s]}" for s in ["CRITICAL","HIGH","MEDIUM","LOW","UNKNOWN"]))
print("CVE                 Paquet                Installee          Corrigee")
for x in [x for x in v if x.get("Severity") in ["CRITICAL","HIGH"]][:24]:
 print(f"{x.get('VulnerabilityID',''):<19} {x.get('PkgName','')[:21]:<21} {x.get('InstalledVersion','')[:18]:<18} {x.get('FixedVersion') or 'sans correctif'}")
print("Nombre total de constats:",len(v))
