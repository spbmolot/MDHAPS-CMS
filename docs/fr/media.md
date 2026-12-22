# Médias et commentaires

## Préparer et organiser les fichiers

1. Ouvrez `/media` et téléversez une image que vous pouvez redistribuer. Dans l’aperçu, modifiez le texte alternatif et le point focal. Décrivez l’information transmise par l’image, puis vérifiez le recadrage dans le thème.
2. Créez un dossier de rangement et des collections de réutilisation. Un fichier appartient au plus à un dossier et peut figurer dans plusieurs collections. Un téléversement avec un groupe sélectionné y ajoute le fichier. La suppression du groupe préserve les fichiers.
3. Filtrez par nom, texte alternatif ou légende. Sélectionnez jusqu’à 20 fichiers modifiables pour une action groupée. Changer de page ou de filtre réinitialise la sélection. Les changements de dossier préservent les URL publiques.

## Doublons et variantes

Le filtre de doublons compare les octets d’origine. Des images réencodées peuvent sembler identiques avec des empreintes différentes. Vérifiez les références des pages avant de supprimer une copie. Les variantes WebP sont produites en arrière-plan. Sauvegardez le dossier des téléversements, puis exécutez la commande suivante depuis `core/api` pour les anciennes images.

```sh
python scripts/generate_media_variants.py
```

Si une ancienne image renvoie 404, vérifiez `UPLOADS_DIR` et le chemin de proxy `/uploads/`. Examinez le transfert proposé avec `python scripts/migrate_uploads.py --dry-run` avant de déplacer les anciens fichiers.

## Modérer les commentaires des lecteurs

Activez `commentsEnabled` dans les paramètres du site et ouvrez un article publié dans Default. Envoyez un commentaire de test depuis une fenêtre privée. Un modérateur disposant de `comments:moderate` l’examine avant publication. Vérifiez qu’un commentaire en attente reste masqué. Réservez les discussions internes sur les champs au [circuit éditorial](content.md).
