# Verificações de versão e operações de plantão

Execute `deploy/operations/monitor.py` com Python 3.11+ e `httpx` do ambiente da API. Confira o endereço HTTPS público de outra máquina fora da rede do site. Todos os modos verificam o certificado e o nome do host. Para uma autoridade certificadora interna, informe `--ca-file /path/to/ca.pem`. O arquivo também deve cobrir o receptor de alertas. A opção explícita `--allow-loopback-http` serve para testes locais em `127.0.0.1`, `::1` ou `localhost`.

## Pool de conexões PostgreSQL

`GET /api/health/operations` inclui `database_pool`. Solicite `GET /api/health/operations/pool` com `operations:read` para obter apenas essa seção sem sondagens de rede da busca ou do cache. SQLite retorna `null`. Consulte os processos diretamente ou agrupe os resultados por instância e PID. As sondagens também usam o banco para autorização. Se o pool se esgotar, confira também a contagem de HTTP 503 e os registros de `Database pool timeout` no log.

- `size` é o número normal de conexões. `in_use` e `peak_in_use` incluem as extras. `waiting` mostra quantos clientes estão esperando agora. `timeouts` acumula as falhas por tempo de espera excedido.
- `acquire` mede toda a tentativa de obter conexão, incluindo abertura e verificação de disponibilidade do banco. `wait` mede só esperas bloqueantes quando o pool está cheio, incluindo cancelamentos e tempos excedidos. Cada seção contém `total_ms`, `max_ms` e contagens por intervalo em `counts`. Os limites superiores de `bounds_ms` são inclusivos. O último intervalo conta valores acima do último limite.
- Os contadores pertencem a cada processo. Subtraia dois snapshots do mesmo processo e some os intervalos correspondentes de todos os processos. Os percentis assim calculados são limites superiores. Após reiniciar, comece outra série. Consulte os [testes de agregação do ambiente de carga](../../tests/load/test_metrics.py).

O orçamento de conexões é `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. Os valores padrão são 10 + 20 por processo. Reserve capacidade do PostgreSQL para migrações, backup, monitoramento e duas versões simultâneas em uma transição. Ao expirar `DB_POOL_TIMEOUT_SECONDS` (30 segundos por padrão), a API retorna 503 com `Retry-After: 1`. Confira a versão atual do registro antes de repetir uma gravação.

## Testes de aceitação

Execute na raiz da versão. Uma resposta JSON bem-sucedida tem `status` igual a `ok`. Em `checks`, o valor `null` indica sucesso. Qualquer falha gera código de saída diferente de zero.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` verifica a página inicial, o acesso por `/admin`, o formulário `/admin/login`, os scripts e estilos locais das duas compilações Next.js, o status HTTP e as dependências em `/api/health/ready` e `/api/health/editorial`. Todas as solicitações usam GET. Verifique também a execução de JavaScript em um navegador com Playwright.
- Após o sucesso de `public`, o modo `accept` entra com uma sessão por cookies, verifica o usuário antes e depois da renovação, publica um `post` exclusivo, lê anonimamente pela API e por `/blog/{slug}` e, se a busca estiver ativa, aguarda o slug exato nos resultados. Exclui o registro, verifica HTTP 404 pela API e encerra a sessão. `MDHAPS_MONITOR_SEARCH_TIMEOUT` define a espera da busca em segundos, por padrão 30. Use um ambiente isolado com o tema padrão e receptores de webhooks de teste. A publicação fica visível para leitores, aciona plugins e gera registros de auditoria. Passe `MDHAPS_MONITOR_EMAIL` e `MDHAPS_MONITOR_PASSWORD` de um editor dedicado como segredos do processo apenas nesta execução. Se aparecer `verify cleanup of probe-…`, confira manualmente o slug indicado.
- Execute `peak` separadamente em um ambiente de testes autorizado. Use a taxa total esperada e o limite p95 do site. O comando alterna solicitações GET à página inicial, ao formulário de login, a `/api/content/post?limit=1` e a `/api/health/live`. Aceita 1–100 solicitações por segundo, 1–20 simultâneas e 1–120 segundos. O relatório inclui a vazão real e p50, p95 e p99 em milissegundos. O teste falha se perder um horário por o cliente estar ocupado, receber resposta vazia ou status HTTP diferente de 200, ocorrer erro de rede ou p95 exceder o limite. O exemplo é uma execução de controle. Dimensione a implantação com dados reais de tráfego e um teste sustentado.

