# HANDOFF — Contexte de session (pour Claude Code sur la VM)

> Ce fichier résume ce qui a été fait lors de la session du **2026-11-04** (depuis WSL),
> pour qu'une instance de Claude Code tournant sur la VM reprenne sans perte de contexte.
> Lis aussi `CLAUDE.md` (règles métier de génération CV/lettre) et `DEPLOY.md` (déploiement).

## Projet
ITKEYS / Mass Apply : outil de candidature IA d'Omar Ajraoui. Flask (`server.py`) +
dashboard React/Vite (`dashboard/`). Scanne des job boards, score les offres, génère
CV + lettre via LLM, suit les candidatures (kanban SQLite). Voir `README.md`.

## Ce qui a été fait cette session
1. **Audit sécurité — CLEAN.** `.env` n'a JAMAIS été commité ; aucun secret en dur dans le
   code, l'historique ou les fichiers non-suivis. → Pas de réécriture d'historique, pas de
   rotation de clés nécessaires.
2. **Repo GitHub `omarajraoui/ITKEYS` passé en PRIVÉ** (était public), puis push de `main`
   au commit `ae689f1` « Sync full project state + VM deployment tooling ».
   Données perso versionnées **par choix de l'utilisateur** : `data/truth.json`,
   `dashboard/public/scan_results.json`, `templates/profile_photo.png`.
3. **`requirements.txt`** complété et épinglé aux versions installées. Extras lourds
   optionnels commentés : `supabase`, `sentence-transformers`+`numpy`+`torch` (chemins
   dormants), `pypdf`. Python ≥3.11 conseillé.
4. **`.gitignore`** : ajout de `data/remotive_cache.json` (cache transitoire).
5. **Créé `setup_vm.sh`** (install Ubuntu/Debian idempotente : Python/venv, Node 20 via
   NodeSource, TeX Live, deps dashboard, Ollama opt-in `SETUP_OLLAMA=1`).
6. **Créé `DEPLOY.md`** (clone, scp `.env`, run tmux, tunnel SSH port 5173, Claude à distance).

## Infra / run
- VM Google Cloud : **`massapplier`**, zone **`europe-west9-b`**, IP ext. `34.163.231.86`.
- Run local : Flask `server.py` sur `127.0.0.1:5001` + Vite sur `127.0.0.1:5173`
  (Vite proxy `/api` → `:5001`, voir `dashboard/vite.config.js`). Tout en loopback.
- `LLM_PROVIDER` dans `.env` : `anthropic` (clé `ANTHROPIC_API_KEY`) ou `ollama`.
- ⚠️ **Auth** : sans `SUPABASE_URL`, `server.py` passe en mode local et **désactive toute
  authentification** (`g.user_id = "local"`). Donc NE PAS exposer sur le web sans protection.

## État au 2026-11-05 (branche `feature/offer-pipeline`)
- **Dashboard en ligne** : tunnel Cloudflare + Caddy avec mot de passe, sans port ouvert (voir
  `DEPLOY.md`). L'adresse `*.trycloudflare.com` change si le tunnel redémarre.
- **Supabase abandonné** : lignes `SUPABASE_*` commentées dans `.env`, API en mode local. Le mot
  de passe de Caddy est la seule barrière. Faille JWT de `require_auth` corrigée.
- **Version téléphone faite** : liste d'offres, filtres repliés, barre de navigation, fenêtre de
  candidature, profil et templates, bouton Scanner. La version PC reste à reprendre.
- **Tri des offres** : niveau `fit_tier` « strong » (Bon profil), règle des 3 ans avec exceptions
  (`src/opportunity_fit.py`), lecture de « X ans d'expérience » en français.
- **VM** : disque de 35 Go avec 25 Go libres, `sudo` sans mot de passe pour `omarajraoui5`,
  `claude-itkeys` lancé avec `--permission-mode bypassPermissions`.
- **France Travail** : clés valides (token OK avec `api_labonneboitev2`). L'API Offres d'emploi
  n'est plus au catalogue, accès à demander via francetravail.io/contact. Le `robots.txt` du site
  interdit `motsCles=`, que le scraper actuel utilise. Omar a choisi de le garder pour l'instant.
  Le HTML d'une fiche ne contient pas le texte de l'offre, seulement titre, lieu et balise meta (contrat, salaire, âge)
  plus dix offres voisines. Sans API, une offre France Travail n'a donc pas de description. « Postuler » passe par `t:ac=`,
  interdit aussi : la candidature reste un clic manuel. La requête ne demande que `typeContrat=CDI,CDD`.

- **Suivi des candidatures** : `sent_at` distingue l'envoi réel de la préparation (`apply_date`). Relance à
  J+3, réglable avec `FOLLOW_UP_DELAY_DAYS`. Bouton « J'ai envoyé ma candidature », même sans CV généré, et
  liste « À relancer » sur l'accueil et dans Candidatures. Lots 1 et 2 de `docs/UX_REVIEW.md` faits.

- **Autres métiers** : parcours sans IA fait et testé, voir `docs/PARCOURS_UTILISATEUR.md`. Omar veut ajouter l'IA
  et le login seulement quand toute l'application sera finie et validée. Ses résultats restent inchangés.

