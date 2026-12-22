# Como contribuir com o MDHAPS

## Proponha uma alteração

Descreva o problema do usuário, o resultado esperado e como verificá-lo. Para relatos confidenciais, siga a [política de segurança](security.md). Mantenha o respeito nas discussões, avalie o trabalho por seus méritos e use dados fictícios nos exemplos.

1. Siga a [configuração local](installation.md). Crie uma branch a partir de `master` atualizada. Mantenha cada pull request focado em uma só alteração.
2. Adicione um teste de regressão. Execute as [verificações de desenvolvimento](development.md). Confira as mudanças de esquema no SQLite e no PostgreSQL, incluindo reversão e atualização. Para mudanças de interface, inclua capturas de tela em computador, celular e layout da direita para a esquerda.
3. Atualize [todas as traduções do manual](localization.md), migrações, exemplos e créditos de terceiros quando necessário. Inclua o repositório de origem e a licença do código e dos recursos reutilizados. Não inclua no Git dados do site, segredos, backups, compilações geradas para o navegador nem configurações específicas da máquina.
4. Use Conventional Commits, por exemplo `fix(api): preserve draft versions`. Para pacotes publicáveis, adicione um registro de alterações com `pnpm changeset` e descreva a compatibilidade. Documente as mudanças incompatíveis e como revertê-las.

## Antes da revisão

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

Liste os testes que você executou, os resultados e os riscos restantes. Confirme que tem o direito de contribuir com seu trabalho sob a licença [MIT](../../LICENSE). O [processo de publicação](releases.md) é independente da integração do código.
