# Créer et changer de thème

## Choisir l’interface

Un thème réunit une application Next.js et un manifeste `theme.json`. Le processus du site sert les pages. L’API valide les fonctionnalités en lisant le manifeste actif. Sélectionner un thème dans l’administration modifie la configuration. Déployez séparément l’interface correspondante et dirigez le trafic vers elle.

Pour un nouveau site Studio, définissez `MDHAPS_THEME=studio`. La valeur initiale est `default`. Les exemples nécessitent une base et un dossier de configuration vides. Les mises à jour conservent le thème choisi. Le programme vérifie le thème actif de l’API et compare la version, les langues et les blocs déployés au manifeste.

| Thème   | Emplacement      | Port local | Blocs de page                                                                                          |
| ------- | ---------------- | ---------- | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`     | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`     | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

Chaque `container` contient de 1 à 12 sections dans la liste `blocks`. Un niveau de conteneurs supplémentaire est autorisé. Gardez `hero` et `service_grid` au premier niveau. Les mêmes règles s’appliquent aux traductions.

Default comprend un blog, des pages de contenu et la recherche. Studio propose un catalogue de services avec profils de spécialistes et consultations. Les deux interfaces existent en dix langues. Les dictionnaires fournissent les libellés et le CMS le contenu traduit. Consultez le [circuit de traduction](translations.md) si un article reste dans sa langue d’origine après changement de langue de l’interface.

## Lancer Default en local

Partez d’une API initialisée sur `8020`. Après installation des dépendances, exécutez ces commandes à la racine du dépôt. Sous Windows, utilisez une lettre de lecteur majuscule. Les scripts du paquet choisissent webpack.

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

Publiez une page standard, ouvrez son URL localisée et vérifiez titre, liens et médias. Interrogez `/api/theme-runtime` sur le processus du thème. Les valeurs `theme`, `version`, `locales`, `reservedSlugs` et `pageBlocks` décrivent la version réellement compilée.

- Avant compilation, définissez `NEXT_PUBLIC_API_URL` sur l’origine accessible au navigateur sans `/api`. Le code compilé du navigateur conserve cette valeur. Recompilez le thème après modification.
- Au démarrage, définissez `MDHAPS_API_URL` sur l’adresse côté serveur incluant `/api`. Excluez les adresses privées et identifiants des paramètres du navigateur.
- Pour actualiser immédiatement Default, faites pointer `THEME_REVALIDATE_URL` dans l’API vers le point de terminaison `/api/revalidate` du thème. Définissez le même secret privé `REVALIDATE_SECRET` dans les deux services. L’API vérifie le point de terminaison voisin d’exécution à la publication. Voir [Configuration](configuration.md).

## Essayer Studio en environnement isolé

La démonstration reproductible la plus rapide utilise des installations API jetables. Activez l’environnement Python, installez les dépendances du projet et exécutez ces commandes depuis la racine. Le test importe l’exemple, lance un thème compilé et vérifie de vraies pages dans Chromium. Il simule les réponses de profil.

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

Pour une démonstration persistante, utilisez une installation API vide sur `8021` avec sa propre base, sa configuration, ses fichiers téléversés et ses secrets. Autorisez l’origine du navigateur dans les paramètres de l’API. Lancez Studio depuis la racine du dépôt dans un terminal distinct.

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio récupère le contenu à chaque requête. Dans l’API, faites pointer `THEME_RUNTIME_URL` vers `http://127.0.0.1:3012/api/theme-runtime`. Laissez `THEME_REVALIDATE_URL` indéfini pour cette installation. Vérifiez que la réponse d’exécution identifie Studio. Indiquez le jeton d’accès de l’administrateur cible dans `MDHAPS_TOKEN`. Depuis `core/api`, lancez chaque commande d’aperçu, vérifiez le plan puis seulement exécutez son équivalent avec `--apply`. Sur une cible vierge, six fiches d’exemple et 54 traductions sont publiées.

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

L’option `--set-source-ru` change la langue par défaut de tout le site. Réservez-la à la démo dont les originaux sont en russe. Indiquez le délai minimal commun dans `minimum_weeks` et le spécialiste dans `specialist`. Pour un délai sans nombre de semaines, traduisez `duration`.

