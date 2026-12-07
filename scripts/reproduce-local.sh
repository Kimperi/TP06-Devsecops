#!/usr/bin/env bash
# Reproduire uniquement dans un cluster local personnel. Ne nettoie rien.
set -euo pipefail
CLUSTER_NAME="${CLUSTER_NAME:-tp3-badr}"
NAMESPACE=tp6-secure
mkdir -p evidence
kubectl config current-context
kubectl get nodes
git --version
docker version
helm version --short
trivy --version
python3 scripts/verify_actions.py

# Les variantes sont conservées : ne jamais les substituer silencieusement.
docker build -t tp6-web:baseline -f Dockerfile.baseline .
trivy image --no-progress --scanners vuln --format json --output evidence/image-baseline.json tp6-web:baseline
python3 scripts/summarize_scan.py evidence/image-baseline.json
docker build -t tp6-web:local .
trivy image --no-progress --scanners vuln --format json --output evidence/image-final.json tp6-web:local
python3 scripts/summarize_scan.py evidence/image-final.json
trivy image --no-progress --scanners vuln --severity HIGH,CRITICAL --exit-code 1 tp6-web:local

helm lint charts/web
helm template web charts/web --namespace "$NAMESPACE" > evidence/rendered-baseline.yaml
trivy config --format json --output evidence/config-baseline.json evidence/rendered-baseline.yaml
helm lint charts/web-hardened
helm template web charts/web-hardened --namespace "$NAMESPACE" > evidence/rendered-secure-final.yaml
trivy config --format json --output evidence/config-secure-final-full.json evidence/rendered-secure-final.yaml
trivy config --severity HIGH,CRITICAL --exit-code 1 evidence/rendered-secure-final.yaml
# Comparaison statique uniquement, cette copie ne sera jamais installée.
helm template web charts/web-weak --namespace "$NAMESPACE" > evidence/rendered-weak-final.yaml
trivy config --format json --output evidence/config-weak-final-full.json evidence/rendered-weak-final.yaml
python3 scripts/summarize_config.py evidence/config-secure-final-full.json
python3 scripts/summarize_config.py evidence/config-weak-final-full.json

kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
kind load docker-image tp6-web:local --name "$CLUSTER_NAME"
helm upgrade --install web charts/web-hardened --namespace "$NAMESPACE" \
  --set image.repository=tp6-web --set image.tag=local \
  --set image.pullPolicy=IfNotPresent --wait --timeout 120s
kubectl get deploy,pods,svc,sa -n "$NAMESPACE"
kubectl apply -f deployer-rbac.yaml
kubectl auth can-i create serviceaccounts -n "$NAMESPACE" --as=system:serviceaccount:tp6-secure:tp-deployer
if kubectl auth can-i list secrets -n "$NAMESPACE" --as=system:serviceaccount:tp6-secure:web; then
  echo 'Droit inattendu du compte applicatif' >&2; exit 1
fi
kubectl exec deploy/web -n "$NAMESPACE" -- id
kubectl exec deploy/web -n "$NAMESPACE" -- sh -c 'grep -E "^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):" /proc/1/status'
kubectl exec deploy/web -n "$NAMESPACE" -- sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token'
kubectl port-forward -n "$NAMESPACE" svc/web 8080:8080 > evidence/port-forward.log 2>&1 &
forward_pid=$!
trap 'kill "$forward_pid" 2>/dev/null || true' EXIT
sleep 2
curl -fsSI http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/
kill "$forward_pid"
wait "$forward_pid" 2>/dev/null || true
trap - EXIT
echo 'Vérifications terminées. Namespace conservé ; aucun nettoyage automatique.'
