# Audit UX Missora — 5 novembre 2026

## Cadre et fiabilité des preuves

Objectif : repérer une mission accessible, comprendre sa pertinence, préparer puis suivre son envoi, principalement sur téléphone.

AGENTS.md, HANDOFF.md, docs/OFFER_PIPELINE_PLAN.md et CLAUDE.md lus avant l'audit. Application réelle sur `http://127.0.0.1:8088`, Chromium headless piloté avec Playwright installé dans `/tmp`, authentification lue directement en mémoire. Aucun secret inclus dans ce rapport. Aucun scan, génération de CV, sauvegarde de formulaire, changement de statut ou de template déclenché volontairement. Les requêtes API autres que GET/HEAD ont été interceptées et refusées avant le serveur. L'erreur du message dans les captures est donc **provoquée par l'audit**, pas une panne constatée du service.

Les preuves se trouvent dans `/tmp/missora-audit/` : captures PNG, `results.json` (textes, tailles des contrôles, débordements), `states.json` (simulations et clavier). Ces fichiers temporaires ne sont pas versionnés ; les conserver ailleurs si l'audit doit être partagé. Les liens vers le code sont relatifs à ce document ; les numéros correspondent à l'état lu pendant l'audit.

Matrice demandée : 390×844, 320×640, 768×1024, 1280×800, chacun clair et sombre. Dans chaque configuration : Accueil, Offres, détail/préparation, recherche vide, filtres, changement de chaque liste de sélection, page suivante, Candidatures, Templates, Profil et cinq formulaires de modification ouverts puis annulés. Le format des captures est `<largeur>-<light|dark>-<écran>.png`. À 768 px, Missora adopte sa navigation mobile.

Bilan final : les huit configurations ont été parcourues, soit 112 captures de la matrice (plus les captures complémentaires). Les préférences de recherche, le formulaire Nouveau profil et l’édition du template personnalisé ont aussi été ouverts en 390 et 1280 px, sans validation (`390-preferences.png`, `1280-nouveau-profil.png`, `390-template-edition.png` et variantes).

Les états réseau coupé, scan et texte excessivement long ont été injectés **dans le navigateur seulement**, en 390×844 clair. Le délai artificiel des offres est de 2 secondes. Cela vérifie le rendu, pas le fonctionnement du scanner. La page externe de la première offre a été ouverte : protection « Just a moment… », sans contournement. Aucun formulaire externe ni envoi réel testé.

Limites : pas de téléphone physique, Safari/iOS, clavier virtuel, lecteur d'écran, mesure instrumentée du CLS ou test de connexion mobile lente. Pas de chronométrage fiable de performance réelle : les attentes du script et la compilation des aperçus ne sont pas des mesures de vitesse produit. Aucun diagnostic de panne de génération établi ici ; le HANDOFF indique une clé invalide, ce qui reste une information historique à revérifier séparément. Les aperçus Templates affichent « Compilation… » et utilisent des GET ; aucun bouton de génération de candidature n'a été utilisé.

## Les cinq changements les plus utiles

| Priorité | Avant observé | Après proposé | Gain attendu |
|---|---|---|---|
| 1 | Le suivi vide demande de générer un CV pour commencer ; préparer, envoyer et dater se mélangent. | Ajouter « J'ai envoyé ma candidature », même sans génération. Séparer préparée, envoyée et relancée ; dater l'envoi réel. | Ne perdre ni un envoi externe ni une relance. |
| 2 | L'offre A annonce France, mais son extrait dit Vienna, Austria ; le niveau A donne une certitude excessive. | Montrer les conditions d'éligibilité et leurs incertitudes avant l'action ; rétrograder les contradictions à vérifier. | Éviter de traiter en premier une mission inaccessible. |
| 3 | « À confirmer : expérience », lettres A/B/C et tri « Meilleures chances » sans explication commune. | Afficher « Prioritaire / Compatible / À vérifier », les preuves, les manques et la question exacte à résoudre. Expliquer le classement. | Décider vite sans surinterpréter un score. |
| 4 | Une coupure réseau ressemble à zéro résultat ; ouverture du détail lance un message automatiquement. | États chargement/erreur/vide distincts, bouton Réessayer ; préparation du message sur demande explicite. | Comprendre ce qui se passe et reprendre sans hésiter. |
| 5 | Petits boutons, focus qui quitte le dialogue, formulaires très denses. | Cibles ≥44×44 px, focus contenu puis rendu au déclencheur, commandes de formulaire lisibles et accessibles. | Utilisation fiable au pouce et au clavier. |

