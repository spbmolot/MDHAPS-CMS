# Publication des sources et du guide

## Choisir les téléchargements

Téléchargez tous les fichiers d’une même version sur la [page des versions de MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases). Les noms de fichiers ci-dessous correspondent à la version `1.3.1`.

| Fichier                        | Rôle                                                                                            |
| ------------------------------ | ----------------------------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | Sources Linux avec installateurs et exemples de configuration                                   |
| `mdhaps-1.3.1.zip`             | Mêmes fichiers au format ZIP pour Windows                                                       |
| `manifest.json`                | Révision Git, versions des outils, chemins, tailles, autorisations et SHA-256 de chaque fichier |
| `SHA256SUMS`                   | Sommes de contrôle des deux archives sources et du manifeste                                    |
| `mdhaps-1.3.1-docs.zip`        | Guide hors ligne en dix langues                                                                 |
| `mdhaps-1.3.1-docs.zip.sha256` | Somme de contrôle du guide                                                                      |

Utilisez les fichiers nommés par le projet. Les archives Source code automatiques de GitHub peuvent différer par leur contenu et leurs sommes de contrôle. L’installation télécharge les dépendances par le réseau. Pour lire le guide hors ligne, extrayez toute son archive et ouvrez `index.html` dans le dossier obtenu.

## Vérifier un téléchargement

Téléchargez l’archive de votre plateforme et `SHA256SUMS` dans le même dossier. Confirmez dépôt, tag et provenance des sommes de contrôle avant d’exécuter l’installateur. Une somme de contrôle détecte une corruption mais ne prouve pas à elle seule l’identité de l’éditeur. À la moindre différence, arrêtez-vous et téléchargez à nouveau les fichiers correspondants de la même version.

Sous Linux, exécutez ces commandes dans le dossier de téléchargement. Pour vérifier les trois fichiers ensemble, téléchargez les deux archives et le manifeste et lancez `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

Sous Windows, utilisez PowerShell. Choisissez un chemin d’extraction inutilisé.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Après vérification, ouvrez `mdhaps-1.3.1` et suivez le [guide d’installation](installation.md). Conservez le manifeste et l’archive pour pouvoir restaurer cette version précise lors d’un retour arrière.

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

L’outil compare chemins, types de fichiers, modes et contenus des deux archives à Git. Il refuse liens, collisions de casse, fichiers d’environnement locaux et données d’exécution courantes dans les répertoires sources. Examinez manuellement les changements avant l’envoi. Un filtre de chemins ne détecte pas un secret intégré au code. Vérifiez aussi [Licences et attribution](licensing.md).

## Contrôles et brouillons sur GitHub

1. La [CI](../../.github/workflows/ci.yml) teste la mise à jour avec SQLite et le [contrôle de retour arrière](../../.github/workflows/profile.yml) la vérifie avec PostgreSQL en accédant au site via nginx. Les deux tests partent du code de `v1.0.0`, font passer le schéma de `026` à `028` et vérifient que la version précédente et ses données peuvent être restaurées. Pour répéter le test SQLite en local, exécutez `python deploy/installers/recovery_drill.py --require-node-build` dans un clone Git contenant le tag de la version.
2. Testez une version candidate en lançant manuellement [Source distribution](../../.github/workflows/distribution.yml) dans Actions. Linux et Windows créent et vérifient les deux archives, extraient le format natif, contrôlent les prérequis de l’installateur et installent les dépendances selon le fichier de verrouillage.
3. Recherchez `mdhaps-source-Linux`, `mdhaps-source-Windows` et `mdhaps-offline-manual` dans les résultats de CI. Les artefacts sont conservés 14 jours. Une exécution manuelle se termine sans créer de version.
4. Après la décision de publier seulement, poussez un nouveau tag tel que `v1.3.1` pour le commit vérifié. Protégez les tags `v*` par les règles du dépôt. La création du tag relance la CI et le test de mise à niveau et retour arrière. En cas de succès, une tâche distincte dotée de `contents: write` contrôle manifestes, sommes de contrôle et commit marqué. Elle joint les fichiers d’une même construction des sources et de la construction séparée du guide à un [brouillon non publié](https://cli.github.com/manual/gh_release_create).
5. Ouvrez le brouillon, vérifiez les pièces jointes et ajoutez les instructions de migration et de retour arrière aux notes de version. Si l’envoi a été interrompu, inspectez d’abord tout brouillon partiel. Un responsable du projet publie la version. La [publication des paquets sur npm](../../.github/workflows/release.yml) et la [mise à jour des serveurs](../../.github/workflows/deploy.yml) sont des opérations distinctes.

Les deux contrôles couvrent aussi `1.2.0` → `1.3.0` et la mise à jour depuis `1.3.0` vers le code actuel sans changement de schéma. La commande ci-dessous permet de tester localement cette dernière mise à jour et le retour en arrière. Comparez les contenus, les fichiers et les correspondances avec les sources.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```
