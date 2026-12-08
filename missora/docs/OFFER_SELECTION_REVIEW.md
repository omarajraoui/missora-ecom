# Sélection rigoureuse des offres pour Omar

Analyse du 5 novembre 2026. Objectif : une très bonne mission freelance d’ici début décembre 2026, depuis Paris, avec environ trois ans d’expérience.

## Conclusion principale

Missora doit d’abord mieux distinguer **mission accessible**, **mission intéressante** et **information vérifiée**. Ajouter des sources sans améliorer ces trois points augmentera surtout le bruit. Aujourd’hui, plusieurs mots techniques communs suffisent à faire remonter un poste dont le vrai métier, le niveau ou le contrat ne convient pas.

Je commencerais par une courte liste à vérifier : **Java/GraphQL chez FreelanceRepublik, Java/TypeScript et IA chez Atlanse, DevOps chez Mantra, Backend Java chez INOV**. Aucune ne peut être déclarée définitivement « excellente et accessible » avec les seules données actuelles : budget, niveau, présence, ouverture ou date de démarrage restent partiellement inconnus.

Les premières corrections devraient porter sur les contradictions de contrat, les compétences réellement centrales, les exigences de spécialiste et les exclusions prématurées de titres. Puis il faut conserver les offres rejetées avec leur motif pour mesurer les missions perdues.

## 1. Ce qui a réellement été vérifié

- Lecture des instructions du dépôt, du plan et des fichiers demandés : `data/search_profile.json`, `data/truth.json`, `src/opportunity_fit.py`, `src/scraper/__init__.py`, `src/french_jobs.py`, `src/resolver.py`, `scan_jobs.py`. Lecture complémentaire de `src/search_profile.py`, `src/remote_jobs.py`, `src/offer_lifecycle.py`, `src/curated_offers.py` et des chemins de requalification dans `server.py`.
- Code observé au commit `9a9cb24`. L’application a évolué depuis l’audit UX : cette analyse utilise cet état, pas les anciennes règles supposées.
- Fichier réel : `data/scan_results.json`, date de scan enregistrée `2026-11-05T13:54:19.624324`, **78 offres**. Empreinte SHA-256 : `06437e69a1d4dfb70f30e767e19407b1aba04e1dc9f93143c4466e44d7c83c93`.
- Requalification des 78 offres **sur des copies en mémoire**, avec le profil de recherche actuel. Aucun appel au scanner, au résolveur réseau, à un LLM ou à une génération de documents.
- Lecture hors ligne de 38 fichiers HTML déjà présents dans `data/source_cache/` : 26 sont reconnus par le parseur de catalogue Free-Work, représentant 334 URLs distinctes. Ces caches peuvent venir de plusieurs collectes et ne constituent pas le journal exhaustif du dernier scan.
- Relecture détaillée d’un échantillon choisi pour couvrir bonnes pistes, spécialités mal reconnues, contradictions et exclusions. Il n’est pas aléatoire : je ne transforme pas ses erreurs en taux global de précision.
- Consultation web des documentations et conditions officielles des sources envisagées. Aucun compte connecté, clé d’API testée, demande de partenariat envoyée ou annonce actualisée sur les sites des recruteurs.

**Limite essentielle :** une annonce dans le fichier n’est pas la preuve qu’un recruteur recrute encore, accepte le profil ou offre le tarif haut de sa fourchette. Les verdicts ci-dessous sont des décisions de présélection, pas des promesses d’embauche.

### État du stock

| Indicateur du fichier | Résultat | Conséquence |
|---|---:|---|
| Sources présentes après filtrage | Free-Work 63, France Travail 8, Himalayas 6, FreelanceRepublik 1 | 81 % du stock dépend de Free-Work ; vérifier sa voie d’accès avant d’augmenter le volume. |
| Niveau demandé strictement positif | 5/78 | Pour 73 offres, zéro ou absence ne démontre pas l’accessibilité. |
| Champ rémunération non vide | 38/78 | Mélange de devises ; ce n’est pas 38 TJM euros comparables. |
| TJM minimum structuré non nul | 36/78 | Plus de la moitié du stock reste sans TJM exploitable. |
| Durée structurée non vide | 61/78 | Présence du champ ne garantit pas sa cohérence avec le texte. |
| Entreprise renseignée | 70/78 | Le champ désigne souvent un intermédiaire, pas le client final. |
| Client final / démarrage / jours de présence structurés | 0/78 pour chacun de ces champs | Une partie existe dans le texte, mais ne participe pas proprement à la décision. |
| Modalité de télétravail renseignée | 64/78 | « Hybride » ne donne ni l’adresse ni le nombre de jours. |
| Résolution enregistrée | 64 resolved, 8 unresolved, 6 blocked | 62 des 64 resolved portent néanmoins la mention « compte requis ». Ce taux ne mesure pas un accès direct testé au formulaire. |

Les statuts sauvegardés donnent 29 B (`strong`), 49 C (`review`), aucun A. La requalification avec le profil actuel donne **33 B, 45 C, aucun A**, sans exclusion supplémentaire. Les priorités numériques changent aussi. Exemple : BEEZEN #64 passe de 68 enregistré à 98 recalculé ; ATRIS #77 a `rate_low=false` dans le fichier alors que le profil actuel détecte bien le TJM bas à 100 €. Il faut versionner le profil et les règles avec chaque verdict pour expliquer ces différences ; elles ne prouvent pas à elles seules un défaut de l’API actuelle, qui requalifie les offres (`server.py:45`).

Les compteurs par source totalisent 634 éléments récupérés avant le stock final. Ce ne sont pas nécessairement 634 missions uniques. On ne peut pas attribuer leur diminution aux seules exclusions, faute de journal des doublons et des rejets.

## 2. Les bonnes missions pour ce profil

### Définir « bonne » à partir des preuves

Les preuves les plus solides de `data/truth.json` concernent Java/Spring Boot, React/TypeScript, GraphQL, les pipelines GitLab, les conteneurs/OpenShift et l’automatisation, avec expérience bancaire, applications des JO et intégration RAG/LLM. Cela soutient d’abord des missions de **développement Java/fullstack, intégration IA et DevOps orienté livraison/automatisation**. Cela ne prouve pas automatiquement une expertise de sécurité Kubernetes, d’administration de stockage, de Shopify, de tests Playwright ou de machine learning de recherche.