## Parcours et nombre d'actions

Depuis l'accueil avec l'offre recommandée visible : **2 actions vérifiées** pour atteindre le site externe : « Postuler » sur la carte ouvre la préparation, puis « Ouvrir le dernier lien ». Depuis la liste : ajouter une action « Offres », soit 3. Le texte « Postuler » du premier bouton annonce donc davantage que son effet réel. La préparation et le détail sont une même fenêtre, pas une page avec la description complète.

Pour préparer un message, l'ouverture de cette fenêtre déclenche déjà un POST (`ApplicationMessage.jsx:13`), avec cache sur disque (`src/application_message.py:77`). Copier ajoute une sauvegarde PUT (`ApplicationMessage.jsx:25`). Ce couplage est invisible pour Omar. Les tests ont bloqué ces requêtes. La copie réussie, la qualité du message et son temps de préparation ne sont pas vérifiés.

Pour préparer les documents, une action « Générer le CV » existe sur la carte et une autre dans la fenêtre ; suite observée dans le code uniquement (`App.jsx:2520`, `:2570`, `:2970`). Le nombre total jusqu'à **candidature envoyée** ne peut pas être donné honnêtement : il dépend du compte et des champs du site externe. Le premier lien testé est même bloqué par une protection. Objectif proposé : conserver 2 actions vers le recruteur depuis l'accueil, puis 1 action de confirmation au retour, sans imposer de génération. Ne jamais assimiler ouverture du lien et envoi effectif.

## Points forts à conserver

- Accueil : trois offres recommandées, compteurs A/B et date du dernier scan. L'action « Voir mes offres » est explicite (`390-light-accueil.png`, `App.jsx:1616`).
- Cartes : contrat, tarif lorsqu'il existe, lieu/télétravail et compétences communes aident à éliminer rapidement une offre (`390-dark-offres.png`, `App.jsx:1529`). Ne pas remplacer ces faits par un score seul.
- Mobile : navigation basse de 56 px, recherche de 44 px, filtres repliables, détail plein écran (`index.css:324`, `:353`, `:357`). Préserver l'espace de lecture.
- Clair et sombre utilisent les mêmes couleurs sémantiques et une structure cohérente (`index.css:6`, `:27`). Le texte de priorité complète la couleur.
- Le message possède un libellé accessible, un compteur, un état annoncé et une invitation à relire (`ApplicationMessage.jsx:40`). Garder ces garde-fous.
- Échap ferme la préparation ; les champs de recherche et filtres principaux sont nommés (`ApplicationMessage.jsx:92`, `App.jsx:2899`).
- Réduction des animations prévue (`index.css:394`) ; navigation basse avec marge de sécurité pour l'encoche (`:360`). Ce sont de bonnes bases, pas une validation iOS complète.

## Constats par écran

### Accueil

Ce qui fonctionne : ordre des actions compréhensible, recommandations immédiatement utiles, visibilité de la fraîcheur. Ce qui gêne : « Toutes les missions. Le bon CV. Un clic. » promet un parcours plus court que les étapes réelles ; les blocs de présentation occupent beaucoup de longueur et le suivi est loin sous les offres. Mettre « À traiter aujourd'hui » et « Relances dues » avant les explications du produit (`390-light-accueil.png`, `App.jsx:1616`).

Le total de 49 offres et les nombres par source (131, 128…) ont des périmètres différents sans explication. Nommer « offres retenues » et « offres lues au dernier scan », si cela correspond bien aux données, plutôt que laisser supposer une incohérence.

### Offres, recherche et pagination

Ce qui fonctionne : recherche immédiate, choix catégorie/lieu/télétravail/source, trois tris, priorité et pagination de 24 offres (`App.jsx:2512`, `:2700`, `:2900`). Recherche sans résultat et page suivante ont été exercées ; les filtres déroulants ont été changés puis remis à leur première option. Cela valide les interactions, pas l'exactitude métier de chaque filtre.

