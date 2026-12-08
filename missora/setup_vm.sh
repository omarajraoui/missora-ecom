#!/usr/bin/env bash
#
# setup_vm.sh — Installation d'ITKEYS sur une VM Ubuntu/Debian (Google Cloud).
# Idempotent : on peut le relancer sans danger.
#
# Usage :
#   bash setup_vm.sh              # install coeur (Anthropic via .env)
#   SETUP_OLLAMA=1 bash setup_vm.sh   # + Ollama local et un modèle
#
set -euo pipefail

# Se placer à la racine du projet (dossier du script).
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PROJECT_DIR="$(pwd)"
echo "==> ITKEYS — installation dans : ${PROJECT_DIR}"

SUDO=""
if [[ "${EUID}" -ne 0 ]]; then
  SUDO="sudo"
fi

# ── 1. Paquets système ────────────────────────────────────────────────────────
echo "==> [1/5] Paquets système (apt)"
export DEBIAN_FRONTEND=noninteractive
${SUDO} apt-get update -y
${SUDO} apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip \
  texlive-latex-extra texlive-fonts-recommended texlive-fonts-extra texlive-lang-french \
  tmux git curl ca-certificates

# ── 2. Node.js 20 (NodeSource) — apt par défaut est trop ancien pour Vite/React ─
echo "==> [2/5] Node.js"
NEED_NODE=1
if command -v node >/dev/null 2>&1; then
  NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  if [[ "${NODE_MAJOR}" -ge 18 ]]; then
    NEED_NODE=0
    echo "    Node $(node --version) déjà présent (>=18), OK."
  fi
fi
if [[ "${NEED_NODE}" -eq 1 ]]; then
  echo "    Installation de Node.js 20 via NodeSource…"
  curl -fsSL https://deb.nodesource.com/setup_20.x | ${SUDO} -E bash -
  ${SUDO} apt-get install -y nodejs
  echo "    Node $(node --version) / npm $(npm --version) installés."
fi

# ── 3. Environnement Python ─────────────────────────────────────────────────────
echo "==> [3/5] Environnement virtuel Python + dépendances"
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

# ── 4. Dépendances du dashboard ─────────────────────────────────────────────────
echo "==> [4/5] Dashboard (npm)"
( cd dashboard && npm ci )

# ── 5. Ollama (optionnel, opt-in via SETUP_OLLAMA=1) ────────────────────────────
echo "==> [5/5] Ollama (LLM local)"
if [[ "${SETUP_OLLAMA:-0}" == "1" ]]; then
  if ! command -v ollama >/dev/null 2>&1; then
    echo "    Installation d'Ollama…"
    curl -fsSL https://ollama.com/install.sh | ${SUDO} sh
  fi
  OLLAMA_MODEL="${OLLAMA_MODEL:-qwen3:4b}"
  echo "    Téléchargement du modèle ${OLLAMA_MODEL} (peut être volumineux)…"
  ollama pull "${OLLAMA_MODEL}" || echo "    (échec du pull — à relancer manuellement : ollama pull ${OLLAMA_MODEL})"
else
  echo "    Ignoré (SETUP_OLLAMA!=1). Utilisation d'Anthropic via .env, ou relancer avec SETUP_OLLAMA=1."
fi

# ── Fin ─────────────────────────────────────────────────────────────────────────
cat <<EOF

==> Installation terminée.

Prochaine étape : créer le fichier .env à la racine (${PROJECT_DIR}/.env).
  - Depuis WSL :  gcloud compute scp .env massapplier:~/ITKEYS/.env --zone=europe-west9-b
  - Ou copier .env.example vers .env et le remplir :  cp .env.example .env

Choix du fournisseur LLM dans .env :
  - Anthropic : LLM_PROVIDER=anthropic + ANTHROPIC_API_KEY=sk-ant-...
  - Ollama    : LLM_PROVIDER=ollama   (nécessite SETUP_OLLAMA=1 à l'install)

Lancement : voir DEPLOY.md (tmux + tunnel SSH sur le port 5173).
EOF
