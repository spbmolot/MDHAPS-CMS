# Licences et attribution

## Utiliser MDHAPS

L’équipe MDHAPS publie ses logiciels et sa documentation sous [licence MIT](../../LICENSE). Vous pouvez utiliser le projet gratuitement, le modifier, le déployer pour des clients et vendre des produits qui l’intègrent. Conservez les mentions de droits d’auteur et d’autorisation dans toutes les copies ou parties substantielles. Le plus simple est de distribuer le fichier `LICENSE` complet. Le [texte MIT publié par l’OSI](https://opensource.org/license/mit) explique l’autorisation et l’exclusion de garantie.

Sous MIT, un crédit public en pied de page reste facultatif. Pour citer le projet, créez un lien vers [MDHAPS sur GitHub](https://github.com/spbmolot/MDHAPS-CMS). Modifier le pied de page ne dispense pas de joindre la licence aux copies diffusées. Examinez séparément vos contenus, les extensions tierces et les médias.

## Éléments fournis avec les sources

Les [mentions de tiers](../../THIRD_PARTY_NOTICES.md) renvoient aux projets d’origine des paquets npm verrouillés, des dépendances Python déclarées et des services déclarés dans Compose. Leurs licences s’appliquent séparément. L’archive source inclut les mentions suivantes pour l’interface.

- [Inter](https://github.com/rsms/inter) provient de [Fontsource](https://github.com/fontsource/font-files). Conservez la mention des auteurs et la [SIL Open Font License](../../licenses/inter-OFL.txt) avec les fichiers de police.
- [Lucide](https://github.com/lucide-icons/lucide) inclut des icônes dérivées de [Feather](https://github.com/feathericons/feather). Conservez [les deux mentions](../../licenses/lucide-react.txt) avec les icônes distribuées.
- [Tiptap](https://github.com/ueberdosis/tiptap) fournit l’éditeur. La [mention MIT](../../licenses/tiptap.txt) provient de la révision d’origine utilisée par le paquet.

L’archive source ne livre ni dépendances installées, ni images de conteneurs, ni modèles externes, ni contenu de site. L’inventaire inclut les plateformes facultatives et outils de développement. Les prérequis Python décrivent les dépendances directes. L’ensemble transitif exact dépend de l’environnement de compilation.

Sous Windows, [Memurai Developer](https://docs.memurai.com/en/config-license) est réservé par sa licence au développement et aux tests et s’arrête après dix jours d’utilisation continue. En production, choisissez un serveur Redis fourni séparément ou un service compatible sous licence adéquate. Vérifiez les conditions de la distribution serveur réellement utilisée.

## Vérifier et actualiser les mentions

Exécutez ces commandes à la racine du dépôt avec Python 3.12. Le contrôle fonctionne hors ligne dans un clone propre.

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. Après modification des dépendances, examinez les ajouts et retraits signalés. Vérifiez la version exacte du paquet, le propriétaire du dépôt et les fichiers de licence dans l’artefact publié. Utilisez les métadonnées du paquet, le [registre npm](https://www.npmjs.com/) ou [PyPI](https://pypi.org/). Conservez les mentions d’origine des sous-composants.
2. Actualisez `tools/credits/upstream.tsv` avec la version ou l’exigence vérifiée, la licence et l’URL canonique du dépôt. N’attribuez pas MIT aux entrées manquantes ou ambiguës. En cas de changement d’une ressource d’interface, comparez le nouveau texte sous `licenses/` à la version d’origine et actualisez `ASSETS` dans `tools/credits/generate.py`. Les empreintes SHA-256 couvrent le texte UTF-8 avec fins de ligne LF.
3. Régénérez l’index, examinez les différences et incluez toutes les mises à jour dans la même modification.

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## Distribuer une version compilée

Utilisez une copie propre avec installation pnpm verrouillée et un environnement virtuel dédié contenant les dépendances de la plateforme cible. Passez un nouveau dossier de sortie.

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. Examinez `inventory.json`. L’utilitaire copie les mentions npm disponibles au premier niveau et les fichiers de licence des distributions Python, y compris les paquets transitifs installés. Toutes les distributions de l’environnement actif sont incluses. Rapprochez le résultat des fichiers réellement livrés.
2. Résolvez chaque entrée de `missing_texts` à l’aide de la version d’origine correspondante. Vérifiez à part les fragments compilés, les sources imbriquées ou incorporées, les bibliothèques natives et les ressources générées. La réussite de la commande indique la fin de la collecte. Elle ne certifie aucune conformité juridique.
3. Incluez les textes de licence applicables, mentions de droits d’auteur et d’attribution, et les informations requises sur les sources ou modifications. Voir [Apache 2.0, section 4 sur la redistribution](https://www.apache.org/licenses/LICENSE-2.0). Vérifiez séparément les versions réelles des services, en particulier la [matrice des versions Redis](https://redis.io/legal/licenses/) et la [licence Grafana](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE). Consignez les empreintes des images avant redistribution.