Ce qui gêne : filtres freelance uniquement, TJM minimum et expérience absents ; les catégories sont parfois surprenantes (Backend Engineer classé IA/GenAI). Le filtre « Likes » emploie un vocabulaire différent de « conserver une offre ». La liste mobile est longue avant le bouton Suivant ; cliquer Suivant ne demande pas explicitement de remonter au début des résultats (`App.jsx:2940`). Un bouton réinitialiser et un résumé des critères actifs aideraient davantage qu'un simple compteur.

Score : le code utilise `opportunity_priority`, puis `score`, puis la fraîcheur ; A/B/C dépendent d'autres champs (`App.jsx:21`, `:2730`). Aucun score numérique intelligible n'apparaît sur les cartes testées. Ne pas présenter ce tri comme une probabilité d'embauche. Les deux scores du plan ne sont pas encore l'interface observée.

### Détail et préparation

Ce qui fonctionne : raisons de pertinence, écarts et lien externe réunis, fenêtre mobile plein écran, fermeture Échap. Ce qui gêne : pas de description complète dans cette fenêtre, message préparé automatiquement, trois actions de nature différente (site externe, documents, copie) sans étapes explicites. `ApplicationMessage.jsx:90` montre exactement le contenu. « À confirmer » réduit parfois une condition précise à « expérience » ou « rythme » (`App.jsx:1533`) : conserver la question complète dans le détail.

Le lien non résolu est présenté en carte comme « Lien final introuvable », puis comme « Ouvrir le dernier lien ». Proposer « Page où postuler non vérifiée » et « Ouvrir l'offre source », avec domaine et éventuel compte requis. La chaîne technique reste en accordéon.

### Page externe

La première offre A ouvre Himalayas et affiche une protection antirobot (`external.png`). Le parcours n'est donc pas abouti pour ce cas. Un lien non résolu n'est pas une offre inexistante. Garder une alternative source et une possibilité de retour, sans promettre de supprimer les étapes imposées par le recruteur. Aucun autre domaine externe n'a été validé de bout en bout.

### Candidatures

Ce qui fonctionne : l'état vide est clair sur l'absence de candidatures. Ce qui gêne : il recommande uniquement de générer un CV (`390-light-candidatures.png`), alors qu'un message ou un CV existant peut suffire pour postuler. Le tableau rempli, les notes et les changements de statut ont été lus dans le code, pas manipulés sur les données réelles (`App.jsx:379`, `:1484`). Le kanban défile horizontalement à l'intérieur de son conteneur (`index.css:233`) ; distinguer ce défilement voulu d'un débordement de toute la page. Une liste mobile « Relances / En cours / Terminées » serait plus facile à parcourir d'une main.

La date `apply_date` est posée dès la création des documents, et le changement de statut ne la met pas à jour (`src/tracker.py:32`, `:65`). L'interface calcule une relance à partir de cette date (`App.jsx:373`). Une génération le lundi suivie d'un envoi le vendredi risque donc de produire une échéance trompeuse. Le stockage propose J+7 alors que le plan vise J+3/J+4 : choisir une règle unique, configurable et affichée.

### Templates

Ce qui fonctionne : choix CV/lettre et distinction intégré/personnalisé. Ce qui gêne : « Modern », « Traditional », « Creative », « 597 lignes », « Compiler » et édition de code sont éloignés du besoin « choisir le rendu de mon CV ». Les aperçus sont en compilation dans plusieurs captures (`390-light-templates.png`, `App.jsx:425`, `:543`, `:1273`, `:1378`). La durée avant un aperçu utilisable n'a pas été mesurée. Proposer miniatures et bouton « Utiliser ce modèle », avec l'édition avancée séparée et explicitement nommée. Ne pas supprimer la personnalisation existante.

### Profil et formulaires

Ce qui fonctionne : sections distinctes, données lisibles, édition annulable, adaptation en une colonne et absence de débordement sur les formulaires capturés. Les cinq sections ont été ouvertes et annulées : informations personnelles, compétences, certifications, expériences et formation (`*-profil-form-0.png` à `*-profil-form-4.png`).

