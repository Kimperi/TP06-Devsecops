# TP6 - Pipeline CI/CD sécurisée et Kubernetes

Auteur : Badr

Date des manipulations locales : 7 décembre 2026.

Les commandes ont été exécutées dans un conteneur Kali Linux réel, sous `badr@badr`, avec le projet dans `~/tp6/project`. Le cluster Kubernetes local est `kind-tp3-badr` ; seules les ressources du namespace `tp6-secure` sont utilisées pour ce TP. Ce contexte est un laboratoire local, avec Docker Desktop comme moteur des nœuds kind.

## Résultats locaux observés

88 commandes sont enregistrées dans 30 phases. Les sorties, codes de retour et durées proviennent de sessions Bash réelles. Les résultats de scan complets et les traces se trouvent dans `evidence/`, exclu du suivi Git. Les détections initiales et les corrections ont été conservées. Aucun secret, kubeconfig ou jeton n'est nécessaire dans le dépôt. N'interpréter aucune capture ou commande locale comme une preuve d'exécution de GitHub Actions.

### Image de l’application

| Image analysée | CRITICAL | HIGH | MEDIUM | LOW | Constats totaux | CVE distinctes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline de l’énoncé, 1.27-alpine | 3 | 75 | 109 | 49 | 236 | 162 |
| Base maintenue 1.30.8 avant mise à jour Alpine | 0 | 3 | 1 | 0 | 4 | 2 |
| Image finale après mise à jour Alpine | 0 | 0 | 0 | 0 | 0 | 0 |

Le gate de la baseline retourne 1. Le premier remplacement par la base officielle maintenue, fixée par digest, laisse trois constats HIGH corrigibles : `CVE-2026-140044` sur `busybox`, `busybox-binsh` et `ssl_client`, version installée `1.37.0-r31`, corrigée en `1.37.0-r32`. Il s’agit de trois paquets affectés par une même CVE, pas de trois CVE différentes. Le gate retourne encore 1.

Le Dockerfile final conserve la base maintenue fixée par digest, effectue `apk upgrade --no-cache` pendant le build sous root, puis rétablit explicitement `USER 101`. La reconstruction et le scan donnent zéro constat dans toutes les sévérités couvertes par ce scan. Le gate final HIGH/CRITICAL retourne 0. `ignore-unfixed: false` est conservé ; aucun risque n’a été masqué au moyen d’un fichier d’ignorance.

Le digest de base est `sha256:6d0c064fead7c19190cfaefb10a39281936be40cf2420da36596c74b4ebd82fd`. La mise à jour des paquets dépend des dépôts Alpine à l’instant du build : cette recette ne garantit pas des builds identiques dans le temps. Le résultat décrit la base de vulnérabilités et les paquets observés le 7 décembre 2026. Zéro constat connu dans le périmètre analysé ne signifie pas absence de tout risque.

### Configurations Kubernetes

| Variante rendue | CRITICAL | HIGH | MEDIUM | LOW |
| --- | ---: | ---: | ---: | ---: |
| Chart fidèle à l’énoncé | 0 | 1 | 0 | 3 |
| Chart renforcé final | 0 | 0 | 0 | 2 |
| Copie affaiblie finale, jamais déployée | 0 | 0 | 2 | 2 |

L’alerte HIGH `KSV-0014` du Chart initial est corrigée par `readOnlyRootFilesystem: true`. Des volumes `emptyDir` limités autorisent les écritures nécessaires dans `/tmp`, `/var/cache/nginx` et `/var/run`. `runAsGroup` et `fsGroup` valent 101. Le namespace est ajouté explicitement aux trois objets du Chart renforcé et le rendu CI utilise `--namespace tp6-secure` ; cela retire l’alerte du rendu initial interprété comme namespace default.

