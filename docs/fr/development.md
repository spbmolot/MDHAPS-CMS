# Développement et tests

## Plan du projet

| Chemin | Modifications |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI. Enregistrement des routes dans `api/routes.py`, logique métier dans `services`, modèles et requêtes dans `db` |
| `core/api/alembic/versions` | Migrations ordonnées SQLite et PostgreSQL |
| `core/admin` | Interface de rédaction, pages Next.js, traductions et client de session |
| `themes/default`, `themes/studio` | Deux thèmes publics avec modèle de contenu commun |
| `core/plugin-host`, `examples/plugins` | Service d’extensions et exemples en JavaScript et Python |
| `packages` | SDK, blocs, formulaires, réglages visuels, outils de thèmes, extensions et générateurs de projets |
| `tests`, `core/api/tests` | Scénarios de bout en bout, tests de sécurité, charge, compatibilité et API |
| `deploy`, `infra` | Installation, mises à jour, restauration, supervision et configuration du proxy |
| `tools`, `docs` | Références générées, traductions du guide, attribution et publications |

## Préparer le poste de travail

Pour contribuer, utilisez un clone Git. Installez Node.js 24 à partir de 24.24.0, pnpm 8.15.0 et Python 3.12. La connexion locale nécessite Redis. Préparez Docker Compose ou configurez une instance Redis distincte selon le [guide d’installation](installation.md). Sous Windows, ouvrez le projet avec une lettre de lecteur majuscule, par exemple `D:\Projects\MDHAPS-CMS`. Mélanger les casses peut charger des modules Next.js en double.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

L’installateur compile le SDK, crée `.venv` et configure l’API. Activez cet environnement dans chaque terminal exécutant Python. Sous Linux, lancez cette commande.

```bash
source .venv/bin/activate
```

Dans PowerShell, utilisez la commande d’activation Windows.

```powershell
.\.venv\Scripts\Activate.ps1
```

Depuis la racine, installez les dépendances de test, vérifiez la disponibilité des ports et lancez les applications.

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

Vérifiez l’[administration](http://127.0.0.1:3011), le [thème par défaut](http://127.0.0.1:3010) ou [Studio](http://127.0.0.1:3012) et la [disponibilité éditoriale](http://127.0.0.1:8020/api/health/editorial). Le lanceur démarre l’API et deux applications Next.js avec webpack. Le choix du thème suit `config/theme-settings.json`. Redémarrez le processus après modification du code Python. Arrêtez les applications avec `Ctrl+C`. Redis s’exécute séparément. Pour les services facultatifs, voir [Recherche](search.md) et [Extensions](plugins.md).

## Modifier une fonctionnalité

1. Commencez par un test reproduisant le problème. Pour l’API, couvrez accès autorisés et refusés, saisies invalides et nouvelles tentatives. Pour l’éditeur, pensez aux enregistrements simultanés dans deux onglets et aux changements de langue.
2. Enregistrez la route FastAPI avec contrôle des autorisations. Dans l’administration, utilisez `apiFetch` de `core/admin/lib/api.ts`. Ce client envoie les cookies et renouvelle la session. Mettez les tâches de synchronisation en file dans la même transaction que les modifications du contenu.
3. Pour un modèle partagé, actualisez le SDK, les deux thèmes et les exemples. Visitez directement une page absente et confirmez le véritable statut HTTP 404. Pour les nouvelles commandes, vérifiez libellés longs, affichage mobile, navigation au clavier et sens du texte arabe.
4. Actualisez ensemble toutes les langues publiées du guide. Lancez `pnpm docs:reference` après modification des routes ou paramètres API. Pour les nouvelles dépendances, vérifiez les droits et mentions selon le [guide des licences](licensing.md). Pour ajouter une langue, voir [Localisation](localization.md).

## Migrations

Utilisez une base de développement distincte. Préparez une base vide à la révision actuelle avant de modifier les modèles. Après modification, lancez ces commandes depuis `core/api`. Remplacez le titre d’exemple de migration. Vérifiez le fichier produit, les transformations des données et le retour arrière avant application.

```sh
alembic revision --autogenerate -m "add editorial preview"
```

Utilisez `op.batch_alter_table` pour modifier les colonnes. Conditionnez les index propres à PostgreSQL au dialecte. Gardez la montée et la descente de version fonctionnelles et répétez les contrôles sur chaque moteur avec une valeur de `DATABASE_URL` distincte. Générez la révision une seule fois.

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## Contrôles avant une pull request

Arrêtez le lanceur local avant compilation. Des processus de développement et de compilation écrivant simultanément dans `.next` peuvent endommager la sortie. Lancez ces contrôles à la racine du dépôt.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

Lancez les tests API depuis `core/api`. Vous pouvez préciser un chemin de fichier de test pour diagnostiquer une modification.

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**Attention.** Par défaut, les tests utilisent une base SQLite temporaire. Définir `MDHAPS_TEST_DATABASE_URL` autorise les fixtures à supprimer et recréer les tables de la base choisie. Les tests avec `MEILISEARCH_TEST_URL` vident les index de test. Utilisez pour `CLICKHOUSE_TEST_HOST` une instance séparée avec droits de création et suppression de bases de test. Examinez les contrôles d’intégration ignorés dans le bilan.

Les tests du navigateur créent du contenu et modifient les paramètres. Préparez une base, des téléversements, une configuration et des instances Redis, Meilisearch et ClickHouse dédiés selon la tâche `e2e` de [CI](../../.github/workflows/ci.yml). Créez un administrateur de test et définissez `E2E_ADMIN_EMAIL` et `E2E_ADMIN_PASSWORD`. Libérez les ports des applications. Playwright en local peut réutiliser des processus actifs. Lancez ces commandes depuis la racine.

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## Diagnostiquer la CI et soumettre les modifications

- Si l’installation des dépendances s’interrompt, vérifiez la version de pnpm et la concordance de `pnpm-lock.yaml` avec les manifestes. Après modification volontaire des dépendances, actualisez le fichier de verrouillage avec cette version de pnpm et vérifiez les différences Git.
- Si la compilation réussit en local mais échoue en CI, vérifiez la casse des chemins d’import et installez dans un clone propre. D’anciennes compilations des paquets peuvent masquer des dépendances manquantes.
- En cas d’échec d’un test du navigateur, utilisez le fichier et la ligne du bilan CI. Reproduisez localement pour examiner la première requête en échec. Gardez confidentiels traces Playwright, captures d’écran et données de session. En cas d’échec de connexion, vérifiez Redis et les origines exactes de l’administration dans les paramètres de l’API.
- Avant soumission, examinez `git diff --cached` et `git diff --cached --check`. Excluez secrets, sauvegardes, journaux réels, bases et téléversements clients. Utilisez Conventional Commits, par exemple `fix(admin): keep the preview language`. Les règles de portée figurent dans `.commitlintrc.json`.
- Ouvrez une pull request vers `master`. Expliquez problème, résultat, contrôles et étapes de retour arrière. Joignez des captures sans données personnelles pour les changements d’interface. Pour les paquets publiés, ajoutez une description des changements via `pnpm changeset`. Voir [Consignes de contribution](contributing.md) et [Publications](releases.md).
