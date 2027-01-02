# Publication des sources et du guide

**`2.0.0-rc.1` est une version candidate. Utilisez uniquement une copie de test isolée. Conservez le code précédent, sauvegardez les données et vérifiez le retour en arrière avant la mise à jour.**

## Passage à la version candidate

La branche `maintenance/1.9` fournit la version de transition `1.9.1` avec vérification des fichiers de sauvegarde et révision `031` de la base. Conservez le code avec la sauvegarde du site. Depuis `2.0.0-beta.3`, la révision reste `032`. Pour revenir en arrière, restaurez ensemble les données et le code correspondant.

Le passage de `2.0.0-beta.2` à `2.0.0-rc.1` nécessite la migration `031` → `032`. Mettez à jour ensemble l’API, les processus en arrière-plan et l’administration. Vérifiez la [sauvegarde](recovery.md), la [file de rédaction](content.md), les [traductions](translations.md) et les [conditions de mise en ligne](seo.md) avant de continuer.

La migration `032` indexe les étiquettes des contenus existants et des traductions publiées. Le site utilise cet index pour filtrer les contenus par étiquette et trouver des articles similaires. Chaque modification d’étiquette met à jour l’index dans la même transaction. Mesurez la durée de la migration `032` sur une copie du site. Suspendez les écritures pendant la mise à jour et prévoyez assez d’espace disque pour la sauvegarde et l’index des étiquettes.

## Choisir les téléchargements

Téléchargez les fichiers de `2.0.0-rc.1` sur la [page de la version](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1). Vérifiez les sommes de contrôle avant de décompresser les archives.

| Fichier                        | Rôle                                                                                            |
| ------------------------------ | ----------------------------------------------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Sources Linux avec installateurs et exemples de configuration                                   |
| `mdhaps-2.0.0-rc.1.zip`             | Mêmes fichiers au format ZIP pour Windows                                                       |
| `manifest.json`                | Révision Git, versions des outils, chemins, tailles, autorisations et SHA-256 de chaque fichier |
| `SHA256SUMS`                   | Sommes de contrôle des deux archives sources et du manifeste                                    |
| `mdhaps-2.0.0-rc.1-docs.zip`        | Guide hors ligne en dix langues                                                                 |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | Somme de contrôle du guide                                                                      |

Utilisez les fichiers nommés par le projet. Les archives Source code automatiques de GitHub peuvent différer par leur contenu et leurs sommes de contrôle. L’installation télécharge les dépendances par le réseau. Pour lire le guide hors ligne, extrayez toute son archive et ouvrez `index.html` dans le dossier obtenu.

## Vérifier un téléchargement

Téléchargez l’archive de votre plateforme et `SHA256SUMS` dans le même dossier. Confirmez dépôt, tag et provenance des sommes de contrôle avant d’exécuter l’installateur. Une somme de contrôle détecte une corruption mais ne prouve pas à elle seule l’identité de l’éditeur. À la moindre différence, arrêtez-vous et téléchargez à nouveau les fichiers correspondants de la même version.

Sous Linux, exécutez ces commandes dans le dossier de téléchargement. Pour vérifier les trois fichiers ensemble, téléchargez les deux archives et le manifeste et lancez `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

Sous Windows, utilisez PowerShell. Choisissez un chemin d’extraction inutilisé.

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Après vérification, ouvrez `mdhaps-2.0.0-rc.1` et suivez le [guide d’installation](installation.md). Conservez le manifeste et l’archive pour pouvoir restaurer cette version précise lors d’un retour arrière.

## Compilations locales pour les responsables du projet

Utilisez un clone propre de la branche de publication. Vérifiez les versions dans `.node-version` et `package.json`, activez un environnement Python 3.12 et installez les dépendances. Si Linux fournit uniquement `python3`, utilisez-le à la place de `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