Deux alertes LOW restent visibles : `KSV-0020` et `KSV-0021`, UID/GID inférieurs ou égaux à 10000. Le laboratoire conserve UID/GID 101, utilisateur non root de l’image choisie et valeur demandée par l’énoncé. Ces alertes sont documentées et ne sont pas supprimées du rapport. Un passage à un UID supérieur exigerait une validation des permissions de l’image et des volumes.

Dans la seule copie `charts/web-weak`, `allowPrivilegeEscalation` passe à true et `runAsNonRoot` à false. Le scan complet ajoute deux alertes MEDIUM (`KSV-0001`, `KSV-0012`). Le gate configuré uniquement sur HIGH/CRITICAL retourne donc 0 ; cela illustre la limite de ce seuil. Le titre de `KSV-0012` est une alerte de configuration : `runAsUser: 101` demeure présent, et aucune exécution réelle en root de cette copie n’a été démontrée. Elle n’a jamais été appliquée au cluster.

### Déploiement, HTTP et durcissement effectif

La release Helm `web`, révision 2, est déployée dans `tp6-secure` avec deux Pods Ready et zéro redémarrage au relevé. Le Service est de type ClusterIP sur TCP/8080. Un port-forward temporaire vers `127.0.0.1:8080` a permis de recevoir `HTTP/1.1 200 OK` et le contenu « Application web du tp6 ». Le port-forward a ensuite été arrêté.

Le processus nginx est exécuté avec UID/GID 101. Les vérifications de `/proc/1/status` montrent `CapEff=0000000000000000`, `NoNewPrivs=1`, `Seccomp=2`. Le ServiceAccount effectif est `web`, le jeton automatique est absent et l’écriture dans `/etc` échoue avec « Read-only file system ». Les trois volumes de travail acceptent l’écriture. Les requests sont 50m CPU et 64Mi mémoire ; les limits sont 250m CPU et 128Mi mémoire.

### Vérifications RBAC observées

| Compte et opération | Résultat |
| --- | --- |
| `get deployments -n tp6-secure identité=tp-deployer` (E3) | yes |
| `create deployments -n tp6-secure identité=tp-deployer` (E3) | yes |
| `delete namespaces identité=tp-deployer` (E3) | no |
| `create clusterroles identité=tp-deployer` (E3) | no |
| `get secrets -n tp6-secure identité=web` (E3) | no |
| `get pods -n tp6-secure identité=web` (E4) | no |
| `list secrets -n tp6-secure identité=web` (E4) | no |
| `create serviceaccounts -n tp6-secure identité=tp-deployer` (E4) | no |
| `create serviceaccounts -n tp6-secure identité=tp-deployer` (E4) | yes |

Le fichier original du Role ne permet pas de créer un ServiceAccount, malgré le texte indiquant qu’il couvre le Chart. Le test retourne no avant correction et yes après ajout ciblé de `serviceaccounts`. Le compte applicatif `web` reste sans accès aux Pods ou Secrets. L’installation Helm a utilisé l’administrateur du kubeconfig local. Les commandes `--as` vérifient l’autorisation par impersonation ; elles ne prouvent ni une authentification par jeton du ServiceAccount ni une installation Helm authentifiée avec `tp-deployer`.

## Parties du TP et réponses aux questions

### A1 - Déclencheurs et permissions minimales

Je prépare un workflow déclenché par les pull requests et les pushes sur main. Je fixe les permissions de lecture du dépôt et je désactive la persistance des identifiants du checkout.

Ce job n'a besoin ni de publier une image ni de déployer sur le cluster. Ses autorisations doivent correspondre à ces seules tâches de validation.

**Pourquoi contents: read est-il préférable à write-all ?**

La lecture suffit pour récupérer et analyser le dépôt. Une action compromise disposerait de moins de possibilités de modification du code ou des ressources GitHub. Les droits d'écriture doivent être accordés à un job précis uniquement lorsqu'une opération les exige.

**À quoi sert persist-credentials: false ?**

