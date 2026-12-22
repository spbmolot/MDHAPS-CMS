# Importations et bac à sable

## Préparer un petit lot

Ouvrez `/transfer` dans une session utilisateur avec `content:write`. Exportez des articles ou des pages WordPress au format WXR via Outils → Exporter. L’exemple dans `examples/studio/wordpress-demo.xml` contient deux fiches. Les deux deviennent des brouillons, même si l’une était publiée dans WordPress. Vous pouvez aussi fournir un CSV UTF-8 ou un tableau JSON.

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

Fournissez un titre et un corps non vides et remplissez les autres champs obligatoires du schéma cible. Chaque fichier doit rester sous 2 Mio, avec 200 fiches maximum, lignes ignorées comprises, et 120 000 caractères maximum par champ. Divisez les gros exports par date.

## Examiner l’aperçu

1. Vérifiez les textes nettoyés et les adresses. L’assistant conserve le formatage de base et retire attributs, scripts, images intégrées et destinations des liens. Rétablissez manuellement médias et liens. Prévoyez une migration distincte pour les auteurs, commentaires, calendriers, identifiants et taxonomies.
2. Résolvez les conflits, sélectionnez les lignes souhaitées et importez. Vérifiez les nouvelles fiches dans Contenu, relisez leurs traductions et publiez séparément. Si la cible a changé entre aperçu et importation, renouvelez l’aperçu.

## Préparer des modifications ciblées

Dans `/sandbox`, limitez la sélection à 1–1 000 fiches. Créez une copie, modifiez des champs ou blocs, comparez les chemins modifiés et prévisualisez. Les services Studio liés peuvent encore refléter les données en ligne. Cette copie de contenus sélectionnés ne convient pas à une sauvegarde complète du serveur.

Approuvez les modifications, vérifiez les adresses cibles et appliquez uniquement la sélection avec `content:publish`. Les fiches publiées sont mises à jour sur le site et les brouillons restent des brouillons. Résolvez les conflits avec la version actuelle avant de réessayer. Supprimer le bac à sable n’annule pas les modifications appliquées. Pour revenir en arrière, utilisez l’[historique des versions](content.md).