Ce qui gêne : typographie minuscule dans les titres/actions, densité des expériences, boutons 36 px et champs autour de 38 px sur téléphone. À 320 px, « Sauvegarder » et « Annuler » se cassent visuellement sur plusieurs lignes (`320-light-profil-form-0.png`). Des libellés visuels ne sont pas toujours associés programmatiquement aux champs ; le style inline `outline: none` mérite correction (`App.jsx:759`). Prévoir des commandes de section de taille stable, une seule section active, un avertissement en cas de sortie avec brouillon. Les validations de sauvegarde ne sont pas testées, aucune donnée n'ayant été envoyée.

## Registre des problèmes

Bloquant = empêche une tâche dans le cas testé ou fausse le suivi essentiel. Important = ralentit fortement ou induit en erreur. Finition = améliore la compréhension sans empêcher la tâche. S = changement local ; M = plusieurs composants/états ; L = modèle de données et parcours complet. Estimations relatives, pas des engagements de délai.

| Niveau | Écran / problème | Preuve | Correction proposée | Effort |
|---|---|---|---|---|
| Bloquant, cas testé | Page externe A inaccessible au navigateur de test | `external.png` | Montrer domaine, compte/protection éventuelle, offre source et reprise ; aucune tentative de contournement | M |
| Bloquant pour un suivi fiable | Envoi non distingué de la préparation ; date incorrecte pour les relances | `src/tracker.py:32`, `:65`, `App.jsx:373`, capture Candidatures vide | Envoi confirmable sans génération, date réelle, échéance explicite et modifiable | L |
| Important | Offre A : France vs Vienna dans l'extrait | `390-light-accueil.png` | Afficher l'incertitude géographique ; contrôler la donnée et la priorité avant recommandation | M |
| Important | A/B/C, score et « à confirmer » ne partagent pas d'explication | `App.jsx:21`, `:1533`, `:2730` | Une légende courte et des raisons factuelles ; question de confirmation détaillée ; aucune fausse probabilité | M |
| Important | Réseau en échec affiché comme recherche vide | `state-error.png`, `App.jsx:2477` | État erreur + Réessayer ; conserver les derniers résultats datés si disponibles | M |
| Important | Focus sort du dialogue | `states.json`, `ApplicationMessage.jsx:90` | Piéger le focus, rendre l'arrière-plan inerte et restituer le focus ; garder Échap | M |
| Important | Ouverture prépare/enregistre implicitement un message ; copie = sauvegarde | `ApplicationMessage.jsx:13`, `:25`, `src/application_message.py:77` | Préparation sur demande ; copie séparée de l'enregistrement ou libellé explicite | M |
| Important | Position perdue et filtres partiellement réinitialisés | `states.json`, `App.jsx:2816` | Restaurer position par écran ; conserver recherche/priorité/page ; URL ou état persistant pour le retour | M |
| Important | Absence de critères décisifs freelance/TJM | `*-filtres.png`, `App.jsx:2900` | Contrat et TJM minimum avec traitement visible des données inconnues | L |
| Important | Contrôles trop petits, commandes cassées à 320 px | `results.json`, `320-light-profil-form-0.png`, `index.css:330`, `:375` | 44×44 au minimum, actions sur une ligne dédiée, taille lisible | M |
| Important | Description complète absente dans la préparation | `ApplicationMessage.jsx:100` | Section Offre complète repliable et faits clés avant les documents | M |
| Important | Profil : association label/champ et focus insuffisants | `App.jsx:759`, `:776` | `label`/`htmlFor`, noms explicites pour ajout/suppression, focus visible sans suppression inline | M |
| Important | Templates exposent trop tôt le code | `390-light-templates.png`, `App.jsx:425`, `:1378` | Miniatures et choix simple, personnalisation avancée à part | M |
| Finition | « Lien final introuvable », « Full remote », « Likes », « bullets », anglais des modèles | `App.jsx:33`, `:425`, `:2890` et captures | Vocabulaire métier français : source, télétravail complet, enregistrées, réalisations | S |
| Finition | Accueil très promotionnel et périmètres des compteurs ambigus | `390-light-accueil.png` | Travail du jour en premier ; compter offres lues / retenues séparément | S |
| Finition | Pagination loin sous 24 cartes | `*-page2.png`, `App.jsx:2940` | Retour en tête des résultats, annonce de page et nombre de résultats | S |
| Finition | Scan promet « 2 à 3 minutes » sans progression détaillée | `state-scan.png`, `App.jsx:2922` | Dernière étape/source terminée, temps écoulé, résultats précédents accessibles ; durée indicative | M |