Le checkout ne conserve pas ses identifiants Git pour les commandes suivantes. Cela réduit leur réutilisation involontaire ou malveillante. Cette option ne retire toutefois pas à une action l'accès au contexte github.token : les permissions minimales restent nécessaires.

**Pourquoi une pull request externe est-elle une entrée non fiable ?**

Son auteur peut modifier le code, le Dockerfile, les scripts et les dépendances qui seront traités par la CI. Ces contenus peuvent déclencher du code sur le runner. Il faut éviter les secrets et les identités privilégiées, utiliser des runners isolés et ne pas promouvoir ces entrées vers un contexte de confiance sans revue.

### A2 - Épinglage des actions par commit

Pour checkout, trivy-action et setup-helm, je vérifie le dépôt officiel, la publication choisie et le commit correspondant. J'utilise chaque SHA complet dans uses et j'indique la version lisible en commentaire.

Un tag peut changer ; le SHA désigne le code précis choisi. L'épinglage réduit les modifications silencieuses de référence, sans certifier que ce code ou ses dépendances est sûr. Les versions et les preuves de correspondance figurent dans le relevé des références.

### B1 - Construction de l'image locale

Je prépare index.html et le Dockerfile, puis je construis tp6-web:local. Je relève l'identifiant et l'image de base effectivement utilisés.

La base nginx-unprivileged sert HTTP sur 8080 avec un utilisateur non privilégié. Le tag 1.27-alpine de l'énoncé est une référence initiale ancienne à analyser, pas une garantie de sécurité. La construction locale et celle de GitHub Actions utilisent des tags différents et ne prouvent pas une identité binaire des artefacts.

### B2 - Scan de vulnérabilités Trivy

Je scanne l'image construite et je conserve le rapport complet, les sévérités, les paquets et les versions corrigées. Je relève la version de Trivy ainsi que la date du scan.

La décision dépend des vulnérabilités réellement détectées. Une image ancienne peut nécessiter une mise à jour ou un remplacement. L'absence de correctif ne supprime pas le risque ; une acceptation temporaire doit être motivée et limitée dans le temps. Les nombres de CVE ne doivent être renseignés qu'à partir du rapport enregistré.

### B3 - Quality gate de l'image

Dans le workflow, je construis puis je scanne exactement tp6-web:${{ github.sha }}. Je configure le seuil HIGH,CRITICAL et exit-code: '1', avec le traitement des vulnérabilités sans correctif demandé par l'énoncé.

Le gate doit empêcher la poursuite du job lorsqu'un résultat correspond au critère bloquant. Les erreurs techniques de scan doivent aussi être examinées : un téléchargement de base en échec ne démontre pas une CVE. Le rapport local distingue les alertes totales et celles retenues par le gate.

**Que signifie un code de sortie non nul de Trivy ?**

Avec exit-code: '1', il peut signaler des résultats correspondant aux critères bloquants. Il peut également provenir d'une erreur technique, par exemple une image inaccessible ou une base non téléchargeable. Je lis donc le message et le rapport avant d'en déduire la cause.

**Pourquoi définir explicitement le seuil de sévérité ?**

Le seuil rend la règle de décision compréhensible et reproductible. Il évite de dépendre d'un défaut implicite ou d'une interprétation humaine différente à chaque exécution. Les alertes de niveau inférieur restent utiles au suivi du risque.

**Pourquoi ignore-unfixed: true ne rend-il pas les vulnérabilités sans correctif inoffensives ?**

Cette option les exclut du critère concerné ; elle ne les corrige pas. Elles restent présentes et peuvent être exploitables. Il faut les inventorier, envisager des mesures compensatoires ou une autre image, puis réévaluer la situation lorsqu'un correctif devient disponible.

**Pourquoi analyser les résultats plutôt que rechercher seulement un pipeline vert ?**

