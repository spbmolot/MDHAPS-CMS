# Installer et mettre à jour MDHAPS

**`2.0.0-rc.1` est une version candidate. Utilisez uniquement une copie de test isolée. Conservez le code précédent, sauvegardez les données et vérifiez le retour en arrière avant la mise à jour.**

Pour le développement sur poste de travail, utilisez le lanceur local. Il écoute sur l’interface de bouclage et exécute Next.js en mode développement. Pour un site public, utilisez l’installateur Linux ou Windows Server sur un serveur dédié. Ces scripts installent des paquets, modifient les paramètres des services et du proxy et peuvent faire émettre un certificat.

## Choisir les sources

Vérifiez la somme de contrôle de l’archive locale et extrayez-la dans un nouveau dossier. Partez de son dossier parent. Vérifiez que `package.json` indique `2.0.0-rc.1`.

Si vous partez de la version 1.9.1 ou `2.0.0-beta.2`, faites passer la base de `031` à `032`. Mesurez la durée de la migration `032` sur une copie du site. Suspendez les écritures pendant la mise à jour et prévoyez assez d’espace disque pour la sauvegarde et l’index des étiquettes.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## Prérequis locaux

- Node.js `>=24.24.0 <25`, pnpm `8.15.0`, Python `3.12` avec `venv` et `pip`.
- Docker avec Compose v2 prenant en charge `up --wait` ou instance Redis existante. Pour une instance distincte, définissez `MDHAPS_REDIS_URL` avant la vérification. Redis est indispensable aux sessions d’administration.
- Accès réseau aux registres de dépendances et répertoire de travail accessible en écriture. Sous Windows, utilisez une lettre de lecteur majuscule au démarrage, par exemple `D:\Projects\MDHAPS-CMS`.
- SQLite est inclus. PostgreSQL nécessite une base existante et un utilisateur autorisé à créer et à migrer le schéma.

Si nécessaire, installez la version imposée de pnpm. Cette commande npm globale modifie le gestionnaire de paquets de la machine. Si la détection automatique choisit le mauvais interpréteur, faites pointer `MDHAPS_PYTHON` vers l’exécutable Python.

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

Le contrôle préalable lit l’arborescence des sources et vérifie les versions des outils. Il n’installe aucun paquet, ne crée aucune base, ne lance aucun conteneur et ne se connecte à aucune base externe. Vérifiez que le démon Docker fonctionne avant l’installation réelle.

## Premier démarrage local

```sh
node install.js
node start.js --check
node start.js
```

À l’invite, indiquez l’adresse électronique de l’administrateur et un mot de passe unique de 8 caractères minimum et 72 octets UTF-8 maximum. L’installateur demande confirmation et masque la saisie interactive du mot de passe.

1. L’installation crée `.venv`, installe les dépendances de `core/api/requirements.txt` et `pnpm-lock.yaml` et compile le SDK.
2. Sans URL Redis externe, Compose lance uniquement Redis sur `127.0.0.1:6381`. L’installation crée `core/api/.env` avec des secrets aléatoires pour l’application, les sessions et la revalidation. Gardez ce fichier confidentiel.
3. L’installateur vérifie Redis, effectue les mêmes migrations et crée les mêmes rôles et le même administrateur que `core/api/app/db/init_db.py`. La base locale par défaut est `data/mdhaps.db`.
4. `node start.js --check` contrôle les fichiers installés, les ports libres, la configuration de l’API et Redis. Le lanceur attend `/api/health/editorial` avant de démarrer les deux interfaces. La première requête peut prendre plus de temps pendant que Next.js compile la page.

| Composant | URL par défaut | Port personnalisé |
| --------- | -------------------------------------------------------- | ------------- |
| Site      | [http://127.0.0.1:3010](http://127.0.0.1:3010)           | `THEME_PORT`  |
| Admin     | [http://127.0.0.1:3011](http://127.0.0.1:3011)           | `ADMIN_PORT`  |
| API       | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT`    |

Utilisez toujours le même nom d’hôte pour l’administration et l’API. Au démarrage, le lanceur lit le thème actif dans `config/theme-settings.json`. Le thème par défaut utilise le port `3010` et Studio le port `3012`. Arrêtez le lanceur avec `Ctrl+C`. Les services Compose continuent de fonctionner. Une fois l’API arrêtée, utilisez `docker compose stop redis` pour arrêter uniquement le Redis fourni. Relancez-le avec `docker compose up -d --wait redis`.

## Installer Studio avec des exemples

Pour un nouveau site, choisissez Studio avant la première installation. La base de données et le dossier de configuration doivent être vides. Le programme crée six contenus et 54 traductions. Ouvrez [Studio](http://127.0.0.1:3012/services/house?lang=ar) et vérifiez la lecture de droite à gauche. Une réinstallation conserve vos modifications. Ignorez cette option pour un site standard.

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## Automatisation locale

Fournissez `MDHAPS_ADMIN_EMAIL` et `MDHAPS_ADMIN_PASSWORD` via l’environnement de l’étape d’installation. Gardez le mot de passe hors de l’historique du shell, des journaux et du dépôt. Dans un terminal interactif, une invite masquée permet de le fournir uniquement pour cette étape. En CI, injectez les deux valeurs depuis votre coffre de secrets et exécutez directement `node install.js --yes`. En cas d’identifiants manquants, une erreur survient avant l’installation des dépendances.

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| Paramètre facultatif | Exemple | Effet |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | PostgreSQL pour l’installation locale. Utilisez le codage en pourcentage pour les identifiants dans l’URL. |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | Utilise ce Redis sans Docker. Une instance existante peut aussi utiliser `rediss://`. |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | Interpréteur servant à créer l’environnement virtuel. |

Relancez l’installation avec la même adresse d’administration pour réparer les dépendances ou migrer une copie locale de développement après mise à jour des sources. Le mot de passe existant et les secrets générés sont conservés. L’installateur refuse un fichier `core/api/.env` créé manuellement, une base SQLite sans rattachement ou un changement d’URL de connexion sur une installation gérée. Pour un nouveau site, utilisez un dossier vide. Sauvegardez séparément les données et les identifiants avant tout changement de version.

## Étapes suivantes

Connectez-vous à l’URL d’administration et suivez [Créer votre premier site](first-site.md). Pour les services facultatifs, consultez [Recherche](search.md), [Analyses](analytics.md) et [Extensions](plugins.md). Reportez-vous à [Déploiement sur serveur](production.md) pour l’installation automatique et les mises à jour, à [Sauvegarde et restauration](recovery.md) pour protéger les données et à [Dépannage](troubleshooting.md) en cas d’échec d’un contrôle.
