# Publier votre première page

## Vérifier l’installation

1. Terminez l’[installation](installation.md) et lancez les trois processus. Connectez-vous à la [console](http://127.0.0.1:3011) avec le compte administrateur créé. Sur un serveur, elle se trouve généralement sous `/admin`. Dans la suite du guide, les chemins sont relatifs à la console.
2. Dans les paramètres, saisissez le nom du site, son URL publique canonique et les coordonnées de contact. Testez les liens avec l’origine publique réelle. Examinez le thème actif avant de créer du contenu. Default et Studio ont des exigences différentes pour les contenus et les blocs.
3. Ouvrez `/settings/locales`. Vérifiez les langues actives et la langue par défaut des nouveaux contenus. Votre profil mémorise la langue de l’interface, la couleur et le mode clair ou sombre. Changer la langue de l’interface ne traduit aucun article.

## Créer une page de test

Dans Contenu, choisissez le type page, créez une fiche et attribuez-lui une adresse unique comme `about-team`. Ajoutez un titre et une courte introduction. Remplissez les champs obligatoires et enregistrez un brouillon. Si le type manque, vérifiez le schéma dans `/settings/content-types` et les [exigences du thème](themes.md).

Ouvrez l’aperçu en tant que rédacteur et vérifiez la mise en page mobile. Dans une fenêtre privée, ouvrez l’URL publique habituelle sans jeton d’aperçu. Une nouvelle page non publiée doit rester privée. Publiez directement si vous en avez le droit ou suivez la [procédure de révision](content.md). Utilisez le lien du thème vers la page publiée pour en vérifier le titre et la langue.

## Vérifications de réception

- Rechargez la page en tant que visiteur anonyme. Si l’ancienne version persiste, vérifiez l’invalidation du cache du thème et consultez le [dépannage](troubleshooting.md).
- Créez une [traduction](translations.md), changez de langue sur le site public et lancez le [rapport SEO](seo.md).
- Connectez-vous avec un compte restreint et vérifiez que seules les actions attribuées sont disponibles. Configurez les [sauvegardes](recovery.md) avant d’inviter l’équipe.