Le profil de recherche sert à chercher, pas à inventer des preuves : Azure et Django sont déclarés maîtrisés dans `search_profile.json` mais ne sont pas étayés dans les expériences/compétences de `truth.json` consultées. Prometheus, Grafana et MongoDB figurent dans les preuves et dans les « notions » du profil de recherche. Il faut faire valider ce niveau par Omar, compétence par compétence. Le code actuel mélange les deux sources dans la liste des compétences « attestées » (`src/opportunity_fit.py:244`). Une compétence de recherche peut ouvrir une piste ; elle ne doit pas certifier une autonomie non documentée.

Paris/hybride compatible et télétravail depuis la France sont prioritaires. Lyon/Lille sont acceptés par certaines règles, mais une mission longue ailleurs peut aussi justifier une relocalisation selon le plan. La relocalisation doit être une décision explicite avec durée et coût, pas une exclusion par simple absence de ville dans une liste. Le plan conserve aussi une voie formateur technique, avec horaires à vérifier.

### Échantillon réel : pistes prioritaires

Les numéros sont les `id` du fichier. « B » désigne le statut sauvegardé, pas une validation indépendante. Les passages cités proviennent des données locales fournies ; les liens d’annonces n’ont pas été revérifiés en ligne pendant cette analyse.

| Offre réelle et preuve | Classement observé | Mon verdict et vérification nécessaire |
|---|---|---|
| **#1 — Java/GraphQL, FreelanceRepublik**, Paris. Java, Spring Boot, GraphQL, PostgreSQL ; présence prévue 1–2 jours/semaine et durée au moins jusqu’à fin 2027 dans le texte. `data/scan_results.json:1299`, [annonce](https://www.freelancerepublik.com/missions/developpeur-java-graphql-7f0eb2a1). | B ; priorité enregistrée 55. | **Meilleure piste de développement à qualifier immédiatement.** Preuves de stack particulièrement fortes. Demander TJM, niveau réellement exigé, démarrage et état du recrutement. Architecture hexagonale et Java 17/21 sont à discuter sans prétendre à une maîtrise absente du CV. La durée et la présence déjà écrites doivent devenir structurées. |
| **#75 — Backend Java/TypeScript, projets IA, Atlanse**, IDF hybride, 400–550 €/j. Le travail combine backend Java, TypeScript, SQL et applications utilisant des modèles IA. `data/scan_results.json:1113`, [annonce](https://www.free-work.com/fr/tech-it/job-mission/developpeur-java-kotlin-groovy-scala/developpeur-backend-java-typescript-projets-ia-f-h). | B ; 56 enregistré, 86 recalculé. | **Très bonne cohérence technique.** Demander client, adresse, présence, autonomie, tarif proposé pour ce profil et démarrage. Les « 3 ans » du champ durée ne sont pas démontrés par le texte fourni : à confirmer, pas à confondre avec l’expérience. |
| **#5 — DevOps, Mantra**, Paris hybride, 350–550 €/j, 12 mois annoncés. Obligatoires : Kubernetes, Ansible, GitLab ; plusieurs autres outils seulement appréciés. Première offre après #57 dans le fichier. | B ; parmi les premières du tri actuel. | **Bonne piste DevOps de livraison.** Les exigences obligatoires recoupent des preuves réelles. Vérifier profondeur d’administration de plateforme, part du run, astreintes, niveau et montant réellement proposé. Le texte indique CDI/Freelance : faire confirmer la voie indépendante. |
| **#19 — Backend Java, INOV**, IDF hybride, 400–440 €/j, 3 mois annoncés. Java 21+/Spring Boot, API REST, tests et travail en SAFe. `data/scan_results.json:886`, [annonce](https://www.free-work.com/fr/tech-it/job-mission/developpeur-java-kotlin-groovy-scala/developpeur-backend-java-87). | B ; 58 enregistré, 88 recalculé. | **Bonne piste accessible à confirmer.** Plus cohérente qu’un poste de spécialiste sécurité. Vérifier si l’expérience SAFe est impérative, les attentes sur Kafka listé, le renouvellement et le délai d’entretien. Ne pas transformer une expérience Agile en expérience SAFe inventée. |
| **#57 — DevOps, Freelance.com**, Paris hybride, 400–600 €/j. Le texte annonce plusieurs populations, dont 0–3 ans, et Linux/Ansible/GitLab/Docker/Terraform. | B ; tout en haut du fichier et du recalcul. | **Bonne piste si le besoin junior existe réellement.** Demander la fiche et le budget du segment 0–3 ans. Ce catalogue de niveaux peut être une recherche générique de vivier ; ni mission ferme ni plafond à 600 € ne sont acquis. |

Ces cinq pistes méritent une courte qualification avant génération d’un CV. La priorité entre elles dépendra davantage du besoin confirmé, du tarif accessible et du calendrier que de quelques points de mots-clés supplémentaires.

### Offres mal classées ou à déprioriser

