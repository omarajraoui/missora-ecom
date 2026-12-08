# Ressources pour découvrir et valider des produits

Recherche du 25 novembre 2026. Objectif : trouver des candidats sourcés compatibles avec un démarrage limité à 500 €, puis vérifier leur économie. Les sources ci-dessous ne donnent pas une liste de produits dont la rentabilité serait garantie.

## Deux façons de chercher une avance

Une avance peut venir d'un accès côté offre : nouveautés d'un fabricant, catalogue professionnel, salon ou relation commerciale. Alibaba décrit les échanges directs et la personnalisation ; la Canton Fair présente des nouveautés et une plateforme d'exposants en ligne. Cela établit l'existence de ces canaux, pas leur rentabilité pour Omar. [Alibaba](https://buyer.alibaba.com/page/how_it_wroks.html), [Canton Fair](https://cz.mofcom.gov.cn/opportunities/art/2026/art_2243893a0d25446e917e85b4663dfdfd.html).

Une autre avance possible est géographique : repérer un besoin déjà visible dans un pays, puis examiner la demande et l'offre dans un autre. C'est notre hypothèse de recherche, pas une observation établie sur un produit. Un marché peu concurrentiel peut aussi avoir peu de demande.

Avec 500 €, la piste proposée est un produit existant et disponible en petite quantité ou à l'unité, avec des conditions de livraison confirmées. Développer un produit inédit ou commander un stock important n'est pas le premier test proposé. Aucun fournisseur n'a été contacté.

## Sources et rôle dans le pipeline

| Source | Ce qu'on peut chercher | Ce que cela ne valide pas |
| --- | --- | --- |
| [Google Trends Explore](https://trends.google.com/trends/explore) | Évolution d'intérêt et requêtes associées en hausse | Volume absolu, achats et bénéfice |
| [Google Keyword Planner](https://support.google.com/google-ads/answer/7337243?hl=fr) | Estimations de recherches et de coût sur Search | CPC Shopping réel et taux de conversion de notre boutique |
| [Google Ads Transparency Center](https://support.google.com/My-Ad-Center-Help/answer/12155361?hl=en) | Annonceurs et annonces par région/date | Chiffre d'affaires et marge d'un concurrent |
| [TikTok Top Ads](https://ads.tiktok.com/resources/help/article/how-to-use-the-top-ads-dashboard?lang=en) | Produits présentés et angles publicitaires par marché | Demande Google et marge du vendeur |
| [Alibaba Buyer Central](https://buyer.alibaba.com/page/how_it_wroks.html) | Identifier des fournisseurs puis préciser devis et échantillon | Coût livré, qualité et conditions d'une commande précise |
| [Canton Fair Online](https://www.cantonfair.org.cn/) | Nouveautés et annuaire d'exposants | Exclusivité ou viabilité d'un petit test |
| [Kickstarter Discover](https://www.kickstarter.com/discover) | Idées de produits et problèmes pris en charge par des projets | Stock livrable et possibilité de distribuer la marque |
| [Maison&Objet et MOM](https://www.maison-objet.com/en/paris/visit/retail) | Autre canal de sourcing pour la maison/décoration | MOQ, prix pro et possibilité d'expédier à l'unité |

`resources.csv` contient neuf ressources avec les liens officiels, la date, les limites et l'accès réellement constaté. Global Sources est conservé comme piste secondaire : son accueil a renvoyé HTTP 429. L'ancien lien TikTok Top Products a redirigé vers Creative Center ; son classement produit n'a pas été vérifié. La documentation TikTok indique un aperçu limité à cinq annonces hors connexion. Aucun classement de produits ni métrique connectée n'a été extrait de ces interfaces.

## Mesures à enregistrer

Pour chaque candidat, conserver les observations brutes dans `observations.csv` : date, URL, pays, période, métrique, valeur, unité et méthode de collecte. Mettre ensuite les données d'économie par commande dans `products.csv`, sans remplir un coût manquant par zéro.

- **Demande** : historique de recherches pertinent, saisonnalité et requêtes portant sur le besoin ou la fonction du produit. Les hausses de recherches ne sont pas des commandes.
- **Concurrence** : prix et livraison d'un échantillon de vendeurs comparables, annonces trouvées, date des observations. Le nombre de résultats d'une recherche n'est pas le nombre de concurrents.
- **Approvisionnement** : identité du vendeur, référence exacte, MOQ, prix à une unité et par palier, coût total livré au pays cible, disponibilité, délai et coût de l'échantillon. Une MOQ ou un coût livré inconnu reste bloquant pour valider le test.
- **Économie** : contribution avant publicité et CPA maximal du calculateur, puis CPC maximal selon plusieurs hypothèses de conversion. Tenir compte du besoin de trésorerie dans les 500 €.
- **Incertitudes** : variantes non comparables, frais exclus, données absentes et conditions à confirmer. Une photo similaire n'établit pas que deux produits sont identiques.

Google Trends normalise ses résultats de 0 à 100 et peut afficher zéro pour un faible volume. Comparer les périodes et termes dans des exports cohérents ; ne pas traiter deux indices normalisés de pays différents comme des volumes comparables. La mention « Breakout » signifie une hausse supérieure à 5 000 %, qui peut partir d'une base faible. [FAQ Google Trends](https://support.google.com/trends/answer/4365533?hl=fr), [requêtes en progression](https://support.google.com/trends/answer/4355000?hl=en-GB).

## Ordre proposé pour la première sélection

1. Réunir une première liste d'idées dans plusieurs catégories depuis les sources de découverte et de fournisseurs. Ne pas limiter les catégories aux préférences supposées d'Omar.
2. Chercher des indices de demande pour le besoin et le produit. Si l'idée vient de TikTok, vérifier séparément sa pertinence pour une acquisition Google.
3. Examiner la concurrence dans un pays de vente précis et une livraison comparable. L'activité d'un annonceur sert d'indice, pas de preuve de rentabilité.
4. Retenir dix candidats documentés pour la comparaison initiale ; laisser les métriques et coûts inconnus vides. Cette taille de sélection est proposée, pas une contrainte validée.
5. Approfondir les fournisseurs des meilleurs candidats. Préparer les questions de devis avant tout contact, qui n'est pas encore autorisé.
6. Alimenter le calculateur dès que les données le permettent, puis proposer un seul test avec plafond de dépense et réserve. Ne pas confondre un score favorable avec un produit gagnant.

Cette session prépare une méthode de veille ; elle n'a installé aucun suivi périodique. Les exports manuels et les accès autorisés précèdent l'automatisation. Aucun accès API, compte, abonnement, achat ou budget publicitaire n'a été engagé.
