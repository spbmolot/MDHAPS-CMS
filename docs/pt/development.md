# Desenvolvimento e testes

## Mapa do projeto

| Caminho | Onde fazer alterações |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI. Registro de rotas em `api/routes.py`, lógica de negócio em `services`, modelos e consultas em `db` |
| `core/api/alembic/versions` | Migrações ordenadas para SQLite e PostgreSQL |
| `core/admin` | Interface editorial, páginas Next.js, traduções e cliente de sessão |
| `themes/default`, `themes/studio` | Dois temas públicos com modelo de conteúdo compartilhado |
| `core/plugin-host`, `examples/plugins` | Serviço de extensões e plugins de exemplo em JavaScript e Python |
| `packages` | SDK, blocos, formulários, ajustes visuais, ferramentas de temas, plugins e geradores de projetos |
| `tests`, `core/api/tests` | Testes de ponta a ponta, segurança, carga, compatibilidade e API |
| `deploy`, `infra` | Instalação, atualizações, recuperação, monitoramento e configuração do proxy |
| `tools`, `docs` | Referências geradas, traduções do manual, atribuição e lançamentos |

## Prepare a estação de trabalho

Use um clone Git para contribuir. Instale Node.js 24 a partir de 24.24.0, pnpm 8.15.0 e Python 3.12. O login local exige Redis. Prepare o Docker Compose ou configure uma instância separada do Redis conforme o [guia de instalação](installation.md). No Windows, abra o projeto com a letra da unidade em maiúscula, por exemplo `D:\Projects\MDHAPS-CMS`. Misturar maiúsculas e minúsculas nessa letra pode duplicar módulos do Next.js.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

O instalador compila o SDK, cria `.venv` e configura a API. Ative esse ambiente em cada terminal que executar Python. No Linux, execute este comando.

```bash
source .venv/bin/activate
```

No PowerShell, use o comando de ativação do Windows.

```powershell
.\.venv\Scripts\Activate.ps1
```

Na raiz, instale as dependências de testes, verifique as portas livres e inicie as aplicações.

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

Confira o [painel](http://127.0.0.1:3011), o [tema padrão](http://127.0.0.1:3010) ou [Studio](http://127.0.0.1:3012) e a [prontidão editorial](http://127.0.0.1:8020/api/health/editorial). O inicializador executa a API e duas aplicações Next.js com webpack. A escolha do tema segue `config/theme-settings.json`. Reinicie o processo após editar código Python. Use `Ctrl+C` para parar as aplicações. O Redis roda separadamente. Para serviços opcionais consulte [busca](search.md) e [plugins](plugins.md).

## Altere um recurso

1. Comece com um teste que reproduza o problema. Para mudanças na API, cubra acessos autorizados e não autorizados, entradas inválidas e novas tentativas. No editor, considere gravações simultâneas em duas abas e trocas de idioma.
2. Registre a rota FastAPI com verificações de permissões. Na administração, use `apiFetch` de `core/admin/lib/api.ts`. Esse cliente envia cookies e renova a sessão. Enfileire tarefas de sincronização na mesma transação das alterações de conteúdo.
3. Para modelos compartilhados, atualize SDK, ambos os temas e exemplos. Visite diretamente uma página inexistente e confirme o status HTTP 404 real. Em novos controles, confira rótulos longos, layout móvel, navegação por teclado e direção do texto árabe.
4. Atualize juntos todos os idiomas publicados do manual. Execute `pnpm docs:reference` após alterar rotas ou configurações da API. Para novas dependências, confira permissões e créditos pelo [guia de licenças](licensing.md). Para adicionar idiomas consulte [localização](localization.md).

## Migrações

Use um banco separado de desenvolvimento. Prepare um banco vazio na revisão atual antes de alterar modelos. Após a mudança, execute estes comandos em `core/api`. Substitua o título de migração do exemplo. Revise o arquivo gerado, as transformações de dados e a reversão antes de aplicar.

```sh
alembic revision --autogenerate -m "add editorial preview"
```

Use `op.batch_alter_table` para mudanças de colunas. Condicione os índices exclusivos de PostgreSQL ao dialeto. Mantenha atualização e reversão funcionais e repita a verificação em cada mecanismo com uma `DATABASE_URL` separada. Gere a revisão uma única vez.

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## Verificações antes de um pull request

Pare o inicializador local antes de compilar. Gravações simultâneas em `.next` por processos de desenvolvimento e compilação podem danificar a saída. Execute estas verificações na raiz do repositório.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

Execute os testes da API em `core/api`. Para diagnosticar uma alteração específica, informe o caminho de um arquivo de teste.

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**Atenção.** Os testes usam por padrão um banco SQLite temporário. Definir `MDHAPS_TEST_DATABASE_URL` permite às rotinas de teste excluir e recriar tabelas no banco escolhido. Testes com `MEILISEARCH_TEST_URL` limpam os índices de teste. Use uma instância separada para `CLICKHOUSE_TEST_HOST` com permissão de criar e excluir bancos de teste. Confira os testes de integração ignorados no resumo.

Os testes de navegador criam conteúdo e alteram configurações. Prepare banco, uploads, configuração, Redis, Meilisearch e ClickHouse exclusivos conforme a tarefa `e2e` da [CI](../../.github/workflows/ci.yml). Crie um administrador de teste e defina `E2E_ADMIN_EMAIL` e `E2E_ADMIN_PASSWORD`. Libere as portas das aplicações. O Playwright local pode reutilizar processos ativos. Execute estes comandos na raiz.

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## Diagnostique a CI e envie alterações

- Se a instalação de dependências parar, confira a versão do pnpm e se `pnpm-lock.yaml` corresponde aos manifestos. Após alterações intencionais, atualize o arquivo de bloqueio com essa versão do pnpm e revise as diferenças no Git.
- Se compilar localmente e falhar na CI, confira maiúsculas e minúsculas nos caminhos de importação e instale em um clone limpo. Compilações antigas de pacotes podem ocultar dependências ausentes.
- Se um teste de navegador falhar, use o arquivo e a linha do resumo da CI. Reproduza localmente para examinar a primeira solicitação com falha. Mantenha privados os rastros do Playwright, capturas de tela e dados de sessão. Para falhas de login, confira Redis e origens exatas do painel na configuração da API.
- Antes de enviar, confira `git diff --cached` e `git diff --cached --check`. Exclua segredos, backups, logs reais, bancos de dados e uploads de clientes. Use Conventional Commits, por exemplo `fix(admin): keep the preview language`. As regras de escopo estão em `.commitlintrc.json`.
- Abra um pull request para `master`. Explique o problema, resultado, testes e passos de reversão. Para mudanças de interface, anexe capturas sem dados pessoais. Em pacotes publicados, descreva a alteração com `pnpm changeset`. Consulte as [diretrizes de contribuição](contributing.md) e os [lançamentos](releases.md).