Vérifiez `/services/house` et `/specialists/vera`, passez à l’arabe et testez le formulaire de consultation dans un environnement d’envoi isolé. Omettez `--content` lors des prochains imports de profils pour éviter les conflits d’adresses.

## Développer et déployer une variante

1. Copiez un thème existant dans un nouveau dossier sous `themes/`, sans builds, dépendances ni fichiers d’environnement. Choisissez un nom de paquet et un identifiant de répertoire uniques. Mettez à jour manifeste, point de terminaison d’exécution, scripts et port. Vérifiez que l’API voit le dossier via `THEMES_DIR`.
2. Implémentez chaque bloc déclaré dans le moteur de rendu, réservez les routes fixes de l’application et actualisez les dictionnaires. Comparez le résultat à l’[éditeur visuel](visual-editor.md). Générez les types selon le [guide API](api.md). Testez une longue traduction sur mobile, une traduction manquante et une fiche liée non publiée.
3. Vérifiez qu’un slug inexistant renvoie HTTP 404. Évitez `loading.tsx` au-dessus des routes appelant `notFound()` car la diffusion en continu pourrait déjà avoir envoyé HTTP 200. Excluez les aperçus de brouillons des caches publics.
4. Sauvegardez le site. Déployez d’abord le nouveau moteur sur un port libre, vérifiez ses capacités puis basculez simultanément paramètres et routage du proxy. Gardez la compilation et la configuration précédentes pour revenir en arrière. Une publication refusée peut signaler que le moteur déployé ne prend pas en charge un bloc demandé.

Les deux thèmes utilisent les langues actives parmi les dix langues intégrées. Vérifiez l’URL sans préfixe pour la langue principale. Si une traduction manque, vérifiez l’original et `canonical`. Seules les versions publiées disponibles doivent figurer dans `hreflang`. Indiquez l’adresse publique dans `NEXT_PUBLIC_SITE_URL`. Comparez les titres et liens avant publication et après retrait d’une traduction.

## Créer un premier site

À la racine du dépôt, choisissez une agence `agency`, une revue `journal` ou un catalogue avec demandes `catalog`. Utilisez un nouveau dossier. Ajoutez `--javascript` pour JavaScript ou `--no-tailwind` pour du CSS classique.

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

Ouvrez `/ru/services` sur le port 3000. Sans API, les exemples sont locaux et les demandes désactivées. Arrêtez le serveur. Utilisez une installation de test vide avec Redis, sans validation obligatoire. Dans le terminal, définissez `MDHAPS_API_URL` avec le suffixe `/api` et un jeton administrateur temporaire `MDHAPS_TOKEN`. Hors de la machine locale, utilisez HTTPS.

```bash
pnpm cms:check
pnpm cms:apply
```

La première commande vérifie `theme.json`, les droits et les conflits sans rien écrire. La seconde crée les modèles, les traductions et le formulaire et publie les exemples. Gardez `.mdhaps-starter.json` hors de Git pour reprendre ou nettoyer. Retirez le jeton. Conservez l’adresse de l’API et indiquez l’origine publique dans `MDHAPS_SITE_URL`.

```bash
pnpm lint
pnpm build
pnpm start
```

Les pages sont rendues à la demande. Sauvegardez les réglages, videz `THEME_REVALIDATE_URL`, faites pointer `THEME_RUNTIME_URL` vers `/api/theme-runtime` de la nouvelle version et redémarrez l’API avant activation. Pour les limites par IP, dirigez `/api/public/forms/` directement vers l’API via un proxy de confiance.

Publiez un service à une nouvelle adresse. Pour la revue, vérifiez `/ru/articles` et pour le catalogue `/ru/products`. Testez la langue sur mobile, le titre, `canonical`, la réponse 404 et la réception d’une demande. Placez le manifeste dans `themes/my-site/` sur le serveur API, activez le thème et dirigez le trafic vers le processus testé. Lors d’une mise à jour, changez la version du manifeste et répétez le contrôle avant la bascule.

Pour nettoyer le même site de test, rétablissez temporairement le jeton et lancez `pnpm cms:remove`. Examinez les éléments ignorés. Les contenus modifiés ou référencés, les modèles, les langues, le formulaire et les demandes restent en place. Préparez votre accueil avant la suppression.
