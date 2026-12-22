# Gérer les sites clients

## Isoler les environnements clients

Définissez `FLEET_DIR` uniquement sur l’API de l’agence. Utilisez un chemin absolu vers un dossier à accès contrôlé hors de la copie de travail et des fichiers publics téléversés. Redémarrez l’API. Une seule installation d’agence possède le registre. Attribuez à chaque client sa base, ses secrets, ses fichiers, ses ports et ses instances Redis et de recherche. Les noms d’index de recherche peuvent coïncider entre sites.

1. Ouvrez `/sites` en tant que `admin` ou `super_admin` avec `users:manage` et `settings:manage`. Sous Identité visuelle, définissez le nom de l’agence, la couleur d’accent et éventuellement le logo. Le design des sites clients et les préférences personnelles restent indépendants.
2. Choisissez le modèle magazine ou Studio. Donnez au projet un code unique comme `forma-studio`. Vérifiez les ports générés dans `sites/forma-studio/instance.json` et récupérez confidentiellement les identifiants initiaux dans `private/forma-studio.json` au sein du registre. Changez le mot de passe dès la première connexion.
3. Préparez un Redis isolé. Cet exemple PowerShell suppose une instance locale prête sur le port 6388 et un nouveau site dans le dossier indiqué. Attendez le message de disponibilité, puis vérifiez le site depuis la console.

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## Délégation et exploitation

Créez un compte sous Accès. Sélectionnez le client et enregistrez l’affectation. Le rôle `fleet_client` affiche les résumés des sites attribués. Modifier du contenu nécessite un rôle distinct sur le site concerné. Connectez-vous en tant que client restreint pour vérifier que les autres sites, les sauvegardes et les actions d’exploitation sont inaccessibles.

Avec Tout vérifier, contrôlez l’état des services, les versions, la dernière sauvegarde et l’historique des opérations. Sauvegardez le site avant de mettre à jour le CMS, le thème ou les extensions et vérifiez le résultat ensuite. Enregistrer un domaine n’en prouve pas la propriété. Pour le lancement public, configurez DNS, processus de production et TLS, vérifiez le fragment du proxy et appliquez-le après chaque changement de domaine. Le lanceur local sert au développement. Voir [Déploiement sur serveur](production.md) et [Restauration](recovery.md).