La version du site dans `package.json`, celle du projet dans `core/api/pyproject.toml` et `__version__` dans `core/api/app/__init__.py` doivent correspondre. Validez les changements par un commit avant l’empaquetage. L’outil lit `HEAD` avec les fins de ligne originales de Git pour rendre les paquets sources reproductibles. Modifications locales, changements indexés et fichiers non suivis restent hors des archives sources. Le générateur HTML lit la copie de travail.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

Les sources se trouvent dans `dist/release` et le guide hors ligne dans `dist/manual`. Utilisez des dossiers de sortie vides pour une nouvelle compilation. Vous pouvez changer le dossier de sortie des sources. Cet exemple vérifie aussi la correspondance entre le tag demandé et le numéro de version.

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

L’outil compare chemins, types de fichiers, modes et contenus des deux archives à Git. Il refuse liens, collisions de casse, fichiers d’environnement locaux et données d’exécution courantes dans les répertoires sources. Examinez manuellement les changements avant l’envoi. Un filtre de chemins ne détecte pas un secret intégré au code. Vérifiez aussi [Licences et attribution](licensing.md).

## Contrôles et brouillons sur GitHub

Évaluez cette version sur des copies isolées. La version stable 2.0 exige l’accord de chaque propriétaire et 30 jours d’observation par projet. Vérifiez les demandes et le CRM pour les services, la validation et la publication pour un média, l’importation et la recherche pour un catalogue. Corrigez les erreurs critiques et résolvez les pertes de données ou les écarts inexpliqués avant la publication. La durée de prise en charge de la branche 1.x reste à définir.

1. La [CI](../../.github/workflows/ci.yml) teste la mise à jour avec SQLite et le [contrôle de retour arrière](../../.github/workflows/profile.yml) la vérifie avec PostgreSQL en accédant au site via nginx. Les deux tests partent du code de `v1.0.0`, font passer le schéma de `026` à `032` et vérifient que la version précédente et ses données peuvent être restaurées. Pour répéter le test SQLite en local, exécutez `python deploy/installers/recovery_drill.py --require-node-build` dans un clone Git contenant le tag de la version.
2. Testez une version candidate en lançant manuellement [Source distribution](../../.github/workflows/distribution.yml) dans Actions. Linux et Windows créent et vérifient les deux archives, extraient le format natif, contrôlent les prérequis de l’installateur et installent les dépendances selon le fichier de verrouillage.
3. Recherchez `mdhaps-source-Linux`, `mdhaps-source-Windows` et `mdhaps-offline-manual` dans les résultats de CI. Les artefacts sont conservés 14 jours. Une exécution manuelle se termine sans créer de version.
4. Après la décision de publier seulement, poussez un nouveau tag tel que `v2.0.0-rc.1` pour le commit vérifié. Protégez les tags `v*` par les règles du dépôt. La création du tag relance la CI et le test de mise à niveau et retour arrière. En cas de succès, une tâche distincte dotée de `contents: write` contrôle manifestes, sommes de contrôle et commit marqué. Elle joint les fichiers d’une même construction des sources et de la construction séparée du guide à un [brouillon non publié](https://cli.github.com/manual/gh_release_create).
5. Ouvrez le brouillon, vérifiez les pièces jointes et ajoutez les instructions de migration et de retour arrière aux notes de version. Si l’envoi a été interrompu, inspectez d’abord tout brouillon partiel. Un responsable du projet publie la version. La [publication des paquets sur npm](../../.github/workflows/release.yml) et la [mise à jour des serveurs](../../.github/workflows/deploy.yml) sont des opérations distinctes.

Les deux vérifications couvrent le passage `1.2.0` → `1.3.0` sans modification du schéma et les mises à jour depuis `1.3.0` et `1.3.1` vers la version actuelle. La commande suivante teste cette dernière mise à jour et le retour en arrière. Comparez les fiches, les fichiers et les correspondances d’import.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Prévision de compatibilité en lecture seule

Dans `core/api` de la version candidate, définissez `DATABASE_URL` pour une copie de test, `CONFIG_DIR` et `THEMES_DIR`. Pour les extensions actives, faites pointer `PLUGINS_DIR` vers une copie de leurs fichiers. SQLite exige une base hors ligne sans journal ni WAL non vide. PostgreSQL utilise une seule transaction en lecture seule. Les deux commandes produisent du JSON sans appeler de services externes.

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

La première commande vérifie les prérequis de la version 2.0.0-rc.1. La seconde estime la compatibilité avec la version 2.0.0 à partir des schémas, blocs de page, thèmes, extensions, intégrations et files d’attente connus. La version de l’API suit la cible par défaut. Utilisez `--target-api`, `--target-sdk` et `--target-plugin-api` pour préciser les versions. Sur le site de test 1.9.0, le thème actif Default accepte la version 1.9 et renvoie `theme_incompatible` pour la version 2.0 en raison de la limite `<2.0.0`. Utilisez une version du thème déjà testée. Modifier la limite ne prouve pas la compatibilité.

Le code de sortie 0 indique l’absence de blocage connu, 1 une erreur de vérification et 2 des blocages ou des informations manquantes. Corrigez les problèmes signalés dans `blockers`, documentez les points de `unknowns` et examinez `warnings` et `not_checked`. Consignez séparément les dérogations approuvées avec leur motif, le responsable et la date de réexamen. Elles ne lèvent pas l’échec du contrôle. Relancez la vérification après correction.

## Répétition de la mise à niveau et du retour en arrière

À la racine d’un clone de confiance doté de l’étiquette `v1.3.1`, préparez Python 3.12 avec les dépendances de l’API, Docker pour Redis et les outils PostgreSQL dans `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`). Sous Linux, utilisez un compte sans privilèges. L’exemple utilise une copie conservée des sources 1.9.1 dans `../mdhaps-1.9.1` sans supposer qu’une étiquette ait été publiée. Choisissez un nouveau nom de rapport.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