Un résultat vert dépend du périmètre, de la base, des filtres et des exclusions. Il peut masquer un risque accepté ou non détecté. Je dois comprendre les composants touchés et les corrections possibles, sans abaisser arbitrairement le seuil pour faire réussir la CI.

### C1 - Création du Chart Helm

Je crée Chart.yaml et values.yaml avec deux réplicas, l'image locale, un Service ClusterIP et les ressources CPU/mémoire demandées.

Les valeurs centralisent la configuration du déploiement. Le tag local simplifie le laboratoire, mais reste mutable. Les références d'image et les adaptations apportées après le scan doivent être cohérentes entre le build, le rendu et le déploiement.

### C2 - ServiceAccount applicatif

Je déclare le ServiceAccount web avec automountServiceAccountToken: false. Aucun droit de déploiement n'est associé à ce compte applicatif.

L'application statique n'interroge pas l'API Kubernetes. Elle n'a donc pas besoin du montage automatique d'un jeton. Le ServiceAccount d'un Pod et l'identité qui installe le Chart répondent à deux usages différents.

### C3 - Deployment et durcissement

Je relie le Deployment au ServiceAccount web et je définis un UID non nul, runAsNonRoot, le profil seccomp, l'interdiction d'escalade, la suppression des capabilities, les ressources et les sondes HTTP.

Ces contrôles réduisent les privilèges du conteneur et surveillent son état. L'UID 101 est celui retenu dans l'énoncé ; il doit rester compatible avec l'image réellement choisie. La sonde readiness détermine l'aptitude à recevoir le trafic, tandis que liveness peut conduire au redémarrage d'un conteneur défaillant.

### C4 - Service Kubernetes

Je crée un Service ClusterIP qui sélectionne app=web et expose le port configuré. Son targetPort désigne le port nommé http du conteneur.

Le Service fournit une adresse stable vers les Pods correspondants. Le lien repose sur les labels et sur le port nommé ; le nom du Deployment ne remplace pas le sélecteur.

### C5 - Validation du Chart et du rendu

Je lance helm lint, je génère rendered.yaml avec helm template, puis je scanne ce manifeste avec Trivy. Chaque alerte conservée ou corrigée doit être expliquée.

Les contrôles ont des périmètres différents et se complètent. Le Chart de départ peut encore produire des recommandations, notamment sur la racine en lecture seule. Il faut décider à partir des alertes réelles et de la compatibilité Nginx, sans supprimer les contrôles pour obtenir un résultat favorable.

**Pourquoi scanner rendered.yaml plutôt que le seul values.yaml ?**

Le rendu contient les objets Kubernetes obtenus après combinaison des templates et des valeurs. Il expose les champs réellement déclarés. values.yaml seul ne montre ni tous les paramètres ni la structure finale sur laquelle les contrôles de configuration doivent porter.

**Quel est le rôle du ServiceAccount du Deployment ?**

Il définit l'identité Kubernetes associée aux Pods pour leurs éventuels appels à l'API. Le champ serviceAccountName choisit web ; les droits sont déterminés séparément par les bindings RBAC applicables.

**Pourquoi automountServiceAccountToken: false est-il utile ?**

Il évite qu'un jeton d'accès à l'API apparaisse automatiquement dans un conteneur qui n'en a pas besoin. Cela réduit l'exposition d'un identifiant en cas de compromission. Ce paramètre ne retire pas à lui seul les autorisations RBAC et n'empêche pas un montage explicite configuré ailleurs.

**Différence entre helm lint, helm template et scan de configuration ?**

helm lint recherche les défauts de structure et de conventions du Chart. helm template produit localement les ressources rendues ; il ne remplace pas leur validation par le serveur Kubernetes. Trivy analyse ces ressources selon ses règles de sécurité. Aucun de ces contrôles ne prouve seul que l'application fonctionne une fois déployée.

### D1 - Namespace du déploiement local

