# Traduire et publier le guide

## Source de référence

`docs/manual.json` répertorie les identifiants de chapitres dans l’ordre de lecture et les dix langues enregistrées. `en` et `ru` sont publiés. L’arabe (`ar`) se lit de droite à gauche. Les autres langues publiées sont `de`, `es`, `fr`, `hi`, `ja`, `pt` et `zh`. L’ajout d’une langue ici concerne uniquement le guide. Les traductions de l’application et le contenu du CMS suivent des circuits distincts.

Modifiez le fichier Markdown UTF-8 dans chaque dossier publié. Conservez nom de fichier, hiérarchie des titres, listes, dimensions des tableaux, identifiants intégrés, blocs de code et liens relatifs. Traduisez les textes et libellés des liens. Gardez les commandes exécutables et les exemples exempts d’identifiants d’accès. Pour une nouvelle page, enregistrez son nom dans le manifeste et ajoutez-le au fichier `README.md` de chaque langue.

## Préparer une autre langue

Enregistrez d’abord dans le manifeste un code disponible de deux lettres, le nom de la langue, le sens du texte et les libellés de navigation. Cet exemple suppose que l’italien (`it`) est enregistré mais pas encore publié. Lancez la commande à la racine du dépôt pour créer un brouillon à partir de l’anglais. Elle refuse d’écraser une traduction existante.

```sh
python tools/docs.py init it
```

1. Traduisez tous les chapitres de `docs/it`, sommaire compris. Retirez le marqueur d’attente après relecture de chaque page seulement. Préservez les URL, les lettres des identifiants et les chemins des fichiers. Testez sur téléphone les formulaires, le texte bidirectionnel, le défilement des tableaux et la copie du code.
2. Vérifiez dans `navigation` les six libellés de la langue dans l’ordre d’utilisation. Ils couvrent le champ de recherche, une requête d’exemple, le message d’absence de résultats, les liens précédent et suivant et les mentions de tiers. Ajoutez la langue à `published` dans le manifeste. Jusque-là, son dossier reste absent du sélecteur hors ligne. Faites comparer les instructions, contraintes, avertissements et valeurs numériques par une personne maîtrisant les deux langues. Les contrôles structurels ne jugent pas la qualité de traduction.
3. Lors d’un changement de routes ou de paramètres API, activez l’environnement virtuel de l’API et régénérez `routes.md`. Le générateur construit la référence dans chaque langue publiée. Avant de publier une nouvelle langue, ajoutez ses titres et descriptions traduits dans `tools/reference.py`. Vérifiez les nouveaux identifiants dans toutes les langues avant fusion.

```sh
python tools/reference.py
python tools/reference.py --check
python tools/docs.py check
python -m unittest discover -s tools/docs_tests
pnpm docs:build
```

## Publier et vérifier

Ouvrez `dist/docs/index.html` réseau déconnecté. Recherchez un point de terminaison API, changez la langue de la page et passez au chapitre suivant. Testez le mode sombre et la navigation au clavier. Le [processus de publication](releases.md) crée une archive distincte du guide. Synchronisez également la présentation générale du projet, la politique de sécurité et les guides de contribution à la racine.