## Monitoramento de rotina

O engenheiro de plantão indicado em `MDHAPS_MONITOR_OWNER` faz o primeiro atendimento. Configure o receptor HTTPS com um canal de plantão funcional antes de ativar alertas. O engenheiro confirma a entrega, informa os editores sobre restrições de publicação e aciona o responsável pelo serviço. Combine prazos de escalonamento e acompanhe verificações perdidas de forma independente do site.

Guarde a configuração fora do repositório e das pastas de versões, legível apenas pela conta de monitoramento. Veja um exemplo para `/etc/mdhaps/monitor.json` a seguir. No Windows, use caminhos absolutos com barras normais, como `D:/Sites/mdhaps/config/.last-offsite-backup.json`. Variáveis de ambiente substituem campos JSON de mesmo nome. Os argumentos `--url`, `--ca-file` e `--config` têm prioridade.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

Emita uma chave apenas com `operations:read`. O monitor a envia em `X-API-Key` somente para `GET /api/health/operations`. As verificações de rotina não exigem a senha do editor nem acesso ao conteúdo dos backups. `DISK` e `BACKUP_MARKER` se referem ao sistema de arquivos da máquina de monitoramento. Execute `check` no servidor do site ou monte o volume de dados e o marcador como somente leitura. Execute `public` em um host externo independente e configure alertas pelo código de saída. Uma verificação local pode deixar passar problemas de roteamento externo.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` envia duas solicitações POST **reais** ao receptor configurado com `test: true` e os estados `firing` e `resolved`. Confirme que o engenheiro veja a abertura e a resolução do incidente. Para testar sem entrega externa, execute `python -m pytest tests/test_operations_monitor.py` em `core/api`. O teste usa um receptor HTTPS local com certificado temporário e cobre falha de entrega e nova tentativa.

Agende `check --config /etc/mdhaps/monitor.json` a cada minuto sem sobreposições. Use um arquivo de estado por site. Na falha inicial e na recuperação, o receptor recebe JSON com `site`, `owner`, `check`, `status`, `detail`, `runbook`, `timestamp` e `test`. HTTP 2xx confirma a entrega. As transições aceitas são registradas atomicamente. Se o receptor não responder e a condição persistir, a próxima verificação tenta a entrega novamente. Perder acesso a métricas operacionais mantém abertos os incidentes existentes dessas métricas.

## Configure um agendador

Um operador pode ativar o agendamento em uma máquina confiável. Ambos os exemplos executam apenas `check`, leem a configuração privada com `--config-only` e ignoram os valores do ambiente. Use caminhos reais para o interpretador, script e configuração. Nunca inclua senhas nem chaves nas descrições de tarefas, arquivos de unidade ou linhas de comando. Preencha uma **cópia** do [JSON de exemplo](../../deploy/operations/monitor.example.json). Confira `test-alert` e `check` antes de ativar o agendamento.

### Linux

Crie uma conta de sistema exclusiva e o grupo correspondente `mdhaps-monitor` sem login interativo. Defina o proprietário de `/etc/mdhaps/monitor.json` como `root:mdhaps-monitor` e as permissões como `0640`. Permita ao grupo atravessar os diretórios. Confirme que o serviço consiga ler o marcador de backup externo e executar Python no ambiente virtual. O systemd cria uma pasta de estado privada em `/var/lib/mdhaps-monitor`. Execute estes comandos na raiz da instalação no host escolhido.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

O temporizador começa 30 segundos após a inicialização do sistema e depois um minuto após o fim da verificação anterior. Para parar o agendamento, execute `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

