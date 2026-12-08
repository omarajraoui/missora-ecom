# Parcours utilisateur Missora

Objectif : commencer une recherche utile en trois écrans, sans IA, sur téléphone comme sur PC.
Le login Google est prêt mais reste désactivé tant que les trois secrets nécessaires ne sont pas
renseignés. Voir `DEPLOY.md` pour l'activation ultérieure depuis le PC.

## Les trois écrans

1. **Lire le CV** : PDF avec texte, fichier texte ou texte collé, via `src/cv_reader.py`.
   Le fichier importé n'est pas conservé. On peut masquer ses coordonnées ou continuer sans CV.
   Un PDF scanné sans texte invite à coller le texte ; aucune lecture par IA n'est nécessaire.
2. **Corriger ce qui a été compris** : nom, métier, expérience estimée et compétences proposées.
   On corrige plutôt que remplir ; les compétences passent de maîtrisées à notions ou sont retirées.
3. **Choisir sa recherche** : métiers proposés depuis le CV, contrats, villes/télétravail et
   rémunération minimale facultative. Les critères avancés restent repliés et facultatifs.
   Les paramètres sont ensuite modifiables dans **Profil → Ce que je recherche**.

Les offres viennent ensuite, sans attendre de compléter les certifications, résumés ou templates.
Le mécanisme de scan existant est réutilisé, sans nouvelle source ni stratégie de scraping.
Pendant les tests de ce chantier, le scanner a été remplacé par un faux processus sans réseau.

## Données demandées et utilisation réelle

| Donnée | Origine / caractère facultatif | Utilisation dans la recherche ou le tri |
|---|---|---|
| Nom et métier actuel | Proposés depuis le CV, corrigibles | Identifier le profil et proposer des intitulés ; le nom ne donne aucun bonus de classement. |
| Métiers visés | Proposés depuis le CV, au moins un requis | Requêtes existantes, famille de métiers et priorité des titres. |
| Expérience et compétences | Proposées depuis le CV, corrigibles | Adéquation au niveau et à la stack, avec distinction maîtrise/notions. |
| Contrats | Choix nécessaire | Filtrage des types de contrat. |
| Villes et télétravail | Ville proposée depuis le CV ; adresse précise inutile | Recherche locale et compatibilité du lieu. Pays de télétravail restant à vérifier sur la fiche. |
| TJM minimum | Facultatif, si freelance | Signalement du tarif bas et classement existant. |
| Salaire annuel brut minimum | Facultatif, si CDI/CDD | Signale un montant sous le seuil ou une fourchette à négocier ; uniquement avec une unité annuelle euro explicite. Les salaires absents ou en devise étrangère ne sont pas convertis. |
| Mobilité hors des villes choisies | Facultative | Conserve pour revue les missions hors zone, avec présence/relocalisation à confirmer. |
| Disponibilité à une date | Facultative | Signale un démarrage explicite antérieur ; pas d'invention si la date de l'offre manque. |
| Secteurs préférés | Facultatifs | Bonus lorsque le terme apparaît dans le secteur ou le texte ; les autres secteurs restent visibles. |
| Exclusions | Facultatives, termes précis | Une offre contenant le terme est écartée ; l'interface explique cette règle. |
| Langues de travail | Proposées depuis le CV, correction facultative | Signale une langue obligatoire reconnue mais absente des langues déclarées (français, anglais, allemand, espagnol). Cela ne certifie pas un niveau CECRL. |

Chaque question de rémunération, disponibilité, lieu/mobilité ou langue explique son usage dans
l'interface. Aucune demande de date de naissance, nationalité, situation familiale ou adresse précise.
Permis, diplômes réglementaires et habilitations ne font pas l'objet d'une nouvelle question : il manque
encore un contrôle fiable et structuré des obligations correspondantes. Les faits éventuels du CV restent
éditables dans le Profil ; ils ne deviennent pas automatiquement des critères d'exclusion.

## Séparation des données

- `truth.json` : faits du CV, seule source autorisée pour les documents.
- `search_profile.json` : préférences de recherche, jamais recopiées dans les faits du CV.
- La lecture du CV et la collecte des préférences se font sans IA ; en mode Google, la lecture par règles est imposée.
- Sans Google configuré : mode historique Caddy et espaces `X-Workspace` inchangés. Ces espaces ne
  constituent pas une authentification et ne doivent pas être présentés comme une frontière de sécurité.
- Avec Google actif : identité issue du cookie serveur, en-têtes de workspace ignorés. Le compte à
  e-mail vérifié dans `ADMIN_EMAILS` conserve directement `data/`, sans migration. Les autres comptes
  utilisent `data/users/google-<empreinte du subject>/`.
- Templates, drafts de messages, profils, candidatures, résultats et états de scan/batch sont séparés.
  Les liens ajoutés à la main et le cache du résolveur ne retombent pas sur ceux d'Omar pour un utilisateur.
- **Profil → Mes données** permet l'export personnel et la suppression confirmée. La suppression est
  refusée pendant une opération active et révoque les sessions du compte. Le compte Google reste intact.

## Validation du chantier du 5 novembre 2026

- Tests Python : 174 réussis, dont OAuth simulé, cookies, CSRF, états de scan, templates, fichiers,
  recompile, export/suppression et tentatives de lecture/écriture entre deux utilisateurs.
- Fournisseur OAuth local simulé : flux navigateur complet avec échange du code, vérification
  PKCE, ID token RSA signé, JWKS, state, nonce et cookie sécurisé. Tests négatifs sur signature,
  audience, émetteur, expiration, nonce, e-mail non vérifié, rejeu et lien avec le navigateur.
- Vérification de toutes les routes API : accès anonyme refusé lorsque Google est actif.
- Chromium : 320×640, 390×844, 768×1024 et 1280×800, chacun clair/sombre. Login, trois écrans,
  critères avancés, Profil, export et suppression ; aucun débordement horizontal détecté.
  Données dans une base temporaire, processus de scan simulé, aucun compte de test dans les données réelles.
- Comparaison hors ligne avant/après sur `data/scan_results.json` : score, statut, niveau et priorité
  d'Omar identiques pour toutes les offres. Test supplémentaire : mêmes résultats par l'API en mode
  local et en mode administrateur Google. `data/truth.json` et `docs/OFFER_SELECTION_REVIEW.md` inchangés.
- Captures et résultats temporaires : `/tmp/missora-auth-browser/`.

Le vrai Google n'a pas été testé : Omar doit créer ses identifiants, configurer l'origine et l'URI de
redirection puis effectuer l'essai réel décrit dans `DEPLOY.md`. Pas de test sur appareil physique,
Safari, clavier virtuel ou lecteur d'écran. Les modèles IA et les sources existantes n'ont pas été
étendus par ce chantier.