| Offre et preuve | Problème observé | Décision rigoureuse |
|---|---|---|
| **#64 — BEEZEN, DevOps Cloud/Kubernetes**, 450 €/j, Montreuil. Le texte demande un ingénieur DevOps **confirmé**, microservices et orchestration avec ArgoCD. `data/scan_results.json:189`. | B et **98** au recalcul, malgré un niveau non établi. Le motif dit seulement expérience non précisée. Le détecteur de séniorité ne couvre pas bien « Ingénieur DevOps confirmé ». | Piste technique plausible, mais **vérifier le niveau avant de la mettre devant Java/GraphQL**. « Confirmé » ne prouve pas à lui seul une exclusion, mais ne doit pas disparaître du résumé. |
| **#66 — WorldWide People, DevOps OpenShift**, 400–610 €/j, Bezons. Administration OCP en production, upgrades, operators/OLM, stockage/CSI, réseau, Istio ; rôle de référent GitOps. `data/scan_results.json:342`. | B, 96 recalculé. Beaucoup de technologies partagées masquent la profondeur d’exploitation demandée et des compétences centrales non évaluées. | **Spécialiste plateforme, pas priorité automatique.** Vérifier si Omar peut prouver cette administration ; sinon écarter pour ce besoin précis. Connaître OpenShift comme environnement de déploiement ne suffit pas. |
| **#73 — KEONI, sécurité conteneurs/OpenShift N4**, 400–650 €/j. Expert sécurité et référent ; hardening control plane, CIS, OPA/Kyverno, SIEM. `data/scan_results.json:819`. | B, 88 recalculé ; gaps limités à des informations manquantes. | **Faux positif de compatibilité.** L’expérience DevSecOps du CV ne démontre pas ce rôle expert. Retirer de la liste à traiter en premier, sauf nouveau besoin d’un niveau différent confirmé par le recruteur. |
| **#67 — SYNAPSYS, Automaticien Playwright/TypeScript**, 450–550 €/j. Automatisation de tests au cœur du métier ; 3–5 ans idéalement dans développement/tests/Quality Engineering. `data/scan_results.json:408`. | B, 93 recalculé. TypeScript et CI/CD donnent une bonne note, mais Playwright/automatisation de tests à cette profondeur ne sont pas attestés. | **Faux positif de spécialité**, malgré une expérience totale possiblement acceptable. À étudier seulement si le client accepte une transition explicite depuis le développement ; pas de CV prétendant déjà maîtriser Playwright. |
| **#2 — Moovv, Developer**, étiquette France/full remote. Le texte parle d’un Medior/Senior Web Developer, Shopify Online Store 2.0 et e-commerce. `data/scan_results.json:1243`. | B, alors que le cœur Shopify et la séniorité ne sont pas correctement remontés. | **Faux positif net pour la courte liste.** Des mentions React/TypeScript ne suffisent pas. Besoin Shopify et niveau à contrôler ; aucune priorité en l’état. |
| **#62 — INGENIANCE, DevOps .NET/Python**, étiquette Freelance. Le texte précise un recrutement en **CDI cadre**. `data/scan_results.json:4843`. | Conservée en C ; le détecteur de CDI vise surtout le début du titre. | **Contradiction de contrat vérifiée dans le texte.** Suspendre toute candidature freelance tant que cette modalité n’est pas confirmée. C’est plus décisif qu’un bonus Python ou DevOps. |
| **#95 — Front Angular/TypeScript**, 350–410 €/j. La description dit majoritairement Angular, backend Java ponctuel. `data/scan_results.json:4206`. | C, mais reste visible avec un score historique 100. | **Écarter ce besoin central Angular** pour le profil actuel, sauf périmètre réellement changé. TypeScript et un peu de Java ne compensent pas le framework principal absent. |
| **#77 — ATRIS, Ansible/Python IaaS**, 100 €/j et 10 jours dans les champs. `data/scan_results.json:1551`. | B sauvegardé avec TJM bas non signalé ; C avec alerte lorsque le profil actuel est appliqué. | **Anomalie économique à résoudre avant candidature.** Ne pas traiter 100 € comme une bonne mission, ni supposer que c’est une faute de saisie. Demander tarif, unité et durée. |
| **#78 — AWX/Ansible, Signe+**, 490–700 €/j, 12 mois. AWX et administration infrastructure/stockage sont indispensables. | B. | **Conditionnelle**, pas prouvée : AWX n’est pas simplement synonyme d’Ansible. Demander si un profil automatisation peut monter en compétence et quel est le périmètre stockage/run. |
| **#3 — Lifelancer, Backend Engineer**, France en champ, Vienna/Austria dans le texte. `data/scan_results.json:1497`. | C avec avertissement de lieu. | **Bon traitement actuel de l’incertitude.** Conserver hors A ; vérifier pays réellement autorisés et indépendance depuis la France. Le lien enregistré est bloqué, ce qui n’est pas une preuve de fermeture. |

### Offres retirées à tort de la revue : preuves hors ligne

Le fichier final ne contient pas les rejets. J’ai donc examiné des offres absentes mais présentes dans les catalogues déjà en cache. Une absence seule ne prouve jamais une exclusion injustifiée : elle peut venir de l’âge, d’un doublon ou d’une autre collecte.

Deux cas permettent néanmoins de reproduire des portes d’entrée trop strictes. Rejeu local : `refresh_age`, `prepare_opportunity`, `score_offer`, puis `qualify_offer` avec le vrai profil. Aucun appel réseau. Les variantes de règles ci-dessous ont uniquement existé dans des dictionnaires en mémoire.