O modelo [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) pressupõe instalação em `C:\Sites\mdhaps`. Crie `C:\ProgramData\MDHAPS\monitor.json` e defina `DISK` e `BACKUP_MARKER` para seu site, com `STATE` em uma pasta separada como `C:/ProgramData/MDHAPS/state/incidents.json`. Limite a ACL da configuração aos administradores e a `LOCAL SERVICE` (SID `S-1-5-19`, leitura). Conceda ao serviço leitura do marcador e modificação apenas na pasta de estado. Confira os caminhos antes de executar os comandos no PowerShell com privilégios elevados.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

A tarefa roda a cada minuto e pula uma execução se a anterior ainda estiver ativa. Consulte `LastTaskResult` para ver o último código de saída. Pare o agendamento com `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## Resposta a incidentes

A tabela mostra sufixos de variáveis `MDHAPS_MONITOR_*`. Use inteiros positivos para os limites.

| Verificação                      | Condição padrão e ação do plantonista                                                                                                                                                                                                                                            |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | Verifique externamente o DNS e o certificado. Confira o proxy, o serviço do tema e a disponibilidade dos recursos de `/_next/static/` da versão atual.                                                                                                                           |
| `admin`                          | Confira as rotas para `/admin`, o formulário de login e `/admin/_next/static/`. Recompile o painel com `ADMIN_BASE_PATH=/admin` se as URLs dos recursos apontarem para a raiz.                                                                                                   |
| `api`                            | Confira API, PostgreSQL e migração aplicada. Após falha na atualização, mantenha o tráfego pausado e siga o [plano de reversão](recovery.md).                                                                                                                                    |
| `editorial`, `redis`             | Confira o acesso da API ao Redis e ao banco. Restaure o armazenamento de sessões e repita a verificação editorial. Confira separadamente o acesso público.                                                                                                                       |
| `operations`                     | Confira a API e as permissões da chave e de quem a emitiu. Para 401/403, confira validade e revogação da chave.                                                                                                                                                                  |
| `scheduler`                      | O atraso na publicação ou retirada atingiu `SCHEDULER_LAG` (120 segundos). Confira relógio, conexão do agendador ao banco e logs. Verifique o estado dos registros atrasados.                                                                                                    |
| `search`, `theme`, `meilisearch` | A busca está indisponível, uma fila atingiu `QUEUE_LIMIT` (100 tarefas) ou a tarefa mais antiga esperou `QUEUE_AGE` (300 segundos). Confira Meilisearch, rota de revalidação e logs da API. Depois [examine a fila e repita tarefas](troubleshooting.md).                        |
| `webhooks`                       | Houve falhas definitivas na última hora ou há `WEBHOOK_LIMIT` (100 entregas incluindo novas tentativas) pendentes. Veja as respostas do receptor no histórico de entrega e restaure o manipulador. Coordene novas tentativas com o receptor para evitar execução duplicada.      |
| `disk`                           | Há menos de `DISK_MIN_PERCENT` (10%) de espaço livre no volume. Confira crescimento e rotação de arquivos, expanda o volume e mantenha um backup verificado antes da limpeza.                                                                                                    |
| `backup`                         | O marcador de backup externo verificado está ausente, danificado, com data futura ou tem pelo menos `BACKUP_MAX_HOURS` (30 horas) de idade. Confira logs de backup, horário e disponibilidade do armazenamento. Depois [repita a exportação e teste a recuperação](recovery.md). |
| `test`, `alerts`                 | Confirme as duas entregas de teste. Se falharem, confira TLS, endereço do receptor, permissão de gravação do estado e disponibilidade do canal de alertas.                                                                                                                       |
