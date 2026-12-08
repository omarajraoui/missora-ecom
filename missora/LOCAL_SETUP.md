# Génération locale avec Ollama

Copie de travail : `/home/mhi/missionfreelance/ITKEYS`.
Le dépôt d'origine `/home/mhi/ITKEYS` n'est pas modifié.

Dans le terminal WSL où `ollama ps` fonctionne :

```bash
cd /home/mhi/missionfreelance/ITKEYS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama list
python local_generate.py examples/offer.json
```

Le nom du modèle doit correspondre à `ollama list`. Si nécessaire, ajuster
`OLLAMA_MODEL=qwen3:4B` dans `.env`. Le CLI impose le fournisseur Ollama et ne
bascule jamais vers un service cloud. Aucune clé Anthropic ou Supabase nécessaire.
Un brouillon `output/local_.../summary.json` est produit sans envoyer de candidature.
Remplacer l'offre fictive par une vraie offre dans un autre fichier JSON.

## PDFs

Installer TeX Live côté Linux, avec les fontes utilisées par les templates :

```bash
sudo apt update
sudo apt install texlive-latex-extra texlive-fonts-recommended texlive-fonts-extra texlive-lang-french
python local_generate.py examples/offer.json --pdf
```

Le paquet de fontes peut être volumineux. Les templates `cv_master.tex` et
`letter_master.tex` sont réutilisés. Le contenu généré est échappé comme texte.
Les erreurs de compilation sont signalées, les sources restent dans `output/`.

## Connexion

Valeur par défaut : `OLLAMA_BASE_URL=http://localhost:11434`.
Vérifier depuis le même terminal :

```bash
curl http://localhost:11434/api/tags
```

Si Ollama tourne uniquement sous Windows et n'est pas accessible depuis WSL,
configurer l'accès entre Windows et WSL avant de lancer la génération. Ne pas
exposer Ollama sur un réseau public. Le contexte est fixé à 4096, une requête à
la fois dans le CLI. Ajuster le délai `OLLAMA_TIMEOUT` si nécessaire.

## Périmètre et profil

Les routes de génération et de retouche du serveur respectent `LLM_PROVIDER`.
Le dashboard conserve son authentification/onboarding existant : le CLI permet
de tester indépendamment. Le parsing de CV du serveur reste un parcours cloud
séparé ; il n'est pas utilisé par ce CLI. L'ancien `main.py` reste Anthropic.

Le profil `data/truth.json` a été mis à jour le 27 octobre 2026 à partir du
texte LinkedIn fourni : activité indépendante de novembre 2024 à juin 2026,
Adria de février à juillet 2023, SQLI de mars à août 2022 et stage Mobiblanc ajouté.
L'objectif reste freelance uniquement. Les traductions anglaises des réalisations
sont conservées dans le profil pour éviter une réécriture des faits par le modèle.
Le CLI conserve Paris comme localisation réelle, même pour une offre ailleurs.

Le parcours local fait normalement deux appels Ollama : titre/résumé puis lettre.
Les réalisations sont sélectionnées localement dans le profil. Une lettre refusée
peut déclencher un second essai puis un gabarit factuel signalé. Le délai configuré
est une limite par appel, pas une estimation du temps total. Les temps de génération
sont enregistrés dans `_generation_metrics` ; la progression apparaît dans le dashboard.
Les contrôles de faits et de compilation restent partiels : relire les documents avant envoi.

## Dashboard React du dépôt

Depuis WSL :

```bash
cd /home/mhi/missionfreelance/ITKEYS
./start-local.sh
```

Le premier lancement crée `.venv`, installe les dépendances Python et Node,
puis lance Flask et Vite. Ouvrir **http://localhost:5173** depuis Windows.
Laisser le terminal ouvert ; Ctrl+C arrête les services.
Prérequis : `python3-venv`, npm, Ollama et TeX Live pour la génération PDF.

Le mode local ouvre directement le dashboard avec `data/truth.json` et sans
compte Supabase. Dans **Offres**, le formulaire « Adapter une candidature à une
mission » accepte le titre, l'entreprise, la localisation et la description.
Le parcours existant affiche la progression, les PDFs et leurs téléchargements.
Un avertissement identifie une lettre issue du gabarit factuel.
Le scan existant reste celui du dépôt ; la collecte freelance spécialisée n'est
pas encore implémentée. Aucun résultat fictif n'est injecté dans la liste d'offres.

La configuration locale de l'interface est `VITE_LOCAL_MODE=true` dans
`dashboard/.env.local` (ignoré par Git), ou dans l'environnement du lanceur.
Le fichier `dashboard/.env.example` documente aussi le mode hébergé.

## Vérifier les candidatures

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python verify_documents.py
```

Le second contrôle compile quatre jeux de documents (Java, IA, DevOps en français,
fullstack en anglais) sans appeler de modèle. Le rapport et les huit PDF sont dans
`output/document_verification_20261027/`. Les lettres utilisent un client fictif et
servent à tester le rendu, pas à candidater telles quelles. Les contrôles couvrent
les dates, les réalisations sélectionnées, les rubriques traduites, les placeholders,
le nombre de pages et les débordements LaTeX. Ils ne certifient pas tous les ATS.

Le profil complet conserve les cinq expériences et la formation CPGE. Le CV court
met en avant les deux diplômes supérieurs et les réalisations pertinentes, sans les
listes de technologies répétées après chaque poste ni les détails de mémoires.
Ces choix se règlent dans `document_preferences` de `data/truth.json`.

Après une modification du code Python, arrêter le lanceur avec Ctrl+C et relancer
`./start-local.sh` : Flask est lancé sans rechargement automatique.