## Reste à faire
1. **Résolveur de liens** (`src/resolver.py`) : branché au scan (`apply_url`, `resolution_*`, `ft_id`)
   et à la fenêtre de candidature. Le gestionnaire France Travail reste à vérifier sur l'API réelle :
   `invalid_scope` le 2026-11-05, accès à demander via francetravail.io/contact.
2. **Génération CV et lettres, encore en panne** : `ANTHROPIC_API_KEY` invalide. Passer à
   `claude-haiku-5-5` et `claude-sonnet-5-5` (`src/generator.py`, `server.py` vers la ligne 1270,
   `src/adapter/__init__.py`) et retirer le pré-remplissage `{`, refusé par ces modèles.
3. **Dashboard** : marque Missora et refonte faites (accueil, menu du haut, offres, kanban). Les
   priorités A, B et C viennent de `fit_status` et `fit_tier`, pas encore du score d'atteignabilité.
   Restent les badges TJM, les filtres TJM et l'estimation du net (phases 3 et 4). Les écrans Profil,
   Templates et Onboarding ont les couleurs et les textes, pas de nouvelle mise en page.
4. **Accès stable (optionnel)** : `deploy/setup_caddy.sh` + port 443, jamais exécuté.
5. **Fusion dans `main`** : pas faite, `deploy/web-access` et `feature/offer-pipeline` en attente.

## Rappels
- Si Omar demande quelque chose, le faire sans demander de confirmation, puis rendre compte.
- Il y avait une autre demande en amont (feature « missions freelance + formateur », spec
  détaillée) mise en pause au profit du déploiement — à reprendre plus tard si demandé.

## Authentification préparée (5 novembre 2026)

- Google OIDC prêt, **désactivé par défaut** si ID/secret Google ou SESSION_SECRET manquent.
  Activation détaillée dans `DEPLOY.md`, origine HTTPS explicite via `MISSORA_PUBLIC_URL`.
- Sessions opaques/révocables en SQLite privée, cookies HttpOnly/Secure/SameSite, state/nonce/PKCE,
  vérification RSA et CSRF. Les administrateurs vérifiés restent sur les fichiers actuels, sans migration.
- Isolation des téléchargements, recompilation, templates, messages, profils et travaux de scan/batch.
  Export et suppression de l'espace personnel dans le Profil. La copie statique publique des offres
  est retirée des builds ; les offres viennent de l'API.
- Parcours sans IA conservé en trois écrans, critères facultatifs reliés au tri. Voir
  `docs/PARCOURS_UTILISATEUR.md` pour les données utilisées et les limites.
- 174 tests Python et huit configurations Chromium avec faux fournisseur OAuth et données temporaires.
  Vrai Google non testé ; identifiants à créer par Omar. Classement et faits d'Omar vérifiés inchangés.
- `docs/OFFER_SELECTION_REVIEW.md` est volontairement laissé non commité et inchangé.

## Tri des offres (5 novembre 2026)

Corrections issues de `docs/OFFER_SELECTION_REVIEW.md`, dans `src/opportunity_fit.py` et `SOFTWARE_RULES` :
CDI annoncé dans le texte, technologie centrale absente du profil, poste de spécialiste, niveau confirmé ou multi niveaux,
titres DevSecOps/SRE/intégrateur, départements franciliens, souhaits qui ne comptent plus comme exigences, fourchette de TJM
traversant le plancher. Chaque verdict porte `fit_rules_version`. Un doute posé par le texte devient une question et baisse
le rang, il n'exclut pas, sauf poste majoritairement sur une technologie hors profil. Cas réels dans `tests/test_offer_triage.py`.

Le scan écrit les rejets et leur motif dans `scan_rejected.json` (titre, entreprise, lieu, source, lien, pas de copie de
l'annonce), visibles dans « Voir les offres écartées ». Ce journal se remplit au prochain scan. Restent à faire : les scores
séparés accessibilité, attractivité et confiance, les faits sourcés, le jeu annoté de référence et les accès aux sources.

## Suivi des candidatures par e-mail (7 novembre 2026)
- `src/mail_tracking.py` lit les e-mails de candidature : confirmations Free-Work et Meteojob, accusés de réception (Teamtailor, SmartRecruiters, Taleez, Welcome Kit…), refus (LeHibou avec raison). Les alertes d'offres sont ignorées. « Sans retour sous 3 semaines… non retenue » n'est pas un refus.
- `track_mail.py messages.json [--dry-run]` applique les e-mails au suivi. Chaque e-mail ne compte qu'une fois (table `mail_events`). Un statut n'est jamais ramené en arrière, un refus sans poste identifiable est laissé à l'utilisateur.
- Aujourd'hui les e-mails viennent du connecteur Gmail de la session Claude ; pour une synchro automatique, Missora aura besoin de sa propre autorisation Gmail (avec le Google OAuth à faire).
- Le 7 novembre : 22 candidatures importées depuis le 30 octobre (21 envoyées, 1 refus). Sauvegarde avant import : `data/backups/applications-avant-gmail.db`.
- Les offres déjà postulées portent une étiquette et ne sont plus proposées sur l'accueil.