Je vérifie le contexte actif et l'état du cluster avant de créer tp6-secure. Je cible explicitement ce namespace pour les commandes suivantes.

Le namespace délimite les ressources et les droits du laboratoire. Vérifier le contexte évite de déployer ou de nettoyer le mauvais environnement. La CI distante n'est pas utilisée pour joindre ce cluster.

### D2 - Chargement de l'image et installation Helm

Je relève le nom réel du cluster kind, j'y charge tp6-web:local et j'installe la release web avec Helm. Je contrôle les réplicas, les Pods, les Services et les événements.

L'image locale du moteur Docker n'est pas automatiquement disponible dans les nœuds kind. Le repository, le tag et la pullPolicy doivent correspondre à l'image chargée. L'installation est authentifiée par le kubeconfig local ; elle ne démontre pas que tp-deployer est utilisé pour se connecter.

### D3 - Test HTTP du Service

J'ouvre temporairement un port-forward local vers svc/web et je teste la réponse HTTP depuis un second terminal. J'arrête ensuite le transfert.

Une réponse HTTP réussie prouve l'accès au serveur par ce chemin local. Le port-forward n'expose pas automatiquement le Service sur Internet ; la disponibilité et les endpoints doivent être contrôlés en parallèle.

**Différencier Pod, Deployment et Service.**

Le Pod exécute un ou plusieurs conteneurs partageant leur environnement réseau. Le Deployment pilote le nombre de réplicas et les mises à jour par l'intermédiaire de ReplicaSets. Le Service fournit un point d'accès stable vers les Pods sélectionnés.

**Pourquoi le Service utilise-t-il app: web ?**

Ce sélecteur permet de retrouver les Pods destinataires indépendamment de leurs noms et de leurs IP, qui peuvent changer lors d'une recréation. Il doit correspondre aux labels réellement présents sur les Pods.

**ClusterIP rend-il le Service directement accessible depuis Internet ?**

Non. Il crée une adresse de Service interne au cluster. Un mécanisme supplémentaire serait nécessaire pour une exposition externe. Dans ce TP, port-forward établit un accès temporaire depuis le poste client.

### E1 - Séparation des identités

Je distingue web, identité des Pods applicatifs, de l'identité de déploiement modélisée par tp-deployer. Je précise également l'identité du kubeconfig qui réalise l'installation Helm.

Le compte web n'a pas à créer ou modifier les déploiements. Le compte de déploiement doit disposer des opérations nécessaires dans le seul namespace prévu. L'identité effectivement authentifiée ne doit pas être confondue avec celle évaluée au moyen de --as.

### E2 - Role et RoleBinding de déploiement

Je prépare le ServiceAccount tp-deployer, son Role et son RoleBinding. Je relève explicitement l'écart de l'énoncé : le Role ne contient pas serviceaccounts alors que le Chart crée le compte web.

La version source permet de modéliser plusieurs droits, mais ne couvre pas intégralement l'installation du Chart par tp-deployer. Si cet usage est testé, il faut ajouter les permissions nécessaires sur serviceaccounts et contrôler les autres lectures requises. Les droits sur les Secrets de Helm restent sensibles et s'étendent aux autres Secrets du namespace.

### E3 - Vérification des autorisations par impersonation

Je demande à l'API si tp-deployer peut lire et créer des Deployments, supprimer des namespaces ou créer des ClusterRoles. Je contrôle aussi les droits de web sur les Secrets et le droit de créer des ServiceAccounts absent de la version source.

Les réponses attendues pour la configuration fournie sont yes, yes, no, no et no pour les cinq tests de l'énoncé. La création de ServiceAccounts doit aussi être refusée avant correction du Role. Un échec d'impersonation du compte courant doit être distingué d'un refus de l'action évaluée.

### E4 - Comparaison avec le compte applicatif

Je compare les droits de web avec ceux de tp-deployer, notamment la lecture des Pods et la liste des Secrets. Aucun droit applicatif supplémentaire n'est nécessaire pour servir la page statique.

