import urllib.request,json
url="https://api.github.com/repos/Kimperi/TP06-Devsecops/actions/runs/47910711277"
request=urllib.request.Request(url,headers={"User-Agent":"Badr-DevSecOps-TP6"})
with urllib.request.urlopen(request,timeout=30) as response:data=json.load(response)
print("GitHub Actions - resultat distant reel")
for field in ["html_url","head_sha","event","status","conclusion","created_at","updated_at"]:print(field+":",data.get(field))
jobs=urllib.request.Request(url+"/jobs",headers={"User-Agent":"Badr-DevSecOps-TP6"})
with urllib.request.urlopen(jobs,timeout=30) as response:details=json.load(response)
for job in details["jobs"]:
 print("Job:",job["name"],job["conclusion"])
 for step in job["steps"]:
  if step["number"]<=8:print(" ",step["name"],"=>",step["conclusion"])