Pour SQLite et PostgreSQL, vérifiez trois parcours avec restauration de la sauvegarde. Passez de 1.3.1 à 2.0.0-rc.1 directement ou via la copie conservée de 1.9.1. Le troisième parcours part de 1.9.1. Répétez `--via` dans l’ordre croissant pour les versions intermédiaires précédant la dernière 1.x.

Chaque étape vérifie la révision de la base, le contenu, sa traduction, les blocs, le fichier multimédia, le formulaire et les demandes reçues. Elle teste aussi une nouvelle publication et une nouvelle demande. Pour le [retour en arrière](recovery.md), l’archive initiale est restaurée dans une autre base vide avec l’ancien code. Les données de la sauvegarde doivent subsister et les enregistrements de test ultérieurs disparaître. En production, suspendez les écritures au préalable ou convenez du transfert des modifications postérieures à la sauvegarde.

Comparez `preflight_before` et `preflight_after`. Les blocages ou inconnues restants font échouer le test. Avec `--require-2`, `two_ready` confirme la réussite des six scénarios. GitHub exige une étiquette publiée pour la dernière 1.x à partir de 1.9.1. Une copie locale suffit pour la répétition. Pour cette version candidate, GitHub vérifie le code source de l’étiquette `v1.9.1`. Le brouillon de la version candidate utilise `--draft --prerelease`.

**Résultats de la version 1.9.0.** Sous Windows, les six essais de mise à niveau et de retour en arrière ont réussi avec SQLite 3.49.1 et PostgreSQL 17.6. En 1.3.1, `schema_upgrade_required` signalait la révision 028. Après migration vers 031, les six contrôles ont renvoyé `no_blockers_found`. La restauration a préservé tous les contenus et demandes vérifiés des sauvegardes.

## Installation à neuf et redémarrage