Dans l'état du TP sans binding supplémentaire, web ne doit pas pouvoir lire les Pods ni lister les Secrets. Les autorisations RBAC sont additives : il faut prendre en compte les autres bindings présents dans le cluster pour interpréter un résultat différent.

**Pourquoi ne pas donner cluster-admin à un compte de déploiement applicatif ?**

Ce rôle dépasse largement la gestion d'une application et permettrait à un identifiant compromis d'affecter l'ensemble du cluster. Un Role limité au namespace et aux ressources nécessaires réduit le périmètre d'action.

**Différencier Role et ClusterRole.**

Un Role définit des permissions dans un namespace. Un ClusterRole peut décrire des permissions sur des ressources de portée cluster ou des ressources namespacées. La portée effectivement accordée dépend ensuite du type de binding.

**Différencier RoleBinding et ClusterRoleBinding.**

Un RoleBinding accorde les règles d'un Role ou d'un ClusterRole dans son namespace. Un ClusterRoleBinding accorde un ClusterRole à la portée du cluster. Réutiliser un ClusterRole dans un RoleBinding n'accorde donc pas automatiquement un accès à tous les namespaces.

**Pourquoi séparer ServiceAccount applicatif et compte de déploiement ?**

Le processus web a besoin de servir HTTP, tandis que l'opérateur doit gérer des objets Kubernetes. La séparation évite qu'une compromission de l'application donne directement les droits de modifier ou redéployer les workloads.

**Les commandes --as prouvent-elles que l'identité peut s'authentifier ?**

Non. L'appel est authentifié par les identifiants courants puis évalué sous l'identité demandée si l'impersonation est autorisée. Il vérifie des autorisations, pas le fonctionnement d'un jeton de tp-deployer ni sa configuration dans Helm.

### F1 - Configuration effective du Pod

J'examine les Pods réellement créés, leur ServiceAccount, l'image, le securityContext, les ressources et les volumes. Je rapproche cette configuration du rendu Helm et des valeurs choisies.

Le manifeste final et l'état du Pod doivent confirmer l'UID non nul, runAsNonRoot, l'interdiction d'escalade, la suppression des capabilities, seccomp et l'absence de montage automatique du jeton. Vérifier la configuration ne remplace pas un contrôle de l'identité d'exécution lorsque celui-ci est réalisé.

### F2 - Requests, limits et stabilité

Je relève l'état Ready, les redémarrages et les ressources des Pods. Je retrouve requests.cpu=50m, requests.memory=64Mi, limits.cpu=250m et limits.memory=128Mi dans le Chart de référence.

Les requests participent au placement et à l'allocation des ressources. Les limits bornent leur consommation : la CPU peut être bridée et un dépassement mémoire peut conduire à un arrêt OOM. Ces valeurs nécessitent un dimensionnement et une observation en fonction de la charge réelle.

### F3 - Comparaison avec une configuration affaiblie

Je copie le Chart dans un répertoire de test, j'y affaiblis un seul contrôle, puis je rends et scanne cette copie. La version affaiblie n'est pas déployée ; le Chart sécurisé reste la référence.

L'écart doit être fondé sur les alertes effectivement émises par la version utilisée de Trivy. Passer allowPrivilegeEscalation à true donne une modification explicite et facile à comparer. Désactiver seulement runAsNonRoot tout en gardant runAsUser: 101 ne fait pas automatiquement tourner le conteneur en root et peut être interprété différemment par les règles du scanner.

**Pourquoi l'exécution en root augmente-t-elle l'impact d'une compromission ?**

Elle donne au processus des possibilités plus importantes sur les fichiers et les opérations privilégiées autorisées par l'environnement. Les namespaces, capabilities et autres contrôles limitent encore son pouvoir, mais l'exécution non root réduit une partie des possibilités d'exploitation.

