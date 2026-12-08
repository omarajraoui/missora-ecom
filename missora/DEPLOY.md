# Déploiement d'ITKEYS sur la VM Google Cloud

VM cible : **`massapplier`** — zone **`europe-west9-b`** (IP ext. `34.163.231.86`).
Principe : l'appli tourne en **loopback** sur la VM (API `127.0.0.1:5001`, dashboard
`127.0.0.1:5173`). On y accède par **tunnel SSH**, **sans ouvrir aucun port** dans le
pare-feu. Claude Code tourne à distance dans `tmux`.

---

## 1. Cloner le dépôt (sur la VM)

```bash
gcloud compute ssh massapplier --zone=europe-west9-b
# puis, sur la VM :
git clone https://github.com/omarajraoui/ITKEYS.git
cd ITKEYS
```

## 2. Installer (sur la VM)

```bash
bash setup_vm.sh
# ou, pour installer aussi Ollama + un modèle local :
SETUP_OLLAMA=1 bash setup_vm.sh
```

Installe : Python + venv + dépendances, Node 20, dépendances du dashboard, TeX Live
(pour les PDF), tmux. Voir `setup_vm.sh`.

## 3. Copier le `.env` depuis WSL (sur ta machine)

Le `.env` n'est **pas** versionné. Depuis WSL, à la racine du projet local :

```bash
gcloud compute scp .env massapplier:~/ITKEYS/.env --zone=europe-west9-b
```

Ou créer le `.env` directement sur la VM : `cp .env.example .env` puis l'éditer.

