# Recherche de produits e-commerce

Ce projet rassemble les vidéos de Greg Ecom et prépare une méthode chiffrée pour sélectionner des produits avant de construire une boutique ou financer une campagne.

Omar opère depuis Paris, déclare disposer d'un SIRET/SIREN et de Stripe et développera les sites lui-même. Il est ouvert à plusieurs pays de vente et à toutes les catégories ; les candidats seront comparés sur leurs données. Le budget global de démarrage/test est limité à **500 €**, avec un objectif de rentabilisation sans garantie. La recherche commence sans dépense et doit aboutir à un premier candidat à tester, plutôt qu'à plusieurs boutiques financées en parallèle.

## Reprendre le projet

Depuis la VM :

```bash
codex -C /home/omarajraoui5/tiktok-greg-ecom "Lis AGENTS.md et HANDOFF.md, puis reprends la prochaine étape."
```

`AGENTS.md` donne les règles permanentes. `HANDOFF.md` conserve les décisions, l'état réel du travail et les questions ouvertes. Ces fichiers restent sur le disque entre les sessions ; ils ne remplacent pas une sauvegarde de la VM.

## Sources existantes

- `greg_ecom_transcriptions.md` : 116 vidéos du 19 juillet 2025 au 8 novembre 2026, compilées le 9 novembre 2026.
- `transcripts/` : textes, sous-titres et métadonnées par vidéo. Les 116 fichiers actuels indiquent des sous-titres TikTok.
- `Guide_debutant_ecommerce_Google_Ads.pdf` : synthèse de six pages ; `guide.py` contient sa source.
- `run.py`, `captions.py`, `finalize.py`, `frnumbers.py` : collecte, transcription et consolidation historiques.

Les chiffres des vidéos sont déclaratifs et les sous-titres peuvent comporter des erreurs. Les montants quotidiens n'incluent pas toujours les mêmes charges que les bilans mensuels. Aucune niche ou identité de fournisseur n'est confirmée.

## Premier livrable

L'interface web et le pipeline sont dans [web/README.md](web/README.md) : radar, fiches persistantes, import/export CSV, collecte Kickstarter, historique et calculs économiques. Les tests et le build passent ; la mise en ligne est encore bloquée par l'accès réseau de la session. Les dix pistes initiales de l'interface viennent d'une même sélection publique Tetr, sans coûts ni demande inventés ; elles sont distinctes du registre CSV parent, qui reste vide.

La carte des ressources de découverte, demande et fournisseurs est dans [research/RECHERCHE_SOURCES.md](research/RECHERCHE_SOURCES.md). `research/resources.csv` enregistre les sources et leurs limites d'accès ; `research/observations.csv` recevra les observations datées des candidats.

Comparer une première sélection de dix produits réels, avec prix concurrents sourcés, coûts fournisseur et livraison, demande disponible et économie par commande. Dix produits est une taille de travail proposée, pas une promesse de résultat. Tant qu'un coût manque, la conclusion reste incomplète.

`research/products.csv` est le registre des candidats réels, vide au départ. Ajouter une ligne par produit ; conserver les URLs, la date et les hypothèses dans `sources_and_assumptions`. Les taux de conversion ne sont pas connus avant test.

Le calculateur utilise uniquement la bibliothèque standard Python :

```bash
python3 economics.py research/products.csv
python3 economics.py examples/hypothetical_product.csv
python3 -m unittest discover -s tests
```

L'exemple est fictif. Pour 250 € de recette nette de taxes, 130 € de produit livré, 10 € de frais variables et 10 € de provision, la contribution avant publicité est de 100 €. Pour conserver 40 € par commande, le coût d'acquisition cible maximal est de 60 €. À un taux de conversion hypothétique de 1 %, cela correspond à un CPC maximal de 0,60 €.

## Sens des colonnes

Tous les montants d'une ligne utilisent la devise `currency` et une base de taxes cohérente.

| Colonne | Définition |
| --- | --- |
| `product_id`, `product_name`, `market`, `currency` | Identification du candidat, pays cible et devise |
| `net_revenue_per_order` | Recette par commande après taxes sur la vente, avant les frais détaillés ci-dessous |
| `landed_product_cost` | Coût total du produit livré au client, transport et autres coûts d'approvisionnement inclus |
| `variable_fees_per_order` | Frais variables non déjà compris dans les autres colonnes |
| `returns_allowance_per_order` | Provision hypothétique ou mesurée pour retours, remboursements et incidents, sans double comptage |
| `desired_contribution_after_ads` | Contribution souhaitée après publicité, avant charges fixes et impôts sur le revenu ou bénéfice |
| `sources_and_assumptions` | Sources de chaque donnée, base de taxes, date de collecte et hypothèses explicitement identifiées |

Une valeur explicitement nulle s'écrit `0`. Une cellule vide signifie inconnue. Les nombres utilisent un point décimal sans symbole monétaire. Les scénarios à 0,5 %, 1 % et 2 % sont des hypothèses de sensibilité ; ils ne prédisent pas la conversion d'une boutique. Le calculateur ne valide ni le fournisseur, ni la qualité, ni la demande et n'engage aucune dépense.
