# TP6 - Pipeline CI/CD sécurisée

Projet exécuté localement à partir de l'énoncé fourni le 7 décembre 2026. Les résultats sont consignés
dans REPORT.md et dans les preuves du compte rendu final.

## Variantes conservées

- Dockerfile.baseline conserve exactement la recette nginxinc/nginx-unprivileged:1.27-alpine.
- Dockerfile final utilise nginx/nginx-unprivileged:1.30.8-alpine fixé par digest,
  met à jour les paquets Alpine pendant le build puis restaure USER 101.
  Dockerfile.maintained-before-os-update conserve le premier remplacement avant
  correction des trois constats HIGH BusyBox. Les inventaires sont conservés.
- charts/web est le Chart fidèle à l'énoncé.
- charts/web-hardened conserve ces contrôles et ajoute readOnlyRootFilesystem,
  runAsGroup et fsGroup 101, et des volumes emptyDir limités pour /tmp,
  /var/cache/nginx et /var/run. Les volumes sont inscriptibles pour nginx sans
  rendre le filesystem racine inscriptible. Le fonctionnement de nginx et les
  écritures dans ces trois volumes ont été vérifiés au déploiement réel. Le namespace
  est explicite dans les objets et dans le rendu CI.
- Le workflow contrôle charts/web-hardened, qui doit également être le Chart
  installé localement pour comparer les mêmes paramètres.

## Correction RBAC de l'énoncé

deployer-rbac-original.yaml conserve les règles publiées. Le texte annonce un Role
adapté à Deployment, Service et ServiceAccount, mais sa liste core ne contient
que services et configmaps. deployer-rbac.yaml ajoute serviceaccounts à cette
liste, avec les mêmes verbes, pour couvrir l'objet ServiceAccount du Chart.
Ce Role reste limité au namespace tp6-secure. Les droits sur les Secrets sont
sensibles ; ils servent au stockage des releases Helm et ne doivent pas être
interprétés comme une isolation entre les différents Secrets du namespace.
Le compte applicatif web ne reçoit aucun RoleBinding.

## CI et qualité

Le workflow est déclenché sur pull_request et push de main, avec contents: read
et persist-credentials: false. Il n'utilise pas pull_request_target. Les actions
officielles sont épinglées par SHA complet avec leur version en commentaire.
Helm 3.22.2 et Trivy 0.77.0 sont fixés explicitement.
Le tag construit et scanné est identique : tp6-web:${{ github.sha }}.
Les scans image et configuration bloquent sur HIGH ou CRITICAL (exit-code 1).
ignore-unfixed est false : aucune exclusion systématique des vulnérabilités sans
correctif, aucun fichier d'ignorance ou contournement du quality gate.
Un échec doit être analysé puis corrigé ou documenté avant toute acceptation.

Le pipeline ne publie pas d'image et ne se connecte pas au cluster local.
La construction locale et la construction CI utilisent le même Dockerfile,
mais ne prouvent pas l'identité binaire de leurs deux images.

## Ordre de travail

1. Scanner la recette et le Chart initiaux, conserver les résultats.
2. Corriger la recette si nécessaire, rendre et scanner le Chart durci.
3. Construire tp6-web:local, puis charger explicitement l'image dans kind.
4. Créer tp6-secure, installer charts/web-hardened avec Helm et vérifier Ready.
5. Tester le Service, les droits par impersonation et le durcissement effectif.
6. Dans une copie uniquement, scanner un Chart affaibli sans le déployer.
7. Conserver les preuves, puis nettoyer seulement les ressources de ce TP.

La version originale du Role est conservée pour la comparaison ; ne pas
appliquer simultanément les deux fichiers RBAC. Ne pas déployer une variante
affaiblie ni une image de test vulnérable sur le cluster.

## Résultats locaux du 7 décembre 2026

Image initiale : 3 CRITICAL et 75 HIGH ; image finale : zéro constat connu dans
le scan enregistré, gate HIGH/CRITICAL réussi. Chart final : 2 LOW documentés
(UID/GID 101), aucun MEDIUM/HIGH/CRITICAL. Copie affaiblie : 2 MEDIUM de plus,
jamais déployée ; son gate limité à HIGH/CRITICAL reste logiquement à zéro.
Release web révision 2 : 2/2 Ready, HTTP200, UID101 et jeton absent.
L'installation Helm utilise le kubeconfig local ; les contrôles tp-deployer sont
effectués par impersonation. Le namespace reste présent pour les preuves finales.
Le statut du vrai run distant doit être ajouté séparément ; ces preuves sont locales.

`scripts/reproduce-local.sh` fournit l'ordre de reconstruction et de vérification.
`security/local-scan-summary.json` contient les résultats résumés ; les rapports
et traces détaillés de `evidence/` sont exclus de Git. Les vulnérabilités non
corrigées ne sont pas ignorées (`ignore-unfixed: false`).

## Exécution GitHub Actions vérifiée

Le [workflow Secure CI](https://github.com/Kimperi/TP06-Devsecops/actions/runs/47910711277) a réellement terminé avec succès sur le commit `375ad72bae28fff3866e892172ee03123fb3f918`. Les métadonnées vérifiées figurent dans `security/github-ci-summary.json`.

La reprise du laboratoire dans le terminal graphique Kali a produit 69 commandes et 48 captures natives pour le compte rendu. Après sauvegarde des preuves, la release et le namespace TP6 ont été nettoyés.
