# Solução de problemas

Anote a versão ou commit instalado, horário com fuso, endereço e idioma afetados, status HTTP, identificador da solicitação e última operação bem-sucedida. Remova cookies, tokens, URLs de bancos de dados, dados pessoais e segredos dos logs antes de compartilhar. Guarde a configuração original e um backup verificado antes de fazer alterações.

## Identifique a camada com falha

Use estes comandos em uma cópia de desenvolvimento. Em um site implantado, troque a origem local pela HTTPS pública e compare a resposta pública com uma solicitação à API interna no servidor. Substitua a porta se escolheu outra.

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| Sintoma | Primeiras verificações |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `/api/health/live` não responde | Confira porta, processo da API, interpretador, dependências instaladas e log de inicialização. |
| `/api/health/ready` retorna `503` | Confira banco e credenciais, permissão de gravação na pasta de dados do SQLite ou conexões disponíveis do PostgreSQL. |
| `/api/health/editorial` retorna `503` | Se o banco estiver pronto, confira endereço, credenciais e disponibilidade do Redis. |
| O teste local funciona e a URL pública falha | Confira DNS, certificado, rotas do proxy e endereços de escuta dos serviços. Revise os logs do nginx ou IIS. |
| Só a administração falha | Confira `/admin/login` em produção, caminho base configurado, origem HTTPS confiável, Redis e tratamento de cookies. |
| Só a busca falha | Confira o Meilisearch e o índice. Sua disponibilidade independe da prontidão do banco para acesso público. |

## Falhas de instalação e compilação

- Execute `node install.js --check` em uma pasta de código limpa. Se detectar um arquivo `core/api/.env` não gerenciado, preserve-o. Para instalações locais existentes, use `node start.js --check`. Uma nova instalação precisa de uma pasta separada.
- Use Node.js `>=24.24.0 <25`, pnpm `8.15.0` e Python `3.12`. Se o inicializador do Python escolher outra versão, aponte `MDHAPS_PYTHON` para o executável correto. Um ambiente `.venv` existente pode apontar para uma instalação antiga. Confira seu interpretador antes de reparar dependências.
- Se a verificação do arquivo de bloqueio falhar, confirme que todos os arquivos `package.json` e `pnpm-lock.yaml` sejam da mesma versão. Mantenha `--frozen-lockfile` ativo. Confira o espaço livre na pasta temporária do sistema e nos volumes do projeto e do cache de dependências.
- Se faltar `@mdhaps/sdk`, instale o espaço de trabalho pela raiz e compile o SDK antes de iniciar qualquer interface. Se o Windows indicar `Missing ActionQueueContext`, pare os processos de desenvolvimento afetados, reabra o repositório com a letra da unidade em maiúscula e reinicie com webpack. Para fragmentos obsoletos, mova para outro local apenas a pasta `.next` da aplicação parada antes de recompilar.

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## Conflitos de portas e Redis

Pare apenas processos seus ou escolha três portas distintas em um terminal dedicado. Use as mesmas variáveis para verificar e iniciar. Estes exemplos alteram apenas o inicializador local e mantêm a porta do Redis.

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

Se usar o Redis incluído, confira o contêiner e a resposta `PONG`. Para uma instância externa, confira o valor de `REDIS_URL` com o operador. Preserve as demais sessões e os dados da fila. Limpar todo um banco Redis pode afetar outros sites.

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## Login, publicação e mídia

- Após várias falhas de login, pare de tentar e aguarde o fim do bloqueio configurado. O limite padrão é de cinco falhas por par de IP e e-mail em 15 minutos. Confira o endereço original do administrador. Repetir a instalação não redefine uma senha existente.
- Para `401` após uma mudança de sessão, entre novamente. Para `403`, confira as [permissões](roles.md) da conta, a origem exata do navegador e a configuração HTTPS de produção. Se apenas a interface de produção falhar, confira `ADMIN_BASE_PATH=/admin` na compilação e na execução. Recompile ao mudar `NEXT_PUBLIC_API_URL`.
- O site, o Studio e o painel administrativo só consultam o perfil novamente se a conexão cair durante o envio da escolha. Se a escolha já foi salva ou a conta mudou, não há reenvio. Se os valores anteriores continuarem iguais, o cliente pode fazer uma única nova tentativa condicional dentro do prazo original.
- Se não conseguir salvar o tema ou o idioma, confira a conta e o valor atual. Você pode tentar de novo manualmente, inclusive pelo cabeçalho do painel administrativo. Esse mecanismo não repete solicitações `POST` de formulários, análise de dados ou publicação.
- Para uma página desatualizada, confirme primeiro o status de publicação e o idioma. Compare `THEME_REVALIDATE_URL`, o segredo compartilhado `REVALIDATE_SECRET` e o tema ativo. No Studio sem revalidação, confira `THEME_RUNTIME_URL`. Examine as tarefas pendentes no painel antes de repetir operações com falha.
- Se um upload retornar `404`, compare `UPLOADS_DIR` com o mapeamento do proxy para `/uploads/`. Em estruturas antigas, confira `python scripts/migrate_uploads.py --dry-run` no ambiente da API. Revise o plano e faça backup antes de mover arquivos.
- Se um hook de plugin impedir a gravação, confira os logs do plugin-host, a correspondência de `PLUGIN_HOST_SECRET` e a versão aprovada em `plugins/approved.json`. Reinicie o serviço após mudar o código do plugin e sincronize o cadastro no painel.
- Para verificar `SameSite=Strict` no Windows, use `pnpm exec playwright install webkit` para instalar o navegador correspondente à versão fixada do Playwright. Em seguida, execute `node tests/compatibility/browser_cookie_check.mjs webkit` na raiz do projeto. Um servidor local verifica quais cookies chegam ao navegar a partir de outro site.
- Se o navegador não conseguir ler a exportação, confira o acesso e selecione o arquivo novamente. Em caso de `NotFoundError`, o painel repete a leitura local uma vez após 80 ms. O arquivo fica no computador até a conclusão da leitura e da validação de UTF-8. Sair da página durante a leitura cancela a prévia.
- Se a prévia do Default retornar `HTTP 500` por meio de um proxy, verifique se a conexão HTTPS termina no proxy e se a conexão seguinte usa o protocolo do servidor do tema. Recompile e reinicie o tema. Oculte `preview_token` nos registros.
- A resposta `404` do endereço público de um rascunho não deve ficar em cache. Ao retirar uma publicação, o texto anterior pode continuar visível até a invalidação do cache. Confira a fila do tema em `/api/health/operations` e abra o endereço sem fazer login.

## Examine serviços e esquema

Os exemplos usam as pastas padrão dos serviços. Confira a revisão e compare com a última migração da versão. Os comandos leem a revisão atual. Agende a [atualização padrão](production.md) e prepare a [recuperação](recovery.md) antes de aplicar uma migração. Evite marcar manualmente o banco como atualizado.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

Para `503` repetidos sob carga, consulte `/api/health/operations/pool` com `operations:read`. Confira conexões em espera, limites de tempo e total de conexões disponíveis entre processos. Em catálogos grandes, a primeira [auditoria de SEO](seo.md) pode levar minutos. Confira o progresso antes de forçar uma atualização. Para erros de busca, revise a [configuração de busca](search.md) antes de reconstruir índices.