**Que limite allowPrivilegeEscalation: false ?**

Cette option empêche un processus de gagner des privilèges supplémentaires lors de l'exécution de programmes, notamment via setuid. Elle agit sur no_new_privs et complète les autres restrictions ; elle ne rend pas sûre une application vulnérable.

**Pourquoi supprimer les capabilities non nécessaires ?**

Les capabilities accordent certaines opérations privilégiées sans nécessiter tous les pouvoirs de root. Les retirer réduit les fonctionnalités utilisables après compromission. Le serveur du TP n'a pas besoin de capabilities additionnelles pour écouter sur 8080.

**Requests et limits empêchent-elles tout déni de service ?**

Non. Elles encadrent certaines ressources par conteneur, mais ne couvrent pas toutes les ressources du nœud, le réseau, le stockage ou la saturation logique de l'application. Il faut aussi dimensionner, limiter les requêtes, surveiller et compléter les contrôles du cluster.

**Différence entre détecter avec Trivy et empêcher l'admission ?**

Trivy signale un écart lors d'une analyse. Le blocage en CI dépend du code de sortie et des règles du workflow ; une personne pourrait utiliser un autre chemin de déploiement. Un contrôle d'admission, par exemple Pod Security Admission ou une politique d'admission adaptée, applique la règle côté API au moment de créer ou modifier la ressource.

### G - Workflow complet et architecture de déploiement

J'assemble le checkout épinglé, l'installation explicite de Helm 3, le build de l'image du commit, le scan d'image, le lint, le rendu et le scan de configuration. Je vérifie qu'aucun marqueur SHA_COMPLET ne subsiste et que le job n'a pas de permission superflue.

Ce workflow valide sans publier d'image ni déployer sur le cluster local. Le comportement distant doit être attesté par un vrai run GitHub Actions lorsqu'il existe. Sans run, le rapport présente la configuration et les contrôles locaux comme tels. En l'absence d'image de test approuvée par l'enseignant, le cas bloquant s'explique à partir de exit-code et des traces disponibles, sans introduire d'image vulnérable dans le déploiement.

**Quelles conditions avant d'autoriser un pipeline distant à déployer ?**

Utiliser une identité fédérée à durée courte, avec des conditions strictes sur le dépôt, la branche et l'environnement ; attribuer un RBAC limité ; séparer développement, validation et production ; protéger les branches et les environnements avec les approbations nécessaires ; isoler et maintenir les runners ; limiter les secrets et les sorties réseau ; journaliser les opérations et prévoir la révocation. Le pipeline doit aussi déployer l'artefact effectivement validé et vérifier son identité.

### H - Étude de cas : action tierce compromise

J'analyse le scénario théorique d'une action compromise qui s'exécute sur un runner partagé avec des droits de publication, un secret cloud et une identité Kubernetes trop privilégiée. Cette analyse ne constitue pas un incident observé dans le laboratoire.

L'impact dépend des jetons et secrets accessibles, de la portée du runner et des droits Kubernetes réels. Une action lancée dans un job profite de sa confiance et de ses accès ; les permissions minimales, l'isolation et la séparation des identités limitent ce transfert.

**Quelles frontières de confiance ont été franchies ?**

Du code tiers a été exécuté dans le contexte de confiance du job ; il peut accéder aux capacités du runner, puis aux identifiants disponibles. Les frontières vers GitHub, le registre, le cloud et Kubernetes deviennent atteignables selon les permissions accordées. Le partage du runner peut aussi relier des projets ou environnements qui auraient dû rester isolés.

**Quels dommages pour le dépôt, le registre et le cluster ?**

Selon les droits, l'attaquant pourrait altérer des ressources GitHub, publier ou remplacer des images autorisées, consulter des données accessibles et modifier des workloads Kubernetes. Un secret cloud expose aussi les ressources qu'il autorise. Il faut établir les permissions réelles avant d'affirmer qu'une modification particulière était possible.

