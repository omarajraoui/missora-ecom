# Sauvegardes chiffrées Missora

`scripts/backup.sh` ne charge jamais `.env`. Fournir ses variables via le shell ou cron.
Python standard, GnuPG et, pour la copie distante facultative, gsutil suffisent.
Aucun service n'est modifié.

## Configuration

- `BACKUP_PASSPHRASE_FILE` : chemin d'un fichier non vide, propriétaire courant,
  permissions **600**, hors dépôt et hors dossiers sauvegardés. Créer ce fichier
  avec un éditeur privé et conserver sa phrase de passe séparément : elle sera
  indispensable à la restauration. Ne jamais la mettre dans une commande, Git ou cron.
- `BACKUP_DIR` : défaut `~/missora-backups`, hors de `data/`.
- `BACKUP_GCS_URI` : facultatif, préfixe `gs://bucket/dossier`. Utilise l'identité gsutil
  déjà configurée. Les archives restent chiffrées. La rétention locale est de 30 jours ;
  pour GCS, prévoir une règle de cycle de vie du bucket séparément.
- `BACKUP_DATA_DIR` et `BACKUP_TEMPLATES_DIR` : facultatifs, par défaut les dossiers
  `data/` et `templates/` du dépôt. Utiles pour les tests ou un déploiement différent.

Le script copie les fichiers personnels, JSON, profils, photos et templates, et utilise
`sqlite3.Connection.backup()` pour **chaque** base, y compris `.auth/`, `users/` et les
anciennes bases sous `data/backups/`. Les transactions WAL validées sont incluses.
Chaque base a son propre instantané cohérent ; plusieurs bases distinctes ne forment
pas une transaction globale. Les JSON invalides ou bases corrompues font échouer la sauvegarde.

Exclusions : `output/` à tout niveau, caches, `*_cache.json`, fichiers temporaires,
compagnons SQLite WAL/SHM/journal, `.env` et `.env.*`. Les liens symboliques ne sont pas suivis.
Les données temporaires en clair restent dans un dossier privé supprimé à la sortie.
Seule une archive `.tar.gz.gpg` finale, permissions 600, est conservée. Le fichier de
phrase de passe est lu directement par GnuPG, sans passer sa valeur dans les arguments.
Le chiffrement est AES256 avec S2K itéré/salé au maximum GnuPG ; aucun agent n'est nécessaire.
Une erreur GCS conserve la copie locale et renvoie un échec. Les exécutions simultanées
sont empêchées par verrou.

## Cron proposé, à installer manuellement

```cron
30 3 * * * BACKUP_PASSPHRASE_FILE=/home/omarajraoui5/.config/missora/backup-passphrase BACKUP_DIR=/home/omarajraoui5/missora-backups /home/omarajraoui5/ITKEYS-sec/scripts/backup.sh
```

Ajouter `BACKUP_GCS_URI=gs://bucket/dossier` à cette ligne pour activer la copie distante.
Aucun cron n'est installé par ces scripts.

## Contrôle sans restauration en place

```bash
BACKUP_PASSPHRASE_FILE=/home/omarajraoui5/.config/missora/backup-passphrase scripts/restore_check.sh
```

La dernière archive locale (date UTC dans son nom) est déchiffrée dans un répertoire
privé temporaire. Le contrôle refuse les chemins sortants et liens d'archive, lance
`PRAGMA integrity_check` sur chaque base et vérifie chaque JSON. Il ne remplace aucun
fichier de l'application. Un code de sortie non nul signale un échec.

Les tests utilisent uniquement un faux dossier de données et une phrase éphémère de test :

```bash
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m unittest discover tests -p test_backups.py
```
