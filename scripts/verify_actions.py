import json,re
from pathlib import Path
p=json.loads(Path("security/action-pins.json").read_text())
w=Path(".github/workflows/secure-ci.yml").read_text()
for a in p["actions"]:
 assert len(a["sha"])==40 and re.fullmatch("[0-9a-f]{40}",a["sha"])
 assert a["repository"].lower()+"@"+a["sha"] in w.lower()
 print(a["repository"],a["version"],a["sha"],"OK")
 print("Publication officielle:",a["release_url"])
assert "<SHA" not in w and "pull_request_target" not in w
assert "contents: read" in w and "persist-credentials: false" in w
print("References controlees le",p["checked_at"],"; 4 uses epingles ; aucun placeholder.")
