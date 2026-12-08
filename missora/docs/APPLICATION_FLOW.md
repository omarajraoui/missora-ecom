# Candidatures locales

- Cliquer sur une carte d'offre non générée, une ligne de liste ou « Préparer / postuler » ouvre la préparation. Le message est généré automatiquement dans la langue de l'offre.
- Le texte est modifiable. « Copier le message » le sauvegarde et le copie ; « Sauvegarder » conserve les modifications sans copier. Le lien vers la plateforme permet ensuite de le coller dans son formulaire.
- Ollama rédige le message à partir du profil vérifié. Une réponse contenant une compétence non attestée ou un modèle indisponible donne un brouillon factuel. Aucun message n'est envoyé automatiquement.
- Les messages sont conservés par offre et profil dans `data/application_messages/`. Ils sont également présents dans les nouvelles candidatures sauvegardées ; l'onglet Candidatures permet de les retrouver.
- Chaque candidature conserve son propre dossier. Les pièces jointes ont des noms courts : `CV_Omar_Ajraoui.pdf`, `Lettre_Omar_Ajraoui.pdf` ou `Cover_Letter_Omar_Ajraoui.pdf`. Les anciens PDF sont aussi téléchargés sous un nom court.
- Le français utilise le nouvel en-tête photo demandé, avec le titre et le résumé fixés dans `document_preferences.fr_header`. L'anglais utilise `cv_english.tex`, sans photo. Les réalisations restent adaptées à l'offre.
- Le code autonome du préambule et de l'en-tête se trouve dans `docs/latex/en_tete_cv.tex`. L'archive `entete_overleaf.zip` contient ce code et la photo ; choisir pdfLaTeX dans Overleaf.

# Offres

Free-Work et FreelanceRepublik rejoignent WTTJ, France Travail, LinkedIn et les flux distants. Leurs pages publiques sont mises en cache six heures. Les contrats CDI + freelance restent admissibles via leur option freelance. Les fiches sans contrat indépendant confirmé ne sont pas présentées comme missions freelance.

Le scan conserve les dates de publication, de première et dernière détection quand disponibles. L'âge avance même sans nouveau scan. Une expiration explicite ou une publication de plus de 30 jours exclut l'annonce. Une page accessible ne suffit pas à prouver qu'une mission est toujours ouverte : les conditions inconnues restent « À vérifier ».

Les liens de candidature restent inchangés. Le dédoublonnage utilise une version normalisée de l'URL et le titre/entreprise/ville, conserve les liens des autres sources et privilégie la fiche FreelanceRepublik originale. Des missions différentes chez des clients anonymes restent distinctes.

Le dashboard indique combien d'annonces chaque source a renvoyées, ou son indisponibilité au dernier scan. Une source en erreur n'est pas présentée comme n'ayant aucune offre. Les nombres de source sont les annonces lues avant qualification et dédoublonnage.
