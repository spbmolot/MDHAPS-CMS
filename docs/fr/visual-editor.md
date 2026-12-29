# Éditeur visuel et sections réutilisables

## Activer l’éditeur

Dans le schéma de page, vérifiez que `page.blocks` est de type `blocks` et que le thème actif prend en charge les types de blocs requis. Consultez `examples/page-builder/content-types.json`. Sauvegardez le schéma actuel et prévisualisez l’importation avant de l’appliquer. L’éditeur nécessite un droit d’écriture sur la fiche ou la traduction.

Ouvrez l’éditeur visuel à côté de la page ou depuis son formulaire de modification. Pour une version de travail, vous pouvez aussi ajouter `&visual=1` à son URL actuelle. Les verrouillages liés à la révision restent en vigueur.

Sur un site existant, mettez d’abord le thème à jour. Si `blocks` existe déjà, ouvrez les paramètres du type `page` et cliquez sur **Ajouter les sections manquantes**. Les champs et les sections existants restent intacts. Vérifiez la liste et enregistrez le schéma. Pour Studio, consultez l’exemple `examples/studio/site.json`.

## Composer une page

1. Dans la bibliothèque, choisissez une mise en page ou une section. Sur une page déjà remplie, les nouveaux éléments suivent le bloc sélectionné. Default propose une couverture, des cartes, du texte, une galerie et un appel à l’action. Studio offre une couverture et un catalogue de services. Les deux thèmes proposent également des chiffres clés (`stats`), des étapes (`steps`), une citation (`quote`), des tarifs (`pricing`) et des questions fréquentes (`faq`).
2. Modifiez le texte sur place. Utilisez le panneau latéral pour les liens, les images et les listes imbriquées. Faites glisser la poignée ou utilisez les flèches. Sur une longue page, retrouvez une section via Structure.
3. Réglez les marges intérieures et le rayon des coins. Choisissez les couleurs du texte et du fond, une image de fond, la police, sa taille, sa graisse et l’alignement. Pour les grilles, définissez de 1 à 4 colonnes et l’écart entre les éléments.
4. Pour réutiliser la mise en forme, copiez-la, sélectionnez une autre section et collez les styles. Le contenu de la seconde section reste intact. Les réglages de toutes les tailles d’écran sont copiés.

## Conteneurs et colonnes

Ajoutez un conteneur (`container`) et ouvrez-le dans la structure. Faites glisser une section à l’intérieur ou utilisez les boutons de déplacement. La liste `blocks` doit contenir de 1 à 12 éléments. Vous pouvez imbriquer un niveau supplémentaire de conteneurs. Gardez la bannière `hero` et le catalogue de services `service_grid` au premier niveau.

Choisissez de 1 à 4 colonnes. Dans `tracks`, attribuez à chaque colonne un poids de 1 à 12. Avec `[2, 1]`, la première colonne est deux fois plus large que la seconde. Réglez l’espacement et l’alignement vertical (`vertical`). Pour chaque section imbriquée, indiquez le nombre de colonnes occupées (`span`, de 1 à 4). Modifiez les proportions sur tablette ou choisissez `[1]` sur téléphone. Une section ne peut dépasser le nombre de colonnes disponibles. Si la grille fait moins de 240 pixels de large, elle passe à une seule colonne pour préserver la lisibilité.

## Adapter une section aux écrans

Saisissez une largeur de 320 à 2560 pixels dans la barre d’outils supérieure. L’éditeur passe automatiquement au mode correspondant.

1. Ordinateur, 1280 pixels. Définissez les styles de base pour tous les écrans. Affichez par exemple les tarifs sur trois colonnes.
2. Tablette, 768 pixels. En dessous de 1024 pixels, les réglages de la tablette remplacent uniquement les valeurs de base modifiées. Choisissez deux colonnes.
3. Téléphone, 390 pixels. En dessous de 640 pixels, les réglages du téléphone priment sur ceux de la tablette. Choisissez une colonne. Réinitialisez cette valeur sur le téléphone pour retrouver les deux colonnes de la tablette. Réinitialisez-la aussi sur la tablette pour revenir aux trois colonnes de départ.

La visibilité suit les mêmes règles. Pour afficher sur téléphone une section masquée sur tablette, passez en vue téléphone. Sélectionnez la section dans **Structure** et décochez **Masquer la section** dans **Style**. Les blocs masqués restent dans le code source de la page. Gardez les données confidentielles hors de ces blocs.

Si vous masquez la couverture principale et qu’aucun autre titre de premier niveau n’est visible, le thème affiche le titre de la page dans une balise `h1`.

Si vous retirez l’image de fond sur téléphone, elle reste visible sur les écrans plus grands. Réinitialisez le réglage de l’image pour retrouver le fond hérité. Vous pouvez aussi réinitialiser tous les réglages d’une taille d’écran ou rétablir les styles du thème sur tous les écrans.

Changez de langue et vérifiez le contraste et les retours à la ligne aux trois largeurs. Cliquez sur **Appliquer** pour transférer vos modifications dans le formulaire de la page. Enregistrez le brouillon et ouvrez l’aperçu du site avant publication.

## Ensembles de pages et styles globaux

La bibliothèque propose trois ensembles. Sora convient à un atelier de poterie, Loopline à un studio de produits numériques et Bruma à des cabanes en forêt. Vérifiez les adresses proposées et modifiez-les au besoin. Après vérification des droits et des adresses, le système crée trois brouillons en une seule opération. En cas de conflit, aucun brouillon n’est créé et les pages existantes restent intactes. Vous pouvez aussi insérer une copie d’une page après la section sélectionnée. Avant de publier, vérifiez les liens, les textes et les tarifs d’exemple en euros.

Dans les réglages de la couverture, choisissez une illustration par taille d’écran ou rétablissez celle du thème. Dans Default, une image de couverture importée est prioritaire.

Avec le droit `settings:manage`, vous pouvez prévisualiser les styles d’un ensemble et régler la palette, les polices, la largeur, les espacements et les coins arrondis. L’aperçu ne modifie pas le site. L’enregistrement des styles globaux est une action distincte qui touche immédiatement toutes les pages du thème actif, même si vous travaillez sur un brouillon. Les réglages de la section dans `_design` priment sur les valeurs globales. La palette sombre et la couleur d’accent personnelle du visiteur restent prioritaires.

## Réutiliser et annuler

Utilisez Annuler et Rétablir en cours de modification. Enregistrez une section souvent utilisée dans la bibliothèque et insérez-en une copie sur une autre page. Vérifiez les liens, traductions et textes alternatifs de la copie. Pour les modifications enregistrées, consultez l’[historique des versions](content.md). Vérifiez la compatibilité du thème avant de changer de modèle.

Dans Studio, l’éditeur et le site récupèrent les services publiés via `POST /api/public/studio/services`, jusqu’à 100 identifiants par requête. Le catalogue fournit le délai dans la langue choisie. Si un service manque, vérifiez son adresse et son état de publication.

## Conserver les liens entre sections

Une section déplacée conserve son identifiant. Une copie et tous les blocs qu’elle contient reçoivent de nouveaux identifiants. Vous pouvez changer l’ordre des sections dans la traduction. Studio reprend le style des sections liées à l’original. Default accepte des styles personnalisés. Pour une section indépendante, choisissez l’option réservée à la langue en cours.

Si deux citations ne peuvent pas être associées automatiquement, comparez-les à l’original dans l’éditeur de traduction et choisissez la source de chacune. Si les identifiants manquent dans l’original, enregistrez-le avec les droits de modification ou demandez à un administrateur de préparer les anciennes pages. Avant de publier, testez l’affichage mobile et l’annulation.
