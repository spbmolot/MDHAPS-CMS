# MDHAPS en bref

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** associe une API de contenu sous FastAPI, un espace de rédaction sous Next.js et deux thèmes, Default et Studio. Gérez une seule publication ou des installations distinctes pour vos clients.

[Lire le guide](README.md) · [Installation sur serveur](production.md) · [Archives des versions](releases.md) · [Mentions de tiers](../../THIRD_PARTY_NOTICES.md)

## Lancement local

Utilisez Node.js 24.24.0, pnpm 8.15.0, Python 3.12 et Docker avec Compose pour Redis. Sous Windows, ouvrez PowerShell dans un chemin dont la lettre de lecteur est en majuscule. Si vous disposez d’une archive des sources, extrayez-la et sautez les deux premières commandes.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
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

Pour un site existant, [effectuez une sauvegarde et testez la restauration](recovery.md) avant la mise à jour. La mise à jour de MDHAPS de `1.0.0` vers `1.0.1` fait passer le schéma de la base de données de la révision `026` à la révision `027`. La mise à jour de `1.0.1` vers `1.1.0` ne modifie pas le schéma, qui reste à la révision `027`. Si seul le style d’un bloc change, la traduction n’est plus signalée comme obsolète. Le lanceur de développement ne configure pas de serveur web public.

## Communauté et licence

MDHAPS est utilisable gratuitement sous [licence MIT](../../LICENSE), y compris à des fins commerciales. Conservez les mentions de droits d’auteur et de licence lors de la distribution de copies ou de parties substantielles. Les dépendances gardent leurs propres conditions. Voir les [mentions d’attribution et dépôts sources](../../THIRD_PARTY_NOTICES.md).

[Contribuer](contributing.md) · [Signaler un problème de sécurité en privé](security.md) · [Traduire le guide](localization.md)