**Quelles mesures du chapitre réduisent la probabilité ou l'impact ?**

Vérifier et épingler les actions, limiter le token GitHub à la lecture, éviter les secrets inutiles, séparer les identités, restreindre le RBAC au namespace et durcir les Pods. Les scans et les gates réduisent certains défauts connus, mais ne constituent pas une analyse exhaustive de tout code malveillant.

**Pourquoi un compte de déploiement limité réduit-il le rayon d'impact ?**

Une identité limitée aux ressources nécessaires dans tp6-secure ne possède pas directement les droits d'administrer les autres namespaces ou de créer des rôles de portée cluster. Elle reste sensible dans son namespace : modifier un Deployment ou lire des Secrets peut déjà permettre des actions importantes.

**Quelles mesures immédiates prendre ?**

Suspendre les exécutions concernées et isoler le runner ; préserver les traces ; révoquer les jetons et faire tourner les secrets exposés ; identifier les accès et les modifications dans les journaux GitHub, du registre, du cloud et de Kubernetes ; remplacer le runner par un état sain ; reconstruire et redéployer depuis des références contrôlées. Vérifier la persistance et l'intégrité avant de rétablir les accès.

## Workflow distant et limites des preuves

Le workflow final utilise les SHA vérifiés des actions officielles, `contents: read`, `persist-credentials: false`, Helm 3.22.2 et Trivy 0.77.0. Il construit et scanne le même tag `tp6-web:${{ github.sha }}`, puis rend et scanne le Chart renforcé. Les gates image et configuration bloquent HIGH/CRITICAL avec exit-code 1. Aucune publication d’image ni connexion distante au cluster n’est configurée.

Le workflow a réellement été exécuté sur GitHub Actions après le push du commit `375ad72bae28fff3866e892172ee03123fb3f918`. Le [run 47910711277](https://github.com/Kimperi/TP06-Devsecops/actions/runs/47910711277) s’est terminé avec **success** : checkout, installation Helm, construction, scan d’image, lint, rendu et scan de configuration ont réussi. Le run a commencé le 7 décembre 2026 à 20:22:54 UTC et s’est terminé à 20:23:35 UTC. Les constructions CI et locale utilisent la même recette, sans preuve d’identité binaire entre leurs artefacts. Les métadonnées publiques vérifiées sont dans `security/github-ci-summary.json`.

## Nettoyage et conservation des preuves

Après préservation des preuves, la réalisation a été reprise dans le véritable terminal graphique XFCE de Kali le 8 décembre 2026 : **69 commandes et 48 captures natives**, avec les retours observés. Le port-forward a été arrêté ; `helm uninstall web -n tp6-secure` puis `kubectl delete namespace tp6-secure` ont été exécutés. La vérification finale renvoie `NotFound`, résultat attendu. Le cluster local et le namespace du TP3 sont conservés.

## Sources

- Énoncé TP6 fourni, 12 pages
- [GitHub - Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)
- [actions/checkout - Releases](https://github.com/actions/checkout/releases)
- [aquasecurity/trivy-action - Releases](https://github.com/aquasecurity/trivy-action/releases)
- [Azure/setup-helm v5.1.0](https://github.com/Azure/setup-helm/releases/tag/v5.1.0)
- [Helm 3 - helm lint](https://helm.sh/docs/v3/helm/helm_lint/)
- [Helm 3 - helm template](https://helm.sh/docs/v3/helm/helm_template/)
- [Trivy - CLI image](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/)
- [Trivy - Misconfiguration scanning](https://trivy.dev/docs/latest/scanner/misconfiguration/)
- [Kubernetes - RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes - User impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation)
- [NGINX - Image unprivileged officielle](https://github.com/nginx/docker-nginx-unprivileged)

Les versions, SHA et URL de vérification sont également conservés dans `security/action-pins.json` et `security/base-image.json`.
