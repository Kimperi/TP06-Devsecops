import json,sys
d=json.load(open(sys.argv[1]))
for pod in d["items"]:
 s=pod["spec"]; c=s["containers"][0]; status=pod["status"]
 print("Pod:",pod["metadata"]["name"],"phase:",status.get("phase"))
 print("ServiceAccount:",s.get("serviceAccountName"),"automount:",s.get("automountServiceAccountToken"))
 print("Pod securityContext:",json.dumps(s.get("securityContext"),sort_keys=True))
 print("Container securityContext:",json.dumps(c.get("securityContext"),sort_keys=True))
 print("Resources:",json.dumps(c.get("resources"),sort_keys=True))
 print("Image:",c["image"])
 for cs in status.get("containerStatuses",[]):
  print("Ready:",cs.get("ready"),"restarts:",cs.get("restartCount"),"imageID:",cs.get("imageID"))
 print("Volume mounts:",json.dumps(c.get("volumeMounts"),sort_keys=True))
 print()
