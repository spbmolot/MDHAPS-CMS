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

## Mettre à jour un groupe de sites

Indiquez dans `FLEET_RELEASE_DIR` le répertoire d’une version vérifiée. Contrôlez les sites et sélectionnez-en un à dix dans l’ordre voulu. La première étape traite un site, la suivante jusqu’à trois et la dernière jusqu’à six. Confirmez chaque étape suivante. Les sites sont traités un par un. Si les fichiers de la version changent ou si un contrôle échoue, la file s’arrête avant le site suivant.

La fiche indique la version du CMS, le domaine, le certificat et les opérations disponibles. Pour SQLite, utilisez `data/site.db`. Pour PostgreSQL, attribuez une base et un rôle distincts, définissez `DATABASE_URL` dans `core/api/.env` avec le préfixe `postgresql+asyncpg://` et installez les outils clients PostgreSQL. Si les migrations PostgreSQL changent, mettez le schéma à jour séparément pendant une maintenance. Fleet s’arrête avant de remplacer le code.

Avant de mettre à jour chaque site du groupe, Fleet crée une sauvegarde et teste sa restauration. Vous pouvez aussi lancer ce test séparément. Il couvre la base, les médias, les paramètres, les correspondances d’importation, la recherche, la connexion, une publication et un envoi de formulaire d’essai. Fleet conserve la date du dernier contrôle réussi, sa durée et l’âge de la sauvegarde au début du test. Cet âge indique la période de perte de données possible. Par défaut, le test utilise un processus distinct et une base temporaire. Si la recherche est active, installez `meilisearch` sur le serveur de test.

Pour tester sur un autre serveur, indiquez dans `FLEET_RECOVERY_RUNNER` le chemin absolu d’un programme de confiance. Il transmet l’archive par un canal sécurisé à l’entrée standard de la première commande ci-dessous et renvoie uniquement son JSON. L’archive contient des secrets. Les domaines publics exigent un observateur indépendant. Définissez `FLEET_PROBE_RUNNER` pour lancer de la même manière la deuxième commande depuis un réseau externe. Remplacez le domaine par le vôtre. L’observateur contrôle HTTPS, la page d’accueil, la disponibilité de l’API et la version. Le résultat expire après 15 minutes.

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

Exécutez la restauration avec un compte distinct sans privilèges. Pour PostgreSQL, installez les outils serveur sur la machine de test. Gardez les répertoires par défaut et des clés propres à chaque site. Pour un domaine, placez la chaîne de certificats dans `tls/fullchain.pem`, même en cas de délivrance automatique. Si le processus est interrompu, vérifiez manuellement le dernier site avant de relancer.

Si un redémarrage est requis, reconstruisez et relancez le site mis à jour, puis reprenez la vérification. Si des demandes ont changé depuis la sauvegarde, conservez-les, comparez-les à la copie, confirmez le rapprochement sur la fiche et démarrez un nouveau groupe. L’annulation conserve les modifications effectuées. Fleet ne restaure jamais automatiquement une ancienne base.
