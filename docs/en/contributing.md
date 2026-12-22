# Contributing to MDHAPS

## Propose a change

Describe the user problem, expected outcome and how to verify it. For sensitive reports follow the [security policy](security.md). Keep discussions respectful, review the work on its merits, and use fictional data in examples.

1. Follow [local setup](installation.md). Branch from an updated `master`. Keep a pull request focused on one change.
2. Add a regression test. Run the [development checks](development.md). Verify changes to the schema on SQLite and PostgreSQL including downgrade and upgrade. For UI changes include screenshots on desktop, mobile and RTL.
3. Update [all translations of the manual](localization.md), migrations, examples and third-party credits when relevant. Include the upstream repository and license for reused code and assets. Do not commit site data, secrets, backups, generated browser builds or machine-specific settings.
4. Use Conventional Commits such as `fix(api): preserve draft versions`. For releasable packages add a changeset with `pnpm changeset` and describe compatibility. Document breaking changes and rollback.

## Before review

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

List the tests you actually ran, their results and remaining risks. Confirm you have the right to contribute your work under [MIT](../../LICENSE). The [release process](releases.md) is separate from merging code.