Choix du fournisseur LLM dans `.env` :
- **Anthropic** : `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY=sk-ant-...`
- **Ollama**    : `LLM_PROVIDER=ollama` (nécessite `SETUP_OLLAMA=1` à l'étape 2)

## 4. Lancer dans tmux (sur la VM)

```bash
cd ~/ITKEYS
tmux new -s itkeys

# Fenêtre 1 — API Flask (port 5001)
.venv/bin/python server.py

# Ctrl-b c pour une 2e fenêtre — Dashboard Vite (port 5173)
cd ~/ITKEYS/dashboard
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Détacher tmux : `Ctrl-b d`. Réattacher plus tard : `tmux attach -t itkeys`.

> Raccourci : `./start-local.sh` lance les deux d'un coup, mais **force**
> `LLM_PROVIDER=ollama` et le mode local sans Supabase. Pour utiliser Anthropic ou
> Supabase sur la VM, préférer le lancement manuel ci-dessus (il respecte le `.env`).

## 5. Tunnel SSH vers le dashboard (sur ta machine)

Ouvre un tunnel du port 5173 de la VM vers ton poste — aucun port pare-feu ouvert :

```bash
gcloud compute ssh massapplier --zone=europe-west9-b -- -L 5173:localhost:5173
```

Laisser cette session ouverte, puis ouvrir dans le navigateur local :

```
http://localhost:5173
```

Le dashboard appelle `/api`, que Vite relaie en interne vers `127.0.0.1:5001` sur la VM.
(Pas besoin de tunneliser 5001 séparément.)

## 6. Claude Code à distance (sur la VM)

```bash
gcloud compute ssh massapplier --zone=europe-west9-b
tmux new -s claude      # ou: tmux attach -t claude
claude
```

---

## Récapitulatif des commandes VM

| Étape | Où | Commande |
|------|----|----------|
| Cloner | VM | `git clone https://github.com/omarajraoui/ITKEYS.git && cd ITKEYS` |
| Installer | VM | `bash setup_vm.sh` (ou `SETUP_OLLAMA=1 bash setup_vm.sh`) |
| `.env` | WSL | `gcloud compute scp .env massapplier:~/ITKEYS/.env --zone=europe-west9-b` |
| API | VM (tmux) | `.venv/bin/python server.py` |
| Dashboard | VM (tmux) | `cd dashboard && npm run dev -- --host 127.0.0.1 --port 5173 --strictPort` |
| Tunnel | WSL | `gcloud compute ssh massapplier --zone=europe-west9-b -- -L 5173:localhost:5173` |
| Accès | Navigateur | `http://localhost:5173` |
| Claude Code | VM | `tmux` puis `claude` |

---

## Always-on (systemd + tmux)

Garde l'appli allumée en permanence (redémarre au boot et après crash) et une session
Claude persistante joignable depuis le téléphone. Services **utilisateur** (pas de root).
Prérequis : `.env` créé, `setup_vm.sh` déjà passé.

```bash
cd ~/ITKEYS

# 1. Autoriser les services utilisateur à tourner sans session connectée
loginctl enable-linger "$USER"

# 2. Installer les units de l'appli (services utilisateur)
mkdir -p ~/.config/systemd/user
cp deploy/itkeys-api.service deploy/itkeys-web.service ~/.config/systemd/user/
systemctl --user daemon-reload

# 3. Activer + démarrer
systemctl --user enable --now itkeys-api itkeys-web

# 4. Vérifier
systemctl --user status itkeys-api itkeys-web --no-pager
curl -s -o /dev/null -w "API: %{http_code}\n" http://127.0.0.1:5001/api/offers
```

- **itkeys-api** : Flask sur `127.0.0.1:5001` (redémarre au boot/crash).
- **itkeys-web** : dashboard Vite sur `127.0.0.1:5173`.

Logs : `journalctl --user -u itkeys-api -f` (idem `itkeys-web`).

### Claude Code Remote Control (joignable depuis le téléphone / claude.ai/code)

Service **système** (sudo) qui lance `claude remote-control` en permanence. La VM apparaît
alors comme device `itkeys-vm` dans l'app Claude (onglet Code) et sur claude.ai/code.
Prérequis : avoir lancé `claude` une fois en interactif pour **se connecter à ton compte**
(Pro/Max requis). Le login se fait une seule fois, par toi.

```bash
sudo cp deploy/claude-itkeys.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now claude-itkeys.service
systemctl status claude-itkeys --no-pager
journalctl -u claude-itkeys -f          # suivre le démarrage / la connexion
```

- `Restart=always` → reconnexion auto après crash ou reboot.
- `--name itkeys-vm` = le nom affiché dans l'app.
- `MemoryHigh/Max` plafonnent la RAM. ⚠️ VM à 4 Go : si un **autre** service Claude
  (ex. `solsnatcha`) tourne déjà, surveille la RAM (`free -h`) ; earlyoom conseillé.

> L'API reste en **loopback**. Sans `SUPABASE_URL`, elle n'a aucune authentification : le mot
> de passe de Caddy est la seule barrière. Ne jamais exposer directement les ports 5001 et 5173.

---

## Accès web sans root (actuel) : tunnel Cloudflare + Caddy

Aucun port ouvert, aucun `sudo`. Caddy (mot de passe) écoute sur `127.0.0.1:8088` et
`cloudflared` crée un tunnel sortant vers une adresse `*.trycloudflare.com`.

- Binaires : `~/.local/bin/caddy`, `~/.local/bin/cloudflared`
- Config et mot de passe (hors dépôt) : `~/.config/itkeys/Caddyfile`, `~/.config/itkeys/dashboard-password`
- Services : `deploy/itkeys-proxy.service`, `deploy/itkeys-tunnel.service`
- Build du dashboard requis : `cd dashboard && npm run build` (avec `VITE_LOCAL_MODE=true` dans `dashboard/.env`)

```bash
cp deploy/itkeys-proxy.service deploy/itkeys-tunnel.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now itkeys-proxy itkeys-tunnel

# Retrouver l'adresse publique (elle change à chaque redémarrage du tunnel)
journalctl --user -u itkeys-tunnel --no-pager | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1
```

Limites : l'adresse n'est pas stable et le trafic passe en clair chez Cloudflare.

## Accès web stable (pas encore appliqué) : Caddy + HTTPS + port 443

`deploy/setup_caddy.sh` publie le dashboard sur `https://34-163-231-86.sslip.io` et agrandit la
partition racine. Il demande root, et le port 443 doit être ouvert dans GCP. Le script n'a
encore jamais été exécuté.


## Session Claude permanente `itkeys-ssh`

`deploy/claude-ssh-keepalive.service` vérifie toutes les 30 secondes que la session tourne, et la
relance dans tmux sans approbations si elle s'est arrêtée, y compris après un redémarrage.

```bash
cp deploy/claude-ssh-keepalive.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now claude-ssh-keepalive
tmux attach -t itkeys-ssh   # reprendre la main sur le PC, si elle a été relancée par le service
```

Une relance rouvre la conversation indiquée dans `~/.config/itkeys/ssh-session-id`. Sans ce fichier, elle en ouvre une nouvelle.

## Connexion Google Missora (préparée, désactivée par défaut)

La connexion Google est activée **uniquement lorsque les trois variables** `GOOGLE_CLIENT_ID`,
`GOOGLE_CLIENT_SECRET` et `SESSION_SECRET` sont renseignées. Si l'une manque, le mode actuel reste
utilisé, avec le mot de passe Caddy et les espaces locaux existants. Ne renseigner aucune de ces
valeurs tant qu'Omar ne souhaite pas activer le login. Le frontend lit le mode au démarrage via
`GET /api/auth/session` : aucun secret ni identifiant OAuth n'est intégré au JavaScript.

### Préparer les identifiants depuis le PC

1. Dans [Google Cloud Console](https://console.cloud.google.com/), créer ou sélectionner un projet,
   puis ouvrir **Google Auth Platform** (ou « API et services → Écran de consentement OAuth »).
2. Configurer le nom Missora, l'adresse de support et l'audience. Pour un premier essai, conserver
   l'application en test et ajouter l'adresse d'Omar et celles des testeurs autorisés. Demander seulement
   les scopes **openid, email, profile** : aucun accès à Gmail, au calendrier ou aux contacts.
3. Récupérer l'origine HTTPS publique actuelle de Missora (l'adresse visible dans le navigateur).
   Le tunnel `trycloudflare.com` change d'adresse s'il redémarre. **Ne pas redémarrer le tunnel pour
   configurer Google.** Pour un accès durable, préférer ensuite un domaine HTTPS stable maîtrisé.
4. Créer un **client OAuth de type Application Web**. Enregistrer exactement cette URI de redirection :

   ```text
   https://ADRESSE-PUBLIQUE-ACTUELLE/api/auth/google/callback
   ```

   Elle est construite par Missora à partir de `MISSORA_PUBLIC_URL`, jamais depuis un en-tête Host
   fourni par le visiteur. Pas de joker, pas de chemin supplémentaire, pas de slash final après
   `callback`. Une origine JavaScript autorisée n'est pas nécessaire au flux serveur ; si la console
   la demande, indiquer seulement l'origine HTTPS, sans `/api/...`.
5. Enregistrer l'ID et le secret dans un gestionnaire de secrets ou directement dans `.env` sur la VM,
   avec les droits de fichier appropriés. Ne les transmettre ni dans un chat, ni dans un ticket, ni dans Git.
   Générer `SESSION_SECRET` avec un gestionnaire de mots de passe : au moins 32 octets aléatoires.
   `.env.example` contient les noms sans valeurs ; il ne faut pas y copier les valeurs réelles.
6. Compléter `.env` avec les cinq paramètres suivants, sans modifier les données d'Omar :

   ```dotenv
   GOOGLE_CLIENT_ID=
   GOOGLE_CLIENT_SECRET=
   SESSION_SECRET=
   MISSORA_PUBLIC_URL=
   ADMIN_EMAILS=
   ```

   Dans le vrai `.env`, mettre les identifiants, le secret aléatoire et l'origine **HTTPS sans chemin**
   dans `MISSORA_PUBLIC_URL`. `ADMIN_EMAILS` doit contenir l'adresse Google exacte d'Omar, en minuscules
   (plusieurs administrateurs éventuels séparés par des virgules). Ce paramètre donne accès aux
   données du propriétaire : n'y mettre aucun testeur ordinaire.

   Le mode Supabase historique n'est pas nécessaire pour Google ; ne pas le réactiver pour cette opération.
   Si Google refuse une adresse de tunnel ou exige une vérification de domaine, utiliser un domaine
   stable qu'Omar contrôle ; ne pas contourner les contrôles du fournisseur.

### Activer sans perdre les données ni l'adresse du tunnel

7. Installer les dépendances de `requirements.txt`, dont `cryptography` pour vérifier les signatures
   des ID tokens Google, puis publier le frontend :

   ```bash
   .venv/bin/pip install -r requirements.txt
   cd dashboard
   npx vite build
   ```

8. **Avant de redémarrer l'API**, vérifier `GET /api/scan/status` dans le compte propriétaire et vérifier
   qu'aucun processus `scan_jobs.py` n'est actif. Si un scan est en cours, attendre sa fin. Ensuite :

   ```bash
   systemctl --user restart itkeys-api
   ```

   Ne redémarrer **ni `itkeys-tunnel` ni `itkeys-proxy`**. Le mot de passe Caddy reste en place ; Google
   ajoute l'identification de chaque compte, il ne supprime pas cette barrière d'accès.
9. Ouvrir Missora dans un nouveau contexte de navigateur, passer Caddy et utiliser « Continuer avec
   Google ». Le compte Google dont l'e-mail vérifié figure dans `ADMIN_EMAILS` utilise directement
   **`data/`, `output/` et les templates actuels**, sans copie ni migration. Vérifier ses offres et ses
   préférences avant toute action d'écriture. Un autre compte reçoit un dossier indépendant sous
   `data/users/google-<empreinte du subject>/` et les trois écrans d'onboarding sans IA.
10. Tester déconnexion/reconnexion et, avec un compte de test réel autorisé par Google, vérifier que
    celui-ci ne voit aucune donnée d'Omar. Chaque compte peut exporter et supprimer son propre espace
    dans **Profil → Mes données**. La suppression demande de saisir `SUPPRIMER` et ferme toutes ses
    sessions Missora ; elle ne supprime pas le compte Google. Exporter avant toute suppression.

### Tunnel, sessions et retour au mode actuel

- Si l'origine publique change, mettre à jour **l'URI de redirection dans Google Cloud et
  `MISSORA_PUBLIC_URL` dans `.env`**, puis redémarrer uniquement l'API, après la fin des scans.
  Les cookies sont propres à l'hôte : il faudra se reconnecter sur la nouvelle adresse. Ne pas chercher
  à conserver une ancienne URI de tunnel qui n'appartient plus à cette instance.
- Les sessions sont opaques, révocables et expirent après sept jours. Les cookies sont `HttpOnly`,
  `Secure`, `SameSite=Lax`, sans domaine partagé et avec préfixe `__Host-`. Les tokens Google ne sont
  pas conservés. Le serveur vérifie signature RS256, audience, émetteur, dates, `nonce`, e-mail vérifié,
  un `state` à usage unique lié au navigateur et le vérificateur PKCE. Le CSRF est requis pour les
  mutations ; le frontend le garde en mémoire, sans exposer le cookie de session au JavaScript.
- La base des sessions est `data/.auth/sessions.sqlite`, exclue de Git et des exports utilisateur.
  Elle contient des empreintes des sessions, pas les cookies bruts. La traiter comme un fichier privé,
  ne pas la publier, et l'inclure uniquement dans une sauvegarde serveur protégée si nécessaire.
- Changer `SESSION_SECRET` invalide les cookies existants (leurs empreintes ne correspondent plus).
  Déconnexion et suppression révoquent les sessions en base. Les codes OAuth et leurs exceptions
  détaillées ne doivent pas apparaître dans les journaux.
- Pour désactiver Google, vider les trois variables puis redémarrer seulement l'API, hors scan.
  **Ce retour rétablit le mode Caddy/local**, où tout visiteur possédant le mot de passe Caddy peut
  retrouver le compte local du propriétaire. Les espaces `X-Workspace` historiques ne sont pas une
  authentification multi-utilisateur. Ne pas partager cette configuration comme un service public.
- Les builds ne contiennent plus la copie historique `scan_results.json` dans les fichiers publics :
  les offres passent par l'API protégée. Aucun changement du classement du propriétaire n'est nécessaire.

Références : [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect),
[sécurité des cookies et CSRF Flask](https://flask.palletsprojects.com/en/stable/web-security/).
**Validation réalisée avec un faux fournisseur OAuth local et des données temporaires ; le vrai
Google n'a pas été testé, faute d'identifiants.** Aucun identifiant réel n'a été ajouté au dépôt.