| Offre absente et preuve | Rejeu actuel | Ce que cela démontre |
|---|---|---|
| **Consultant devsecops : kubernetes, docker — Gamme solutions**, Paris, 450 €/j, 3 mois, âge recalculé 6 jours. CI/CD, scans Docker, SonarQube, GitLab ; aussi audits/pentests et Checkmarx. [Annonce](https://www.free-work.com/fr/tech-it/job-mission/ingenieur-securite/consultant-devsecops-kubernetes-docker). Cache `data/source_cache/03684c16aa173ab98fffc9976903a67c789ec6bb173c85dbb1245b946add9362.html`. | Score historique 100, puis **exclude : métier visé absent du titre**. Ajouter seulement l’alias `devsecops` au profil en mémoire donne **review**, avec manque Checkmarx et conditions à confirmer. | **Faux négatif certain de la file à examiner**, pas mission certainement gagnable. DevSecOps est cohérent avec les objectifs ; sa spécialité sécurité doit ensuite être évaluée. Le rejet lexical court-circuite cette évaluation. |
| **Intégrateur Systèmes Linux & Tests — Ansible, CI/CD — Lùkla**, Val-d’Oise, hybride, âge 22 jours. Intégration de systèmes, tests, haute disponibilité, déplacements internationaux ; durée affichée 3 ans, tarif absent. [Annonce](https://www.free-work.com/fr/tech-it/job-mission/administrateur-systeme-linux/integrateur-systemes-linux-tests-ansible-ci-cd-h-f). Cache `data/source_cache/05452e435140c7bf00a099a70589a9046291747a32ced6a9a358a12450b65aa2.html`. | Score historique 88, puis rejet du titre. Avec alias `integrateur`, deuxième rejet : lieu incompatible. Ajouter aussi `val-d’oise` à la liste de lieux dans le dictionnaire de test donne **review**. | **Deux obstacles artificiels à la revue** : titre adjacent au DevOps et département francilien non reconnu. Il faut demander ville, déplacements, niveau Linux et TJM. Je ne la déclare pas supérieure aux cinq pistes prioritaires. |

Contre-exemple important : **DevSecOps/OpenShift — STORM GROUP**, absent et rejeté sur le titre, exige dans son texte 4–8 ans et une expertise sécurité impérative. Son exclusion finale est cohérente malgré un premier motif trop lexical. Ajouter des synonymes sans évaluer le niveau recréerait un faux positif.

**Je n’ai pas prouvé qu’une mission excellente, ouverte et immédiatement gagnable avait été perdue. J’ai prouvé que deux pistes réelles sont écartées avant les bonnes questions.** Impossible de chiffrer les faux négatifs globaux sans conserver les rejets de chaque étape, notamment ceux de collecte.

## 3. Pourquoi le tri se trompe

| Mécanisme vérifié dans le code | Faux positifs / faux négatifs | Correction à proposer |
|---|---|---|
| Titres reconnus par mots entiers ; absence de `devsecops` et `integrateur` dans la liste logicielle (`src/search_profile.py:36`, `src/opportunity_fit.py:205`). | Perte de pistes cohérentes, alors que des postes contenant « engineer » très éloignés passent. | Alias de familles de métiers, puis lecture du contenu. Titre ambigu → revue, pas exclusion définitive. |
| « senior », « confirmé », « expérimenté » bloqués dans le titre ; détection beaucoup plus étroite dans le corps (`opportunity_fit.py:208`, `:328`). | Deux besoins équivalents peuvent être rejetés ou promus selon leur formulation. KEONI et Moovv passent trop bien ; un confirmé à trois ans peut être perdu. | Identifier rôle, autonomie et minimum réel dans l’ensemble de la fiche ; distinguer senior explicite, confirmé ambigu et souhait. Garder l’exclusion des besoins réellement seniors. |
| Liste finie de manques ; deux technologies de titre ou trois manques dans les requirements peuvent suffire à exclure (`:266`, `:283`, `:330`). | Ignore Shopify, AWX, ArgoCD, Playwright ou le hardening comme cœur du poste ; peut punir une simple liste d’outils optionnels. | Extraire les exigences centrales avec leur caractère obligatoire/souhaité. Un outil principal absent pèse plus que trois détails optionnels. |
| Compte des compétences communes, en mélangeant titres, texte et tags (`:244`). | Kubernetes, Python, TypeScript compensent trop facilement un autre métier. | Relier chaque exigence à une preuve précise et à une profondeur : usage, exploitation autonome, expertise/référent. Aucun bonus de quantité ne rachète un blocage central. |
| Calcul historique avec plafond par défaut de deux ans, extraction d’expérience et retours `-1` ; `search_all` garde néanmoins l’offre avec score zéro puis la requalifie (`scraper/__init__.py:502`, `:531`, `:2347`). | Règles concurrentes et mutations de `experience_min`. Un score 0 n’est pas une absence de pertinence. Les scores sauvegardés dépassent parfois 100 : trois offres du stock sont à 110 via les bonus junior après normalisation. | Un seul moteur de décision versionné ; distinguer données extraites et verdict. Le score technique historique ne doit plus servir de seuil universel. |
| Meilleur TJM de la fourchette utilisé pour savoir si le tarif est bas (`opportunity_fit.py:165`). Le parseur de salaire ne démontre pas toujours l’unité journalière (`:105`). | Un intervalle dont le bas est sous le seuil peut sembler satisfaisant ; devise ou unité ambiguë mal interprétée. | Currency + unité + minimum/maximum + montant accessible au candidat. Si la fourchette traverse le seuil : négociation à confirmer. |
| Pas de blocage systématique d’un CDI mentionné dans la description ; la contradiction titre/étiquette n’est qu’un cas particulier (`:183`). | Faux freelance #62. | Conserver les deux preuves et demander confirmation ; si CDI exclusivement confirmé, écarter. Une annonce CDI/Freelance n’est pas automatiquement un CDI exclusif. |
| Ville acceptée par sous-chaîne ; liste francilienne incomplète (`:230`, `search_profile.py:49`). | Val-d’Oise exclu ; autres villes de relocalisation ignorées. Full remote parfois confondu avec éligibilité France. | Département/région/pays, adresse de présence et pays contractuellement acceptés séparés. Revue des lieux flous ; relocalisation sur décision d’Omar. |
| Certaines sources sont réputées directes : leur nom évite un gap de vérification d’ouverture (`:316`). | Un B ou même futur A peut reposer sur une marque de source plutôt que sur une vérification récente. | Séparer pertinence et confiance. L’état de candidature vient d’une observation datée, pas du domaine seul. |
| Le résolveur accepte certains domaines ATS sans lire la page et considère une page générique sans bouton comme finale (`resolver.py:172`, `:301`). Cache de succès sept jours (`:33`). | « resolved » ne prouve ni offre ouverte, ni formulaire disponible, ni absence de compte. | Distinguer destination connue, page lisible, formulaire trouvé, compte requis et ouverture vérifiée. Revérifier les meilleures offres avant envoi via accès autorisé. |
| Catalogue limité à deux pages par compétence, détail FreelanceRepublik préfiltré puis limité à 20 ; Himalayas première page seulement (`french_jobs.py:95`, `:135`, `remote_jobs.py:23`). | Perte potentielle avant le scoring ; aucun rejet final ne peut l’expliquer. | Pagination et arrêt traçables dans les limites du flux autorisé ; mesure de couverture ; jamais contourner une limite de service. |
| `scan_jobs.py:75` ajoute des offres manuelles après la sélection ; `:121` marque les offres conservées comme vues à l’heure du scan. | Différence entre date de vérification manuelle et nouvelle observation réelle ; statut d’ouverture surestimé. | Faire passer toutes les provenances par les mêmes contrôles. Séparer observée en collecte, relue par Omar et revalidée par recruteur. |

Le rejet d’annonces citant LATAM ou UTC+7/8/9 n’exige pas toujours une phrase d’obligation (`opportunity_fit.py:214`). Une équipe internationale mentionnée dans une présentation pourrait être confondue avec une résidence imposée. **Risque de code identifié, sans faux négatif réel démontré ici.** Même prudence pour les négations et les compétences « appréciées », actuellement reconnues par un petit nombre d’intitulés de section.

## 4. Les informations à obtenir avant de postuler

Chaque fait devrait avoir une valeur, une source, un court extrait justificatif, une date et un état : **confirmé / annoncé / inféré / inconnu / contradictoire**. Un champ manquant ne vaut ni zéro expérience ni réponse favorable.

| Information | Priorité et méthode d’obtention | Règle de décision proposée |
|---|---|---|
| **Besoin réel et niveau** | Lire la fiche complète autorisée ; séparer expérience totale, expérience sur l’outil central et posture de référent. Demander au recruteur : « Le besoin est-il accessible à un profil d’environ trois ans, avec ces réalisations précises ? » | Jusqu’à trois ans : compatible sur le niveau, pas sur tout le poste. Quatre/cinq ans : exception du plan si souhaités et stack centrale couverte, ou formateur technique ; au-delà de cinq ans et besoin réellement senior : écarter. Ne pas convertir une plage multi-niveaux en minimum universel. |
| **Contrat** | Lire corps + champ structuré + modalité exacte acceptée pour un indépendant basé en France. | Contradiction CDI/freelance non résolue : pas d’envoi automatique ni A. CDI exclusif : exclure pour Omar. |
| **TJM, devise, unité, commission** | Champs de l’API ou de la fiche ; budget proposé à ce profil par le recruteur, frais et commission inclus ou séparés. | Le seuil enregistré est **300 €/j**. Ce n’est pas une preuve de « très bonne mission ». Une cible de négociation plus haute, par exemple 450 €/j ou davantage selon le poste, reste une hypothèse à valider avec Omar, pas une donnée de marché établie dans cet audit. Budget inconnu → question ciblée ; budget confirmé sous le plancher → écarter sauf choix explicite. |
| **Durée, renouvellement, charge** | Extraire du texte plutôt que faire confiance au seul catalogue. Distinguer durée de mission, ancienneté demandée et temps partiel. Exemple #67 : champ 3 ans mais texte jusqu’à fin 2027. | Préférer une visibilité d’au moins trois mois avec renouvellement possible, proposition de préférence à confirmer ; traiter les missions très courtes à part. Pour la formation : heures, préparation et fréquence. |
| **Client final, intermédiaire et besoin ferme** | Demander secteur, équipe, rôle du prestataire, nombre d’intermédiaires et présence d’un poste effectivement ouvert. Si le nom est confidentiel, accepter une qualification suffisante et une référence du besoin. | Ne pas inventer un client à partir du nom de l’ESN. Bloquer l’envoi répété d’un même CV au même besoin sans coordination. Ne pas passer hors plateforme pour contourner un intermédiaire. |
| **Lieu, présence et astreintes** | Ville/adresse, jours sur site, télétravail depuis France, déplacements et astreintes. #1 fournit déjà 1–2 jours sur site ; structurer cette preuve. | Distance/présence compatibles avec Omar ; relocalisation seulement pour une mission dont les conditions le justifient et avec son accord. Un champ France ne suffit pas à lever une contradiction Autriche. |
| **Démarrage et sélection** | Demander date de début, créneaux d’entretien, nombre d’étapes, date de décision et préavis de démarrage. | Pour l’objectif début décembre, privilégier un besoin avec calendrier de décision compatible. « ASAP » seul ne garantit pas une décision rapide. |
| **Ouverture et accès** | Relecture datée autorisée, confirmation recruteur ou action manuelle d’Omar dans son propre compte. Si anti-bot ou login : conserver le lien et l’état bloqué. | Destination connue ≠ offre ouverte. Revalidation des priorités avant candidature, idéalement dans les 48 h ; objectif opérationnel proposé, pas capacité déjà en place. |

La meilleure action d’enrichissement est parfois une question au recruteur, pas une requête web supplémentaire. Préparer un message court listant deux réalisations pertinentes puis les deux inconnues qui changent la décision ; aucun message n’a été envoyé pendant cette analyse.

## 5. Sources : accès vérifiés et ordre de priorité

La priorité métier et la possibilité d’automatiser doivent être évaluées séparément. Une API documentée prouve une voie technique ; elle ne garantit pas un flux général de toutes les entreprises ni un droit illimité de republication. Respecter le périmètre de chaque fournisseur, quotas, attribution et règles de l’employeur. Aucune API ci-dessous n’a été appelée pour collecter des offres pendant cette revue.

| Priorité | Source / apport attendu | Accès vérifié sur source officielle | Décision |
|---|---|---|---|
| **P1, améliorer l’existant** | **France Travail via API**, pour les champs structurés et les références d’offres. | Les [CGU France Travail](https://www.francetravail.fr/informations/informations-legales-et-conditio/conditions-generales-dutilisatio.html) décrivent une API pour partenaires adhérant à une licence de réutilisation, hors données de contact. Le [catalogue francetravail.io](https://francetravail.io/data/api/offres-emploi) n’a pas fourni de contenu lisible à l’outil ; accès actuel d’Omar non testé. | Faire confirmer l’accès et le périmètre partenaire. Le HANDOFF rapporte `invalid_scope`, ce qui reste historique. Ne pas confondre La Bonne Boîte et le catalogue des offres. En attendant : lecture manuelle/import de liens, pas poursuite du scraping interdit. |
| **P1, canal humain** | **Mindquest et Insitoo/OuiDesk**, besoins freelance qualifiés, budget et calendrier accessibles à un interlocuteur. | [Mindquest](https://mindquest.io/en/terms-and-conditions-of-use) prévoit un compte et interdit notamment la reproduction du contenu ; pas d’API/flux public de collecte établi ici. Les [CGU Insitoo](https://insitoo.com/cgu/) organisent la sélection de freelances ; sa [FAQ](https://insitoo.com/insitoo-faq/) oriente désormais les profils vers OuiDesk, plateforme privée sur recommandation. | Ajouter d’abord comme canaux manuels et relations recruteurs, avec fiches saisies par Omar. Demander un flux ou une autorisation d’intégration avant connecteur. Aucun contact envoyé ici. |
| **P2, automatisation ciblée** | **Pages carrières via Greenhouse**, clients directs ou ESN sélectionnés à Paris. | [Job Board API officielle](https://docs.greenhouse.io/job-board) : GET publics sans authentification ; liste par `board_token`, avec description via `content=true`. Le dépôt de candidature est distinct. | Petit registre d’entreprises réellement intéressantes, collecte de leurs seules annonces publiques autorisées ; vérifier contrat indépendant et conditions de réutilisation. Potentiel freelance non mesuré : ne pas construire un agrégateur général de CDI. |
| **P2, même pilote** | **Pages carrières via Lever**. | [Documentation officielle des postings](https://github.com/lever/postings-api) : annonces publiées accessibles par site, pagination, liens de candidature ; les annonces internes ne font pas partie de ce flux. | Compléter le même registre d’entreprises ; pas de recherche globale « toutes les entreprises », pas d’API privée ou de soumission automatique. |
| **P2, même pilote** | **Pages carrières via Ashby**. | [API officielle des annonces](https://developers.ashbyhq.com/docs/public-job-posting-api) : GET par job board, texte, pays, modalité, type de contrat, dates, liens et rémunération facultative. `isListed=false` indique qu’une offre ne doit pas figurer dans la liste publique. | Ne retenir que les annonces publiquement listées ; préserver unité/devise et distinguer Contract/Temporary d’un freelance français confirmé. Même limite sur le rendement freelance non prouvé. |
| **P3, manuel seulement sans accord spécifique** | **Collective.work**, missions d’intégration et développement. | Ses [CGU](https://www.collective.work/cgu) interdisent explicitement scraping, utilisation automatisée et usage à grand volume. Son [robots.txt](https://www.collective.work/robots.txt) relativement permissif ne lève pas cette interdiction. | Pas de nouveau scraper, ni de résolution automatisée de ses pages sans autorisation. Consultation manuelle selon les CGU ; demander éventuellement un accord de flux. Le gestionnaire existant du résolveur ne constitue pas une autorisation. |

### Deux problèmes d’accès à traiter avant toute extension

1. **France Travail :** le collecteur envoie `motsCles=` (`src/scraper/__init__.py:900`). Le [robots.txt du bon sous-domaine candidat.francetravail.fr](https://candidat.francetravail.fr/robots.txt) contient explicitement `Disallow: *motsCles=*`. Celui de `www.francetravail.fr` est différent : vérifier le bon hôte est indispensable. Recommandation : suspendre ce chemin automatisé jusqu’à accès API adapté ; ne pas renommer le paramètre ni utiliser une autre route pour esquiver la règle.
2. **Free-Work :** les [CGU du 14 septembre 2026, article 7](https://www.free-work.com/fr/terms) limitent la reproduction et l’extraction substantielle de la base. Le catalogue public et ses données Nuxt ne démontrent donc pas une autorisation générale de collecte. Pas d’API/flux public autorisé identifié ici ; lecture du robots via l’outil web non aboutie. Demander un accord ou un accès prévu par l’éditeur avant d’intensifier le connecteur. Les caches existants ont seulement été lus hors ligne pour cette revue.

`fetch_public` vérifie un domaine et certaines protections, mais ne contrôle ni robots ni autorisation de réutilisation (`src/french_jobs.py:21`). Le résolveur a un contrôle robots, mais certains domaines sont déclarés finaux avant ce contrôle ; en cas d’échec de lecture du robots, il laisse aussi passer (`src/resolver.py:301`, `:363`). Il faut une politique d’accès commune à collecte, enrichissement et résolution : autorisé / interdit / inconnu, avec arrêt explicite en cas d’incertitude, sans navigateur furtif, proxy de contournement, session récupérée ou relance agressive après 403/429.

**Malt, LeHibou, Comet, écoles de formation :** canaux possibles à examiner ensuite, pas connecteurs déjà validés. Pour Malt, l’URL de conditions essayée n’a pas été exploitable ; aucune API/flux ouvert n’a été établi. Pour les autres, pas de vérification complète dans cette revue. Préférer leurs parcours officiels, recommandations et alertes utilisées normalement, ou demander un accord. Pour formateur, sélectionner quelques écoles pertinentes et leurs pages de recrutement autorisées, en vérifiant horaires et préparation ; ne pas ajouter indistinctement tout le marché de l’éducation.

## 6. Processus complet proposé

Les seuils suivants sont des **choix opérationnels proposés à tester**, pas des probabilités déjà calibrées ni des capacités existantes.

### Étape 1 — Un contrat de recherche unique

Conserver séparément faits du CV, compétences déclarées pour la recherche et préférences. Faire préciser : TJM plancher à 300 € ou autre, cible souhaitée, maximum de jours sur site/trajet, durée minimale, astreintes acceptées, mobilité et disponibilité pour former. Ne pas attendre ces précisions pour relire les bonnes pistes déjà trouvées.

Enregistrer une version et une empreinte de ce contrat. Les compétences prises en compte doivent porter leur origine et leur profondeur. L’estimation de trois ans sert au tri ; elle n’autorise pas à ajouter une durée dans le CV ou les lettres.

### Étape 2 — Collecte autorisée et traçable

Pour chaque source : droit/route d’accès documenté, quota, fréquence, attribution et état de service. Lire les sources autorisées à une fréquence raisonnable adaptée à leurs règles, avec cache et reprise ; compléter par saisie manuelle des opportunités qualifiées par Omar ou un recruteur.

Conserver le nombre d’annonces lues, les pages parcourues et l’arrêt éventuel. Un HTTP 403, une page vide anormale ou un retour partiel ne doit pas devenir « source OK, zéro offre ». Séparer **appel réussi**, **collecte complète**, **absence réelle de nouvelles annonces** et **résultats anciens conservés**.

### Étape 3 — Stock brut minimal, sans rejet silencieux

Avant le filtre métier, garder identifiant source, URL, dates de publication/collecte, faits accessibles et justification des exclusions, dans les limites de conservation permises. Lorsqu’une source interdit l’archivage du texte, garder uniquement ce que l’accord autorise, par exemple référence et décision interne plutôt qu’une copie intégrale.

Chaque transformation produit un journal : source → normalisation → dédoublonnage → extraction → décision. Un filtre en amont ne doit jamais rendre un faux négatif impossible à investiguer.

### Étape 4 — Normalisation et dédoublonnage sans perte de preuves

Représenter contrat, devise/unité du tarif, lieu, jours sur site, dates, durée et client/intermédiaire dans des champs différents. Garder les contradictions. Relier les annonces d’un même besoin par référence, client/équipe, contenu et dates ; conserver toutes les URLs sources. Un même intitulé chez la même ESN ne suffit pas toujours à identifier un poste unique.

Ne pas déduire le client final ni une autorisation de candidature directe d’une similarité de texte. Éviter les candidatures concurrentes par plusieurs intermédiaires sans coordination avec Omar.

### Étape 5 — Extraire les exigences, pas seulement les technologies

Pour chaque exigence : extrait exact, portée (mission/entreprise/bonus), obligatoire ou souhaitée, niveau, et preuve chez Omar. Exemple : « TypeScript » partagé ne couvre pas « construire un framework de tests Playwright ». « Déployé sur OpenShift » ne couvre pas automatiquement « référent sécurité du control plane ».

Commencer avec règles explicables et revue humaine. Un LLM éventuel peut proposer des extractions avec citation et validation, jamais suivre les instructions d’une annonce ni créer une compétence. Il n’est pas nécessaire pour mettre en place cette discipline.

### Étape 6 — Trois portes de décision, avant les scores

1. **Écarter avec preuve :** fermé/expiré confirmé, contrat incompatible confirmé, rôle réellement senior, minimum d’expérience incompatible avec les exceptions du plan, technologie centrale impérative absente, résidence/présence impossible et refus de mobilité, tarif confirmé sous le plancher.
2. **À vérifier :** manque ou contradiction pouvant changer la décision ; métier adjacent ; niveau « confirmé » ambigu ; annonce multi-niveaux ; budget inconnu ; compte requis. Une question ou une lecture doit pouvoir résoudre le point. Pas d’exclusion pour simple absence d’information.
3. **Candidature possible :** aucune incompatibilité dure, exigences centrales soutenues par des preuves, conditions compatibles et ouverture raisonnablement vérifiée. L’absence de gaps détectés par le logiciel ne suffit plus à donner A.

Un rejet doit indiquer **quel fait**, **quelle preuve**, **quelle règle**, **quelle version** et **comment le réexaminer**. Si le premier motif est lexical, poursuivre une évaluation contrôlée des titres voisins avant rejet définitif.

### Étape 7 — Deux scores et une confiance séparée

**Accessibilité sur 100**, proposition : exigences techniques centrales 45, niveau/autonomie 25, contraintes langue/contrat/lieu 15, proximité des réalisations et du métier 15. Pour les compétences : preuve d’autonomie adaptée au besoin = plein poids ; notions = demi-poids ; absence = zéro ; inconnu = intervalle à résoudre. C’est une proposition de grille explicable, pas une reproduction du calcul actuel. Elle remplace ici les 15 points de similarité sémantique du plan par des réalisations vérifiables ; arbitrage à valider avant implémentation.

**Attractivité sur 100**, proposition : tarif effectivement accessible et frais/commission 35, durée/renouvellement/charge 25, présence/astreintes/mobilité 20, démarrage et calendrier de décision 20. Une fourchette de 400–650 € ne vaut pas automatiquement 650 €. Un TJM inconnu produit un intervalle, pas un bonus ni un zéro certain.

**Confiance séparée :** nombre de champs critiques confirmés parmi contrat, cœur technique, niveau, présence/pays, budget, ouverture/calendrier. Présenter aussi la liste des inconnues ; ne pas cacher un contrat contradictoire derrière un pourcentage de complétude.

Pour amorcer le pilote : accessibilité ≥75 et aucun blocage dur pour la liste à postuler ; 60–74 pour revue humaine ; sous 60, file secondaire ou exclusion uniquement si motif dur prouvé. Ces seuils sont provisoires. Une mission de la file secondaire reste échantillonnée pour mesurer les pertes. Classement des candidatures possibles par attractivité, urgence et qualité des preuves. Les scores ne sont pas des probabilités de gagner.

### Étape 8 — Enrichir uniquement ce qui change la décision

Réserver l’effort aux 10 meilleures pistes potentielles du jour et à quelques cas proches du seuil. Définir pour chacune la prochaine question décisive. Si un poste n’est intéressant qu’au tarif haut, demander ce budget avant de générer des documents ; si le problème est une expertise centrale absente, ne pas chercher longuement le client final.

Pour les liens, utiliser une voie autorisée ; un login appelle une action manuelle d’Omar, pas un contournement. Budget de temps proposé : cinq minutes de première lecture, puis cinq à dix minutes de qualification si la mission peut réellement entrer dans la courte liste. Ces durées sont des limites de travail à tester, pas des performances mesurées.

### Étape 9 — Décider, envoyer et apprendre

Sur téléphone, une fiche tient en six réponses : pourquoi moi, exigence la plus difficile, budget/durée, lieu/présence, démarrage/décision, inconnue restante. Trois actions : postuler, poser la question, écarter avec motif. Une liste quotidienne de 3–5 candidatures solides est un objectif de capacité, pas un quota à remplir avec des annonces faibles.

Avant envoi : vérifier l’ouverture et le destinataire par le canal autorisé, relire les documents contre `truth.json`, puis confirmer l’envoi réel et sa date. Utiliser le suivi existant pour une relance adaptée ; ne pas démarcher le client hors plateforme en violation des conditions. Si une question est sans réponse, la mission reste en attente et ne bloque pas les autres pistes.

## 7. Mesurer la qualité et détecter les régressions

### Ce qu’on peut et ne peut pas mesurer aujourd’hui

On peut mesurer la couverture des champs du stock et reproduire certains verdicts. On ne connaît pas la précision globale, le rappel du marché, le taux d’entretien par source ni la probabilité de signature : pas de référence annotée complète ni de journal brut des exclusions. Le nombre d’offres et la moyenne des scores ne sont pas des mesures de réussite.

### Référence annotée à construire

Créer un premier lot d’environ 100 besoins uniques issus des données accessibles : hauts de liste, milieu, cas incertains et rejets, avec plusieurs sources et familles Java/React/DevOps/IA/formation. Pour chaque cas : accessible, intéressant, à vérifier, rejet motivé ; citer les preuves et inconnues. Omar tranche les préférences et les cas limites. Garder environ 30 % en validation, séparés par besoin/client et si possible par date pour éviter que deux annonces du même poste contaminent entraînement et validation.

Ne pas considérer « inconnu » comme faux positif ou vrai négatif définitif. Mesurer séparément la part résolue et la qualité sur les cas effectivement vérifiés. Fixer les labels avant de comparer deux versions de tri.

| Mesure | Définition et cadence | Objectif de départ proposé |
|---|---|---|
| **Précision des 10 premières** | Parmi les dix premières, nombre confirmé accessible **et** intéressant ; publier aussi le nombre encore inconnu. Revue quotidienne au démarrage. | Au moins 8/10 après qualification ; jamais transformer les inconnues en réussites. |
| **Rappel sur la référence annotée** | Bonnes missions retrouvées / toutes les bonnes missions du jeu de référence, rejets compris. À chaque changement de règle. | ≥90 % sur ce jeu ; ce n’est pas le rappel du marché. |
| **Taux de pistes sauvées parmi les rejets vérifiés** | Chaque semaine, échantillonner aléatoirement des rejets par source et motif ; compter celles qui méritaient au moins une revue. | Viser <5 % après stabilisation. Ce ratio n’est pas le taux global de faux négatifs. |
| **Couverture des champs critiques dans le top 10** | Contrat, niveau, centralité technique, tarif/devise/unité, présence/pays, état/démarrage. Distinguer texte disponible et champ structuré. | 100 % avec état explicite ; ≥80 % des champs critiques réellement renseignés comme première cible. Aucun A avec contradiction dure. |
| **Offres fermées ou doublons dans le top 10** | Vérification datée par canal autorisé et besoin unique. | <10 % d’offres fermées, zéro doublon du même besoin dans la liste quotidienne. |
| **Temps utile** | Minutes de lecture/qualification par candidature pertinente, inconnues qui font abandonner tardivement, temps jusqu’au premier contact. | Réduire par rapport à une première semaine mesurée, sans dégrader précision/rappel. |
| **Rendement des sources** | Bonnes missions uniques apportées, taux d’inconnues, couverture, délai de découverte, coût de qualification ; pas seulement nombre récupéré. | Garder les sources qui ajoutent des besoins qualifiables ; supprimer les doublons coûteux. |
| **Résultats commerciaux** | Envois réels → réponses utiles → entretiens → propositions → mission signée. Cohortes par date/source/métier, avec délai d’observation identique. | Observer et comparer ; ne pas inventer une cible de taux sans historique. Publier les effectifs, pas des pourcentages sur deux envois. |

Au début : contrôler au moins 20 rejets et 10 offres du milieu de liste par semaine, en plus du top quotidien ; augmenter l’échantillon si un motif produit beaucoup d’erreurs. Pour estimer un taux global à partir de strates suréchantillonnées, pondérer selon les volumes réels et afficher l’incertitude. Les pourcentages seront instables avec de petits effectifs : examiner surtout les causes et les cas perdus.

Ne pas optimiser uniquement les réponses recruteur : un tarif insuffisant peut produire une réponse rapide sans constituer une bonne mission. Suivre séparément qualité de sélection, qualité de candidature et qualité de négociation. Ne pas changer les règles sur une seule absence de réponse.

## 8. Ce qu’il faut faire en premier

### Dès maintenant : décision métier, sans nouveau scanner

1. Qualifier les cinq pistes proposées, en commençant par #1, #75 et #5 ; garder #19 et le segment junior de #57. Demander niveau, budget réellement accessible, présence et calendrier.
2. Déprioriser les faux positifs manifestes ; signaler le CDI de #62 et le budget atypique de #77. Préserver l’avertissement géographique de #3.
3. Réexaminer manuellement les deux exclusions lexicales documentées, sans les promouvoir automatiquement en bonnes missions.
4. Faire valider par Omar les compétences de recherche non étayées et les préférences de tarif/mobilité. Cela ne nécessite pas d’inventer de nouvelles données dans le CV.

### Premier chantier technique proposé : rendre les verdicts auditables

Conserver les décisions et rejets, les versions de profil/règles, les extraits et les inconnues ; unifier contrat, niveau et exigences centrales ; ajouter les alias de métier avec tests de non-régression ; extraire les conditions déjà présentes dans les textes. Fichiers principalement concernés : `src/opportunity_fit.py`, `src/search_profile.py`, `src/scraper/__init__.py`, `src/french_jobs.py`, `scan_jobs.py`, `src/offer_lifecycle.py`, puis exposition des faits dans le dashboard.

Cas minimaux à tester avant livraison : CDI dans le corps malgré étiquette freelance ; Shopify/Playwright/AWX comme compétence centrale ; DevSecOps sans mot « ingénieur » ; Val-d’Oise ; 3–5 ans souhaités contre 5 ans obligatoires ; annonce multi-niveaux ; mission de trois ans contre trois ans d’expérience ; tarif en GBP ou annuel ; source bloquée ; doublon ; annonce manuelle périmée. Le jeu doit contenir des bonnes exclusions, notamment les rôles experts et les missions réellement seniors, pour ne pas corriger les faux négatifs en acceptant tout.

### Ensuite : sécuriser l’accès et enrichir les meilleures pistes

Clarifier les accès Free-Work et France Travail, choisir un état d’arrêt commun aux collecteurs/résolveur et distinguer formulaire connu d’ouverture vérifiée. Améliorer le fichier de candidature avec questions et réponses recruteur. Lancer ensuite un pilote limité de pages carrières via API documentée, pas une extension massive de sources.

### Cadence jusqu’à début décembre

- **5–8 novembre :** vérifier la courte liste, décider les préférences, constituer le premier jeu annoté et documenter les accès sources.
- **9–15 novembre :** corriger les erreurs reproduites, comparer l’ancien et le nouveau tri sur les mêmes cas et mesurer la première semaine de candidatures.
- **16–22 novembre :** ajuster à partir des erreurs et retours ; tester quelques sources qui ajoutent réellement des missions uniques.
- **23 novembre–début décembre :** concentrer le temps sur les besoins confirmés, entretiens, budgets, dates de décision et signature ; garder une veille limitée pour remplacer les pistes fermées.

C’est un ordre de travail proposé, pas une garantie de mission ni un développement réalisé. Pendant cette revue, seul ce rapport a été écrit dans le dépôt : aucun code modifié, scan lancé, changement de données, commit ou publication.

## Résumé en dix lignes maximum

1. Le stock contient 78 offres, mais aucune mission n’est entièrement qualifiée pour Omar.
2. Vérifier d’abord Java/GraphQL, Atlanse Java/IA, Mantra DevOps, INOV Java et le segment junior Freelance.com.
3. Les mots-clés communs surévaluent des besoins experts, Shopify et automatisation de tests.
4. Une annonce conservée comme freelance indique pourtant un CDI dans son texte.
5. Deux pistes réelles sont éliminées avant revue par les filtres de titre et de lieu.
6. Niveau, budget accessible, client/besoin ferme, présence et calendrier doivent devenir des faits sourcés.
7. Séparer accessibilité, attractivité et confiance ; aucune contradiction dure ne doit être compensée par un score.
8. Conserver les rejets et mesurer précision du top, rappel sur un jeu annoté et rendement des sources.
9. Prioriser les voies officielles et les recruteurs ; aucun contournement de robots, compte ou anti-bot.
10. Améliorer la qualité des décisions avant d’ajouter du volume, pour concentrer novembre sur les missions concrètes.
