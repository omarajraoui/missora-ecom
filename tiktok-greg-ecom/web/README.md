# Product Radar

Tableau de recherche e-commerce privé pour Omar, avec un plafond de démarrage de 500 €. Application React/Vinext sur Cloudflare Workers et stockage D1, publiée avec Sites.

## Fonctionnement

- Radar : recherche, filtres, cartes/liste, sélection, ajout et modification des fiches.
- Économie : inconnus conservés, calcul en centimes, contribution avant publicité, CPA cible et scénarios de CPC.
- Pipeline : collecte du flux public `https://www.kickstarter.com/projects/feed.atom`, sélection heuristique de titres de produits physiques, normalisation des URLs, dédoublonnage, analyse des dossiers et historique durable.
- Échecs : une source bloquée donne un résultat partiel ; les candidats existants sont conservés. Collectes espacées de 15 minutes. Un état en cours dépassant deux minutes devient une interruption récupérable.
- CSV : modèle téléchargeable par `/api/export?template=1`, import de 100 fiches / 1 Mo maximum, export des données du compte. L'import actualise les identifiants existants sans effacer les coûts connus par des cellules vides ni réinitialiser la décision. Effacer un montant connu se fait dans l'éditeur. Un changement partiel de devise est refusé quand des montants existent.
- Sources : neuf ressources documentées par la recherche précédente. Seul le flux Kickstarter est collecté automatiquement dans cette version. Google/Trends et les données fournisseurs passent par les fiches et l'import CSV ; aucune intégration connectée n'est prétendue.
- Simulation : l'exemple fictif est séparé des données réelles et n'est jamais importé dans les candidats.

## Données initiales

Dix pistes publiques de la sélection Tetr (`https://mimproducts.tetr.com/`), relevées le 25 novembre 2026. Elles viennent du même catalogue ; l'échantillon n'est pas représentatif du marché et les descriptions doivent être approfondies. Aucun coût, volume de recherche, prix de gros ou droit de distribution n'est inventé. Ces pistes ne sont pas des recommandations d'achat.

`lib/resources.json` et `lib/candidates.json` sont les sources livrées avec l'application. Les modifications effectuées dans l'interface sont persistées dans D1, par identité utilisateur, et ne réécrivent pas les CSV du dossier parent. L'import/export est le pont explicite avec les fichiers de recherche de la VM.

## Développement et tests

Node 22.13 ou supérieur. Un runtime Node 22 est inclus dans les dépendances de développement pour cette VM (Node système 20).

```bash
npm install
npm run test
npm run typecheck
npm run build
node_modules/node/bin/node --import ./scripts/sites-env.mjs ./node_modules/wrangler/bin/wrangler.js d1 execute DB --local --config dist/server/wrangler.json --persist-to .wrangler/state --file drizzle/0000_gifted_johnny_blaze.sql
npm run dev -- --port 5174
```

La commande `d1 execute` initialise la base locale une seule fois avant le premier lancement ; ne pas la réexécuter sur une base contenant déjà ces tables. L'authentification de développement est simulée par le starter uniquement en local. Ouvrir l'URL locale affichée ou utiliser le transfert de port de la VM ; ne pas exposer le serveur de développement publiquement.

État vérifié le 25 novembre 2026 : tests, TypeScript et build réussis. Le bac à sable de cette session refuse l'écoute réseau (`listen EPERM`), donc le rendu navigateur n'a pas été vérifié. La publication Sites n'a pas abouti : la synchronisation Git échoue sur la résolution de `git.chatgpt-team.site`. Aucun lien public ou privé en service n'est confirmé. Reprendre la publication sur le même identifiant conservé dans `.openai/hosting.json` après rétablissement du réseau.

Les tests moteur couvrent calculs, données manquantes, montants invalides, scénarios, parsing Atom, CSV et URLs. Les tests API exécutent les véritables gestionnaires avec SQLite en mémoire, les migrations produites par Drizzle, une liaison D1 simulée et un flux distant fictif. Ils vérifient isolation, import atomique, concurrence, erreurs fournisseur, reprise d'état et export. Les tests ne certifient pas la disponibilité du flux réel.

Pour les outils lancés directement : `node_modules/node/bin/node`. Les tests sont exécutés directement plutôt qu'au travers du processus enfant `node --test` de cet environnement, qui a retourné un résultat limité au fichier sans exécuter les huit cas.

## Stockage et publication

L'identité est fournie par l'hébergement Sites (`oai-authenticated-user-id`). Toutes les requêtes de données exigent cette identité ; les mutations refusent une origine différente. L'application ne fait confiance à ces en-têtes que derrière le dispatch Sites. Ne pas exposer directement un serveur acceptant ces en-têtes comme système d'authentification.

Le manifeste `.openai/hosting.json` conserve l'identifiant du site et déclare D1 sous `DB`. Les migrations dans `drizzle/` sont appliquées par Sites avant publication. Elles ne contiennent que le schéma ; les dix pistes sont initialisées par utilisateur lors de son premier accès, avec une opération idempotente.

Le build utilise le helper Sites `scripts/build-site.mjs` du plugin installé. Les informations de publication et leurs limites de vérification sont conservées dans `../HANDOFF.md`. Aucun compte publicitaire, paiement, achat ou contact fournisseur n'est déclenché par cette application.
