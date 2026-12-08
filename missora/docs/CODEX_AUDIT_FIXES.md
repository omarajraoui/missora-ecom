# Correctifs Codex de l’audit du 9 novembre 2026

## Disponibilité et mobilité

Les messages et relances lisent `available_from` (date ISO) et `mobility` (booléen)
dans les préférences validées de l’espace. Les fonctions peuvent aussi recevoir ces
faits depuis le profil. Une date passée autorise « immédiatement », une date future
est affichée, une date absente ou invalide ne donne lieu à aucune affirmation.
Une ville du candidat doit venir de son profil. Sans adresse connue, les PDF
n’utilisent plus Paris par défaut.

Le profil d’Omar contenait déjà `available_from: "2026-11-07"` et `mobility: true` :
aucune modification de ses données n’était nécessaire. Les brouillons générés sont
recalculés lorsque ces préférences changent ; les textes relus par l’utilisateur restent conservés.

## Finalisation et interruptions

`src.generator.finalize_documents` est utilisé par la route interactive et par
`generate_for_offer`, donc les lots et `auto_cv`. Il réalise les contrôles du texte,
la compilation, les contrôles des deux PDF, les avertissements, les fichiers de
résultat et le suivi. Une réalisation non attestée bloque la compilation. Les
contrôles PDF et sémantiques partiels nécessitent toujours une relecture ; les
avertissements de mise en page restent visibles et ne bloquent pas la préparation.

La génération interactive dispose d’une admission bornée **dans le processus API**.
Les valeurs par défaut autorisent deux générations actives et quatre en attente,
avec une active et une en attente par espace. Un refus renvoie HTTP 429 et un texte
français. Une réponse fermée libère son admission ; si un appel fournisseur est déjà
parti, son travail finit avant de rendre le créneau. Les progrès sont drainés pour
éviter un thread bloqué. Une interruption ne laisse donc pas un compteur « en cours »
sans travail associé. Les travaux en attente ne sont pas persistés et peuvent être
relancés après un arrêt du processus. Une interruption pendant la finalisation peut
laisser une candidature terminée dans le suivi ; recharger le suivi avant de relancer.

Les limites d’admission supposent un seul processus API, comme le serveur actuel.
Plusieurs processus API nécessiteraient un coordinateur partagé. Elles ne limitent
pas les lots ; la compilation conserve son sémaphore existant.

## Variables d’environnement ajoutées

| Variable | Défaut | Usage |
| --- | --- | --- |
| `LLM_USER_MONTHLY_BUDGET_USD` | `2` | Plafond mensuel de chaque espace, en plus du plafond global existant. |
| `LLM_MODEL_PRICES_JSON` | `{}` | Tarifs par nom exact de modèle, `[entrée, sortie]` en USD par million de tokens. Un modèle sans tarif connu est refusé avant l’appel. |
| `GENERATION_MAX_RUNNING` | `2` | Générations interactives actives dans le processus API. |
| `GENERATION_MAX_WAITING` | `4` | Générations interactives en attente dans le processus API. |
| `GENERATION_USER_MAX_RUNNING` | `1` | Générations actives par espace. |
| `GENERATION_USER_MAX_WAITING` | `1` | Générations en attente par espace. |

Exemple de structure **avec un nom et des montants fictifs, à remplacer par le tarif vérifié** :
`LLM_MODEL_PRICES_JSON='{"nom-exact-du-modele":[0.2,0.8]}'`.
Aucun tarif OpenAI/compatible n’est supposé automatiquement. Le chemin Anthropic
conserve sa table existante. Les montants non finis ou négatifs sont refusés.
Les réservations des deux fournisseurs utilisent la même transaction SQLite et
le même identifiant d’espace, y compris dans les threads de génération. Les
anciennes dépenses sont rattachées à l’espace `local` lors de la migration du registre.
Une réponse sans usage ou un délai dépassé conserve sa réservation prudente.

## Données personnelles et sources

Les lettres rejetées sont diagnostiquées dans `<espace>/diagnostics`, supprimé avec
le compte et isolé des téléchargements PDF. Les anciens diagnostics du dossier
historique `output/diagnostics` ne sont pas redistribués automatiquement : leur
propriétaire ne peut pas être établi avec certitude. La suppression du compte local
efface aussi ce dossier avec la sortie locale ; pas de suppression globale lors de
la suppression d’un autre compte.

Les brouillons locaux de l’éditeur sont effacés au changement de compte/espace,
à la déconnexion, à l’expiration de session et après suppression du compte. Les
chargements en vol ne peuvent pas réenregistrer un brouillon après effacement.

Les scans suivants mémorisent `last_success_at` pour chaque source. Les anciens
scans sans historique affichent « Non connue ». Le panneau affiche les états
`ok`, `partial`, `error`, les offres lues et les offres `carried_over`. Il ne change
pas la qualification des sources, notamment les erreurs partielles traitées par Claude.

## Vérification

Résultat final : 387 tests Python réussis, deux scripts de tests JavaScript réussis
et build Vite réussi. Les 30 tests Python supplémentaires couvrent les six points.

- `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m unittest discover tests`
- `node tests/test_audit_frontend.mjs` et `node tests/test_cv_editor.mjs`
- `cd dashboard && npx vite build`
- Test navigateur prêt : `PLAYWRIGHT_CORE_PATH=/chemin/vers/playwright-core node tests/test_audit_browser.cjs`
  (Chromium système, API simulée, 390 et 1440 px, thèmes clair/sombre, captures dans `/tmp`).
  Dans le sandbox de cette session, Chromium échoue au démarrage avec
  `setsockopt: Operation not permitted` ; le contrôle visuel et du débordement reste à exécuter.

Aucun `.env` lu, aucun fournisseur LLM appelé pendant les tests, aucune dépendance
ajoutée, aucun service redémarré, aucun push.
