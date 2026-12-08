# Éditeur visuel du CV — contrôles du 9 novembre 2026

Les PDF utilisent `data/truth.json`, la version React, une photo à gauche et la
densité normale. Mesures pypdfium2 du bord supérieur du premier caractère,
en mm depuis le haut de la page :

| Version | Photo | Titre | Première section « Profil » |
| --- | --- | --- | --- |
| Avant | 2 cm | 22,485 | 46,002 |
| Avant | 4 cm | 30,080 | 61,191 |
| Zone fixe + overlay | 2 cm | 30,080 | 61,191 |
| Zone fixe + overlay | 4 cm | 30,080 | 61,191 |

Le titre commence désormais à x = 65,388 mm dans les deux cas. La réserve de
45 mm pour la photo et les 5 mm de séparation restent constantes. La hauteur
minimale de la réserve est de 40 mm. Les textes restent dans le flux LaTeX.
Les images PDF de 2 et 4 cm ont été rendues et inspectées ; le test de régression
contrôle aussi les coordonnées du texte à gauche et à droite et la largeur
réelle de la photo rendue.

Vérification interactive tentée avec Flask :5198, Vite :5197 et Chromium :9333.
Le sandbox interdit la création du socket Flask (`Operation not permitted`).
Chromium échoue aussi sur `crashpad ... setsockopt: Operation not permitted`,
y compris avec `--no-zygote --single-process --disable-breakpad`. Aucun service
existant n'a été redémarré. Les processus de test ont quitté ; les gestes souris,
tactiles et le rendu mobile/PC restent à vérifier dans un navigateur autorisé.

Tous les lancements Python de validation utilisent `PYTHON_DOTENV_DISABLED=1`
pour empêcher les imports de l'application de charger `.env`.

## Déplacement de la photo

`photo_offset = {x_mm, y_mm}` utilise les mm A4, avec y positif vers le bas.
Les valeurs non numériques, booléennes ou non finies retombent à zéro. Les
limites ±30 mm en x et ±20 mm en y sont resserrées pour garder toute la photo
dans la page, selon son diamètre, son côté et la densité du document. La même
géométrie est utilisée en Python et dans l'éditeur. Un ancien layout sans
décalage conserve son placement centré dans la nouvelle zone fixe.

Le glisser utilise la largeur affichée de la page (`getBoundingClientRect`),
donc le zoom et la largeur du téléphone ne changent pas la distance en mm.
Le geste modifie un état visuel local ; seul le relâchement valide le décalage
dans le brouillon et déclenche l'aperçu, sans quitter l'éditeur. Échap, perte de
capture et annulation tactile abandonnent le déplacement. Les flèches avec Alt
ajustent la position par pas de 1 mm. « Recentrer la photo » remet x et y à zéro.

Le PDF automatique utilise les textes enregistrés, comme l'aperçu existant :
si le brouillon contient des textes non enregistrés, il faut les enregistrer
avant de compiler. Les réponses d'aperçu arrivées en retard sont ignorées.

`node tests/test_cv_editor.mjs` vérifie les conversions pour des pages de 210,
278, 794 et 1191 pixels de large et les bornes A4 dans les trois densités.
Les tests Python vérifient aussi la persistance et un déplacement réel de
7 mm horizontal et 8 mm vertical dans les PDF, sans déplacement du texte.

## Barre d'outils de texte

La barre est rendue dans le cadre non transformé de la page : ses boutons
gardent une taille de 44 px, y compris avec le zoom. Elle suit le texte édité
ou la réalisation survolée et mesure son rectangle réel après mise en page.
Le placement tient compte de la feuille, du défilement, de la barre principale
et du viewport visible. Elle se place à 8 px au-dessus du texte, sinon 8 px
en dessous, avec un ajustement horizontal aux bords. Le défilement, les
redimensionnements et la saisie recalculent ce placement.

S'il n'y a de place ni au-dessus ni en dessous, les outils flottants sont
masqués ; l'inspecteur conserve ses commandes. Sur téléphone, l'inspecteur
tactile reste le parcours d'édition du texte. Les couleurs Missora de la barre
utilisent les variables existantes ; les textes du CV conservent le survol
et l'édition orange `#c2410c`, texte blanc, contour `#ff5a1f`.

Les tests Node couvrent le choix au-dessus/en dessous, les bords gauche/droit,
des tailles de barre sur une et deux lignes, et l'absence de recouvrement du
texte. Le contrôle visuel réel clair/sombre, PC/mobile et des interactions
reste bloqué par les restrictions navigateur décrites plus haut.

## Validation finale et export Git

- `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m unittest discover tests` :
  **305 tests, OK** (dernière exécution : 240,842 s).
- `node tests/test_cv_editor.mjs` : contrôles photo et barre de texte verts.
- `cd dashboard && npx vite build` : réussi, 87 modules transformés.
- `git diff --check` : aucune erreur.

Le vrai worktree reste sur `codex/cv` au commit
`659d5aac9abc416fdc4dcf817fd6ab77e3530dc7`, avec les modifications présentes dans
ses fichiers. Le sandbox refuse `index.lock` car les métadonnées partagées
résident dans `/home/omarajraoui5/ITKEYS/.git/worktrees/ITKEYS-cv`, hors de sa
zone d'écriture. Les trois commits sont donc préparés dans un dépôt Git
temporaire avec ce même parent, puis exportés dans
`output/cv-editor-review/commits.bundle`, avec des patches individuels. Aucun
push n'a été effectué. Ce dossier contient aussi les quatre PDF et leurs
rendus PNG avant/après, ainsi que les instructions d'import.
