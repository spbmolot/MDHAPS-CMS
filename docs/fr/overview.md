# MDHAPS en bref

**`2.0.0-rc.1` est une version candidate. Utilisez uniquement une copie de test isolée. Conservez le code précédent, sauvegardez les données et vérifiez le retour en arrière avant la mise à jour.**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** associe une API de contenu sous FastAPI, un espace de rédaction sous Next.js et deux thèmes, Default et Studio. Gérez une seule publication ou des installations distinctes pour vos clients.

[Lire le guide](README.md) · [Installation sur serveur](production.md) · [Archives des versions](releases.md) · [Mentions de tiers](../../THIRD_PARTY_NOTICES.md)

## Lancement local

Utilisez Node.js 24.24.0, pnpm 8.15.0, Python 3.12 et Docker avec Compose pour Redis. Sous Windows, ouvrez PowerShell dans un chemin dont la lettre de lecteur est en majuscule. Vérifiez la somme de contrôle de l’archive locale et extrayez-la dans un nouveau dossier. Partez de son dossier parent. Vérifiez que `package.json` indique `2.0.0-rc.1`.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

À l’invite, saisissez votre propre adresse électronique et votre mot de passe d’administration. L’installateur crée l’environnement Python, installe les paquets selon le fichier de verrouillage de l’espace de travail, prépare la configuration locale et applique les migrations de base de données. Consultez le [guide d’automatisation](installation.md) pour `node install.js --yes`, une instance Redis existante ou PostgreSQL. Gardez tous les secrets hors de Git.

| Service                          | Adresse locale                                                |
| -------------------------------- | ------------------------------------------------------------- |
| Administration                   | [http://127.0.0.1:3011](http://127.0.0.1:3011)                |
| Thème par défaut                 | [http://127.0.0.1:3010](http://127.0.0.1:3010)                |
| État de l’API                    | [Contrôle de disponibilité](http://127.0.0.1:8020/api/health) |
| API interactive en développement | [OpenAPI](http://127.0.0.1:8020/docs)                         |

## Premiers pas

- [Publiez une première page](first-site.md), créez des mises en page dans l’[éditeur visuel](visual-editor.md) et révisez les [traductions](translations.md).
- Ajoutez des [formulaires](forms.md), la [recherche](search.md) et les [analyses](analytics.md). La recherche nécessite Meilisearch et les analyses ClickHouse.
- Vérifiez les [liens et le SEO](seo.md), [transférez du contenu](transfer.md) et gérez les [sites clients](fleet.md).
- Connectez un [client headless](api.md), créez des [thèmes](themes.md) et ajoutez des [extensions](plugins.md).

## Compilation et vérification

Utilisez une copie de travail avec les dépendances installées et Python 3.12 dans le PATH. La commande `pnpm docs:build` crée le guide hors ligne avec recherche dans `dist/docs/index.html`. L’archive source est construite à partir des fichiers enregistrés dans le commit `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## Passer à MDHAPS 2.0.0-rc.1

Le passage de `1.3.1` à `2.0.0-rc.1` nécessite la migration `032`. Mettez à jour ensemble l’API, l’administration et le thème actif. La comparaison des traductions change sous PostgreSQL. La migration laisse les pages existantes intactes. Voir [Vérification des traductions](translations.md).

Si vous partez de la version 1.9.1 ou `2.0.0-beta.2`, faites passer la base de `031` à `032`. Les thèmes Default et Studio livrés avec la version candidate déclarent la plage `>=1.8.0 <2.1.0` pour le CMS et l’API. La compatibilité est vérifiée avec le contrat `2.0.0`. Répétez la [vérification préalable](releases.md) pour vos propres thèmes et extensions.

La branche `maintenance/1.9` fournit la version de transition `1.9.1` avec vérification des fichiers de sauvegarde et révision `031` de la base. Conservez le code avec la sauvegarde du site. Depuis `2.0.0-beta.3`, la révision reste `032`. Pour revenir en arrière, restaurez ensemble les données et le code correspondant.

Évaluez cette version sur des copies isolées. La version stable 2.0 exige l’accord de chaque propriétaire et 30 jours d’observation par projet. Vérifiez les demandes et le CRM pour les services, la validation et la publication pour un média, l’importation et la recherche pour un catalogue. Corrigez les erreurs critiques et résolvez les pertes de données ou les écarts inexpliqués avant la publication. La durée de prise en charge de la branche 1.x reste à définir.

Avant de mettre à jour un site existant, [sauvegardez-le et testez la restauration](recovery.md). Lors de la [mise à jour du serveur](production.md), utilisez l’API, l’interface d’administration et le thème actif de la même version. Le passage de `1.0.1` à `1.2.0` fait passer la base de la révision `027` à `028`. Une nouvelle table relie les brouillons à leurs sources. Le retour au schéma précédent supprime ces liens, mais conserve les brouillons et les fichiers téléversés.

Lors du passage de `1.2.0` à `1.3.1`, la base de données reste à la révision `028`. Mettez à jour les dépendances de l’API à partir de `core/api/requirements.txt` pour installer `dnspython`. Si vous utilisez votre propre client d’importation, envoyez `rights: true` pour l’aperçu et l’importation. Ajoutez `confirm: true` pour créer les brouillons après vérification.

Essayez un ensemble de pages dans l’[éditeur visuel](visual-editor.md). Dès leur enregistrement, les styles globaux s’appliquent à tout le thème. L’[assistant d’importation](transfer.md) permet de vérifier les adresses et de créer des brouillons à publier séparément.

## Communauté et licence

MDHAPS est utilisable gratuitement sous [licence MIT](../../LICENSE), y compris à des fins commerciales. Conservez les mentions de droits d’auteur et de licence lors de la distribution de copies ou de parties substantielles. Les dépendances gardent leurs propres conditions. Voir les [mentions d’attribution et dépôts sources](../../THIRD_PARTY_NOTICES.md).

[Contribuer](contributing.md) · [Signaler un problème de sécurité en privé](security.md) · [Traduire le guide](localization.md)