Les [contrôles de charge et de mise à niveau](../../.github/workflows/scale.yml) et les [contrôles d’installation](../../.github/workflows/installation-rehearsal.yml) précèdent la création du brouillon de version. Ces derniers couvrent les répertoires vierges, le redémarrage des processus, la mise à niveau, la restauration et Studio sous Linux et Windows. En local, installez les dépendances du flux de travail, dont Chromium. Sur les machines Windows hébergées, `--tcp-fixture` active un émulateur Redis.

Avec `--clean`, les deux thèmes sont installés séparément, Studio est testé en dix langues et les processus sont relancés. Sous Linux avec Redis installé, ajoutez `--redis-server` pour vous passer de Docker.

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Vérifiez séparément un véritable redémarrage sur des machines de test Windows et Linux vierges. La sonde crée des publications, des formulaires et des demandes. Installez la version 1.3.1 sur la machine et lancez les commandes depuis une copie distincte de la version candidate sur cette même machine. Remplacez `https://cms.test` par une origine HTTPS dont le nom pointe vers l’adresse IP locale de la machine. Utilisez `--ca` pour une autorité de certification de test. Conservez le même fichier de suivi hors de l’installation. Pour Studio, répétez toutes les étapes sur un site distinct avec un autre fichier de suivi, l’import de `examples/studio` et `--theme studio`.

Définissez temporairement les variables d’environnement `MDHAPS_ADMIN_EMAIL` et `MDHAPS_ADMIN_PASSWORD`. Vérifiez la connexion, la publication et la réception d’une demande.

Sur chaque serveur de test Windows et Linux fraîchement installé, exécutez `installed` puis `rebooted` avec la version `2.0.0-rc.1`. Pour Studio, ajoutez `--theme studio` aux deux commandes. Entre les étapes, redémarrez uniquement le serveur de test. Ne lancez aucun service à la main avant le second contrôle. La sonde compare les identifiants de la machine et du démarrage, vérifie le lancement automatique de l’API, de l’administration, du thème et du service des extensions ainsi que les publications et demandes enregistrées. Utilisez un fichier distinct par serveur.

L’exemple décrit le cycle complet depuis une version antérieure. Pour vérifier la version candidate elle-même, changez la version dans les deux premières commandes et arrêtez-vous après le contrôle du redémarrage.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Redémarrez le système manuellement, rétablissez les variables et attendez le démarrage des services. La sonde vérifie que la même machine a redémarré.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Créez et vérifiez une sauvegarde, mettez le site à niveau vers la version 2.0.0-rc.1 et contrôlez les données anciennes et nouvelles.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

Restaurez le code 1.3.1 et les données sauvegardées en conservant le fichier de suivi.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Vérifiez les publications et demandes initiales. Les données propres à la version candidate doivent avoir disparu. Conservez les résultats pour chaque système et chaque thème. Un redémarrage automatique des processus ne prouve pas celui de la machine.

Le résumé des contrôles d’une même version omet les adresses et les identifiants des machines et des données. Fournissez un fichier distinct par système pour la version candidate. Le code 0 exige les deux systèmes et deux démarrages différents sur chaque machine. Vérifiez séparément l’authenticité des fichiers.

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## Suivi des trois pilotes

Gardez le fichier hors du dépôt. Attribuez des codes anonymes distincts au site de services, à la publication et au catalogue. Indiquez les références des autorisations et des contrôles, les RTO et RPO convenus en secondes, la date de début UTC et 30 jours consécutifs avec leurs références de rapport. Notez chaque jour les problèmes critiques ouverts, pertes de données confirmées et omissions inexpliquées. N’inscrivez zéro qu’après vérification.

Transférez les anciens relevés dans le nouveau modèle. Saisissez les mesures dans `actual_rto_seconds` et `actual_rpo_seconds`. Elles doivent respecter les limites convenues. Justifiez les quatre contrôles du modèle de chaque projet.

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

Il faut un résultat d’envoi ou de publication, aucune perte ni omission pendant la période et aucun problème critique ouvert à la fin. Le modèle vide échoue. L’équipe vérifie les autorisations et les documents et décide de la publication.
