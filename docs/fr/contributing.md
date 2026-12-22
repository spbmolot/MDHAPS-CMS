# Contribuer à MDHAPS

## Proposer une modification

Décrivez le problème rencontré par l’utilisateur, le résultat attendu et la manière de le vérifier. Pour les signalements sensibles, suivez la [politique de sécurité](security.md). Échangez avec respect, jugez le travail sur ses qualités et utilisez des données fictives dans les exemples.

1. Suivez les instructions d’[installation locale](installation.md). Créez une branche à partir de `master` à jour. Limitez chaque pull request à une modification.
2. Ajoutez un test de non-régression. Exécutez les [contrôles de développement](development.md). Testez les changements de schéma avec SQLite et PostgreSQL, y compris les migrations descendantes et ascendantes. Pour les changements d’interface, joignez des captures sur ordinateur, sur mobile et en affichage de droite à gauche.
3. Actualisez au besoin [toutes les traductions du guide](localization.md), les migrations, les exemples et les mentions de tiers. Pour le code et les ressources réutilisés, indiquez le dépôt d’origine et la licence. Excluez des commits les données du site, secrets, sauvegardes, compilations générées pour le navigateur et réglages propres à la machine.
4. Utilisez Conventional Commits, par exemple `fix(api): preserve draft versions`. Pour les paquets publiables, ajoutez un changeset avec `pnpm changeset` et précisez la compatibilité. Documentez les ruptures de compatibilité et le retour arrière.

## Avant la revue

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

Indiquez les tests réellement exécutés, leurs résultats et les risques restants. Confirmez votre droit de contribuer sous licence [MIT](../../LICENSE). Le [processus de publication](releases.md) est distinct de la fusion du code.