Le test de retour détail → liste a conservé « Java », mais la position mesurée est passée de 600 à 0. L'ouverture utilise `autoFocus` sur Fermer et la liste n'est pas verrouillée : le déplacement peut venir de la mise au point. Ce test ne démontre pas une perte de tous les filtres ; `goTo` réinitialise spécifiquement la priorité et remonte la page. Un rechargement perd les états React.

## Mobile, fluidité et accessibilité : bilan transversal

- Le contrôle `scrollWidth > innerWidth` n'a trouvé aucun débordement global sur les écrans de la matrice effectivement capturés. Le titre et le nom d'entreprise artificiellement longs passent aussi en 390 px (`state-long.png`). Cela ne garantit pas tous les textes ni les contenus futurs du kanban.
- Les pastilles de priorité atteignent 40 px sur mobile ; Scanner, avatar, boutons de pagination et certaines actions de formulaire restent sous 44 px. Le cœur de navigation basse et les boutons principaux sont mieux dimensionnés (`results.json`, `index.css:322`, `:330`).
- Le dialogue est plein écran, mais le document derrière reste long et accessible au focus. Bloquer son défilement et assurer une fermeture atteignable, avec marges hautes/basses pour zones sûres. La navigation basse seule gère explicitement l'encoche ; aucun test sur encoche physique effectué.
- La recherche conserve son contenu au retour du dialogue ; la position ne se conserve pas dans le test décrit. Aucun historique d'URL par écran visible dans `goTo` : vérifier le bouton Retour du navigateur après refonte.
- Chargement initial : spinner seul observé (`390-light-accueil.png` lors d'une première tentative, ensuite remplacée par la capture chargée ; preuve de code `App.jsx:2769`). Ajouter « Chargement de tes offres… » annoncé, puis une issue d'erreur. Le chargement retardé des offres n'apporte pas de squelette explicite (`state-slow.png`). Ne pas conclure à un CLS mesuré : il n'a pas été instrumenté.
- Focus global prévu et contraste sémantique cohérent à l'inspection visuelle des thèmes. Aucun audit WCAG exhaustif ni ratio calculé pour toutes les combinaisons : impossible de déclarer la conformité. Les petites tailles du Profil restent un obstacle même avec un bon contraste.
- Le piège de focus manque réellement : après 15 Tab depuis la fenêtre, le focus atteint le filtre C derrière (`states.json`). Les cartes cliquables sont des `article` sans activation clavier dédiée ; leurs boutons permettent néanmoins d'ouvrir la préparation (`App.jsx:1542`).
- Réduction des animations présente dans le CSS, non testée par une comparaison vidéo. Les champs mobiles ont une règle anti-zoom iOS (`index.css:309`), mais le clavier et la visibilité du champ sous clavier restent à vérifier sur appareil.

## Inspiration : six produits, six mécanismes précis

Sources officielles consultées sur le web le 5 novembre 2026. Il s'agit de mécanismes documentés de produits existants ; je n'ai pas utilisé de compte connecté chez eux ni vérifié leur ergonomie mobile actuelle. Les adaptations ci-dessous sont des propositions pour Missora, sans copie de marque, de disposition ou de style.

| Produit et source | Mécanisme documenté | Problème Missora traité | Adaptation proposée et limite |
|---|---|---|---|
| [Welcome to the Jungle — filtres](https://help.welcometothejungle.com/filtrer-sa-recherche-demploi-sur-welcome-to-the-jungle) | Profil/préférences puis critères affinables | Critères de mission dispersés entre Profil et Offres | Résumé « Freelance · Paris/télétravail · TJM… » modifiable depuis Offres. Ne pas imposer un onboarding pour lire une annonce ; moteur connecté non testé. |
| [LinkedIn Jobs — alertes](https://www.linkedin.com/help/linkedin/answer/a508396) | Transformer la recherche courante en alerte, choisir fréquence et canal, confirmation visible | Répéter quotidiennement les mêmes filtres | D'abord « Enregistrer cette recherche » localement ; alerte quotidienne optionnelle plus tard. Source confirme le mécanisme, pas sa délivrabilité réelle. |
| [Malt — recherche directe](https://www.malt.fr/resources/article/recherche-directe-ou-depot-de-projet-dou-me-viennent-les-nouvelles-opportunites) | Filtres catégorie, tarif/jour, langue, secteur | Absence de TJM minimum et de lecture freelance claire | Mettre contrat/TJM/télétravail avant les critères secondaires ; expliciter « TJM non communiqué ». Attention : source décrivant une recherche de freelances côté client, pas un job board candidat. |
| [Huntr — suivi](https://help.huntr.co/en/collections/10297189-job-tracker) | Une fiche conserve description, contacts, salaires, documents ; activités associées | Candidature réduite à statut + date de génération | Fiche mission avec date d'envoi, contact, prochaine action et pièces ; liste des relances sur mobile. Fonctions documentées, confort du kanban sur téléphone non testé. |
| [Teal — suivi des candidatures](https://help.tealhq.com/en/articles/14435727-how-to-track-your-job-applications) | Comparer le poste au profil avant d'adapter les documents, suivre étapes et pièces | A/B et « Meilleures chances » difficiles à interpréter | Preuves communes, manque principal, conditions inconnues avant Générer. Ne pas reprendre un score comme probabilité de réussite ; calcul et précision de Teal non audités. |
| [Linear — triage](https://linear.app/docs/triage) | File d'entrée dédiée pour examiner les nouveaux éléments avant leur traitement | Liste de 49 offres sans état clair « déjà examinée » | Trois décisions explicites : préparer, garder, écarter, avec Annuler ; « À examiner » distinct de « À relancer ». Transposition d'un outil de travail, pas preuve que ses raccourcis sont adaptés au mobile. |

## Plan en trois lots indépendants

### Lot 1 — Lire et agir sans ambiguïté

Livrer d'abord les états chargement/erreur/vide distincts, le texte des liens, une légende A/B/C factuelle, des questions « à confirmer » détaillées et le dialogue accessible. Agrandir les cibles et corriger les commandes Profil à 320 px. Conserver les mécanismes de scoring existants dans ce lot ; signaler les incertitudes plutôt que promettre une probabilité.

Fichiers prévus : `dashboard/src/App.jsx`, `dashboard/src/ApplicationMessage.jsx`, `dashboard/src/index.css`. Effort global M.

Vérifier : les quatre formats et deux thèmes ; réseau coupé = message explicite et Réessayer ; recherche impossible = état vide distinct ; navigation Tab/Shift+Tab contenue dans le dialogue, Échap puis retour au bouton initial ; aucun débordement à 320 px, cibles 44×44, Sauvegarder/Annuler lisibles. Sur PC, garder cartes et liste utilisables au clavier. Sur téléphone réel, ouvrir clavier et vérifier fermeture, défilement et encoche.

### Lot 2 — Un suivi basé sur l'envoi réel

Permettre le suivi d'une candidature sans génération, confirmer l'envoi explicitement, enregistrer `sent_at` séparément de la préparation, calculer une relance J+3/J+4 configurable et présenter les relances en haut de l'accueil. Ne jamais déduire l'envoi d'un clic externe. Migrer les anciennes dates comme inconnues si leur sens n'est pas fiable.

Fichiers prévus : `src/tracker.py`, `server.py`, `dashboard/src/App.jsx`, `dashboard/src/ApplicationMessage.jsx`, tests du tracker et des routes. Effort L. Livrable indépendamment des filtres du lot 3.

Vérifier sur base de test : préparation lundi/envoi vendredi = relance depuis vendredi ; candidature avec CV existant possible ; ancien historique préservé ; erreurs d'enregistrement visibles et réessayables. Sur mobile : une action de confirmation au retour, liste des relances atteignable sans parcourir les colonnes ; PC : kanban et liste cohérents. Exécuter les tests unitaires requis avant tout futur commit.

### Lot 3 — Trier les bonnes missions plus vite

Ajouter contrat et TJM avec valeurs inconnues explicites ; expliquer les priorités à partir des mêmes faits que le tri ; traiter les contradictions géographiques ; conserver filtres, page et position au retour ; améliorer la pagination et proposer une file « À examiner ». Simplifier les Templates par miniatures, édition avancée séparée.

Fichiers prévus : `dashboard/src/App.jsx`, `dashboard/src/index.css`, `src/opportunity_fit.py`, `src/scoring.py`, `src/scraper/__init__.py` si des champs manquent ; `src/resolver.py` seulement pour les métadonnées de lien nécessaires. Les données restent conformes à `data/truth.json`. Effort L ; les miniatures peuvent être livrées en sous-étape sans attendre le scoring.

Vérifier sur fixtures : TJM absent différent de zéro ; exceptions 4–5 ans conformes au plan ; contradiction lieu signalée ; recherche + tri + page 2 restaurés après détail, onglet et retour navigateur. Sur 320/390 px : filtres utilisables au pouce et retour au début après Suivant ; sur 768/1280 px : même ordre métier en cartes et liste. Tester clair/sombre et titres extrêmes. Choisir un template sans sauvegarde involontaire ; vérifier aperçu, erreur de compilation et délai annoncé.

## Décision proposée

Commencer par le lot 1 : il rend l'outil plus compréhensible et accessible sans migration de données. Le lot 2 apporte ensuite le gain métier le plus important pour les relances. Aucun changement applicatif, commit ou publication effectué pendant cet audit.

## Réalisation du lot 1 — 5 novembre 2026

Le lot 1 a été appliqué après validation d'Omar, avec ajout du garde-fou géographique demandé :

- Chargement annoncé, erreur réseau explicite et bouton Réessayer ; les résultats déjà reçus sont conservés en cas d'échec de rafraîchissement.
- Priorités A/B/C expliquées, tri nommé « Priorité de traitement », conditions à confirmer affichées sans les réduire à un seul mot.
- Liens non vérifiés nommés clairement, domaine externe visible et ouverture de la source proposée. Le bouton de carte devient « Préparer ».
- Préparation du message sur demande ; copier ne sauvegarde plus implicitement. Les erreurs restent visibles et réessayables.
- Dialogue : arrière-plan inerte, focus contenu en Tab et Shift+Tab, fermeture Échap, retour au déclencheur et à la position initiale. Marges de zone sûre sur mobile.
- Commandes principales et champs Profil agrandis à 44 px minimum ; actions de section lisibles à 320 px, libellés accessibles des champs et des suppressions, grille des langues adaptée.
- Une contradiction explicite entre une localisation française et le pays du poste ou une résidence exigée est affichée dans la carte et le détail. Elle empêche la priorité A et place l'offre dans C, sans modifier son score technique ni les autres règles de qualification. Elle est recalculée à chaque qualification ; une donnée corrigée repasse par les règles normales.

La détection géographique reste prudente : pays reconnus dans des clauses explicites de localisation ou résidence, en français/anglais. Les mentions de clients et de siège ne sont pas assimilées à une restriction du poste. Les villes seules et les formulations implicites ne sont pas géocodées ; ce garde-fou n'est pas une vérification exhaustive de l'éligibilité internationale. Le télétravail complet ne lève pas la contradiction.

Validation avant publication :

- `.venv/bin/python -m unittest discover tests` : **94 tests réussis**, dont six nouveaux tests géographiques (avec plusieurs variantes par test).
- Comparaison sur les offres réelles : une seule mission change de classement, celle dont la fiche annonce France et la description Autriche ; les autres qualifications et scores restent identiques.
- Chromium headless : **390×844, 320×640, 768×1024 et 1280×800**, chacun en clair et sombre. Accueil, Offres, légende, préparation, erreur de message simulée, recherche vide, cinq formulaires Profil ouverts puis annulés, erreur réseau et reprise, chargement retardé et absence d'offres. Aucun débordement global détecté ; hauteur des boutons/champs Profil contrôlée à au moins 44 px. Focus parcouru dans les deux sens, arrière-plan inerte, position/recherche et déclencheur restaurés.
- Le build candidat a été servi au navigateur par interception des fichiers statiques, avec les données réelles requalifiées en mémoire. Les écritures API ont été bloquées pendant ces vérifications ; aucun scan, CV, envoi ou changement des données utilisateur n'a été exécuté.
- Captures et résultats : `/tmp/missora-lot1/`, notamment `checks.json`. Ce contrôle reste une émulation Chromium ; téléphone physique, Safari, clavier virtuel et lecteur d'écran non vérifiés.

Le suivi de l'envoi réel, les relances, les filtres TJM et la refonte des Templates restent dans les lots suivants.
