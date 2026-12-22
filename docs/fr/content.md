# Circuit éditorial et modèles de données

## Définir un type de contenu

Ouvrez `/settings/content-types`. Donnez au type un identifiant technique stable et des libellés explicites. Définissez le titre, les champs obligatoires, les règles de validation et les métadonnées facultatives. Utilisez un objet pour regrouper des champs liés, une liste pour les éléments répétés et des blocs pour les sections dont la rédaction choisit l’ordre. Testez une fiche avec les champs facultatifs vides et une autre avec plusieurs éléments imbriqués.

Avant de renommer un champ, de le rendre obligatoire ou de supprimer un type, exportez le schéma et étudiez ses dépendances. Pour les intégrations, appelez `GET /api/content-types/{name}/dependencies` puis prévisualisez l’importation ou la mise à jour avec `dry_run=true` si elle le permet. Fournissez la valeur initiale de `expected_updated_at` pour protéger la modification. Le nouveau schéma peut nécessiter une migration des données, des modifications de modèles et une nouvelle génération des types.

## Modifier une page publiée

1. Recherchez la fiche par type, titre ou adresse. Ouvrez une version de travail pour maintenir la version publique en ligne. Attendez le numéro de version enregistré avant de fermer l’onglet.
2. Discutez des changements sur le champ ou bloc concerné. Clôturez la discussion après correction. Les discussions internes sont distinctes des commentaires publics des lecteurs. Vérifiez toutes les [traductions](translations.md) modifiées dans cette version.
3. Désignez une personne habilitée à publier ou laissez la révision disponible pour tout membre habilité de la rédaction. Soumettez la version à révision. Les champs passent en lecture seule. La personne chargée de la révision peut approuver la version ou la renvoyer avec des remarques. L’autoapprobation est possible. Convenez au besoin d’une seconde relecture.
4. Publiez la version approuvée ou choisissez une heure dans le fuseau du navigateur. Le planificateur la traitera au prochain passage. Toute modification après approbation impose une nouvelle révision. Si l’heure de retrait est dépassée, vérifiez le journal et reprogrammez le retrait.

## Calendrier, conflits et historique

Dans `/calendar`, retrouvez l’élément en attente, déplacez-le vers une date, confirmez l’heure et rouvrez la fiche. Distinguez publication, version planifiée et retrait. Les actions disponibles diffèrent entre un brouillon en cours et une version déjà approuvée.

Si quelqu’un enregistre avant vous, comparez les valeurs initiales, locales et celles du serveur. Choisissez une valeur par champ. Les listes et les blocs se sélectionnent en entier. Confirmez la fusion avant de réactiver l’enregistrement automatique. Si le navigateur propose une copie de récupération, vérifiez la version et le compte avant de l’appliquer. Restaurez un ancien instantané sous forme de nouveau brouillon et prévisualisez-le avant publication.
