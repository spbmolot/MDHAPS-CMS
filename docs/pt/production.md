# Instalação, atualização e monitoramento do servidor

**A versão `2.0.0-rc.1` ainda não foi publicada. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

Use os instaladores de serviços em um servidor isolado onde o MDHAPS possa controlar o site, nomes de serviços, portas escolhidas e configuração do proxy. Em uma estação de trabalho, use o [instalador local](installation.md). Antes de alterar uma instalação existente, agende uma janela de manutenção e prepare um [backup testado](recovery.md).

## Antes de começar

1. Prepare Ubuntu ou Debian com `apt-get` e `systemd` ou Windows Server com acesso de administrador. Escolha um sistema com Python `3.12` disponível. A compilação exige Node.js `>=24.24.0 <25` e pnpm `8.15.0`. Os instaladores podem instalar pacotes do sistema. Revise-os antes de executar como administrador.
2. Aponte o domínio para este host. Libere o tráfego nas portas `80` e `443` e confira os registros IPv4 e IPv6. Reserve as portas internas para processos locais. Se um proxy ou balanceador já termina o TLS, ajuste a origem e o encaminhamento antes de liberar o tráfego.
3. Prepare um Redis dedicado às sessões de navegador. O Linux instala o Redis localmente. O Windows usa por padrão um servidor existente em `127.0.0.1:6379` ou `MDHAPS_REDIS_URL`. A opção `MDHAPS_REDIS=1` seleciona o Memurai Developer apenas para desenvolvimento ou testes, conforme as [perguntas frequentes do fornecedor](https://www.memurai.com/faq).
4. Escolha SQLite para um site pequeno ou prepare um banco PostgreSQL vazio, seu proprietário e ferramentas de cliente compatíveis. Nenhum instalador de servidor cria o banco PostgreSQL. Reserve espaço para dependências, compilação, uploads, restaurações temporárias e backups.
5. Confira a soma de verificação da versão e extraia o código em uma pasta separada do destino. Guarde essa versão. Para repositórios privados, use uma cópia de trabalho confiável e passe o caminho em `MDHAPS_SOURCE_DIR`. Nunca inclua tokens de acesso na URL do repositório.

## Linux com nginx e systemd

Execute na pasta do código-fonte. O instalador interativo solicita destino, domínio, portas, serviços, banco de dados e credenciais de administrador. O destino padrão é `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

Para instalação automática, injete `MDHAPS_ADMIN_PASSWORD` por uma variável protegida da tarefa. Substitua o domínio e o endereço do exemplo. O comando a seguir solicita um certificado Let's Encrypt via Certbot, ativa a busca e mantém o ClickHouse desativado. Use um único método de instalação por site.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Execute estas verificações no host. Se `systemd` estiver indisponível, o script pode ter gravado arquivos sem iniciar serviços. Considere a instalação incompleta nesse caso.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server com IIS e NSSM

Abra o Windows PowerShell como administrador na pasta do código-fonte. O instalador usa Chocolatey, IIS URL Rewrite e ARR, NSSM e opcionalmente win-acme. Prepare primeiro a conexão ao Redis. O destino padrão é `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

Para instalação automática, injete `MDHAPS_ADMIN_PASSWORD` e `MDHAPS_REDIS_URL` em um processo isolado de provisionamento. Substitua os valores de exemplo antes de começar. Esse perfil usa um Redis existente. O instalador do Windows não instala o ClickHouse.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

Confira o estado dos serviços, a tarefa de backup e os logs do instalador.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Parâmetros do instalador

| Variável                                                                           | Significado                                                                                                                                            |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Nome do site e nome do host sem esquema nem caminho.                                                                                                   |
| `MDHAPS_THEME` | Para um site novo com o Studio, defina `MDHAPS_THEME=studio`. O valor inicial é `default`. Os exemplos requerem uma base de dados e uma pasta de configuração vazias. As atualizações mantêm o tema escolhido. O instalador verifica o tema ativo na API e compara a versão, os idiomas e os blocos em execução com o manifesto. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Portas internas. Valores iniciais `8020`, `3011`, `3010`, `8030`. Use portas livres distintas.                                                         |
| `MDHAPS_DB`                                                                        | `sqlite` ou `postgresql`. Para PostgreSQL, defina também `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` para instalar Meilisearch local, `0` para pular.                                                                                                   |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Apenas Linux. `1` para instalar ClickHouse, `0` para pular.                                                                                            |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Use `1` e um endereço de contato para emitir certificados automaticamente.                                                                             |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | Pasta externa de backups e arquivo separado de chave privada. Consulte [Recuperação](recovery.md).                                                     |

No Linux, passe variáveis adicionais pelo ambiente de provisionamento ou adicione seus nomes a `sudo --preserve-env`. Passe segredos apenas por uma etapa protegida. Confira o arquivo `core/api/.env` gerado e as permissões sem imprimir segredos na CI. Guarde uma cópia das configurações fornecidas apenas pelo ambiente do serviço.

Em um servidor novo, `MDHAPS_SEARCH=0` pula a instalação local do Meilisearch e grava `SEARCH_ENABLED=false` em `core/api/.env`. Uma nova instalação local também desativa a busca. Sem essa configuração, a busca continua ativa. Para um serviço externo, defina `SEARCH_ENABLED=true` e configure a [busca](search.md). Reinicie a API e execute `python scripts/reindex_search.py` em `core/api`.

Na inicialização local, `node start.js` lê o tema ativo. Para Studio, define `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` e limpa `THEME_REVALIDATE_URL`. Default usa `/api/revalidate` na porta `3010`. Defina `THEME_PORT` para mudar a porta. Reinicie os aplicativos depois de trocar o tema.

## Prontidão e monitoramento

Substitua a origem de exemplo nestes comandos. Execute a verificação pública também fora da rede do site. Confira o certificado TLS e o redirecionamento de HTTP antes de entrar. Em produção, o login no painel exige HTTPS e a origem exata em `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- Verifique `/api/health/live` para o processo da API, `/api/health/ready` para prontidão pública e `/api/health/editorial` para o banco de dados e o armazenamento de sessões. Uma falha do Redis pode bloquear editores enquanto leitores ainda veem as páginas.
- Entre em `/admin/login`, confira um upload e uma página traduzida. Verifique o índice de busca se estiver ativo. Confirme que uma página inexistente retorna HTTP 404. Aprove e sincronize apenas [plugins](plugins.md) revisados.
- Use `/api/health/operations` para filas e integridade do banco. Conceda à chave de monitoramento apenas `operations:read`. Guarde a configuração fora do site com acesso limitado à conta de monitoramento. Execute `test-alert` para testar a entrega e agende `check` periodicamente. O modo `accept` cria e exclui conteúdo público de teste. Use-o em homologação isolada. A busca só é testada se estiver ativa.

Exemplo de arquivo de monitoramento para Linux. No Windows, substitua caminhos absolutos por caminhos locais como `C:/Sites/mdhaps`. Configure primeiro o marcador de backup externo. Substitua todos os valores de exemplo e use um receptor real de alertas.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## Atualize um servidor em execução

1. Confira o espaço livre, as versões das ferramentas e o último arquivo recuperável. Anote o commit atual ou a pasta da versão. Pause as gravações e aguarde o fim dos backups. Teste primeiro em uma cópia de homologação. Meça o tempo da migração `032` em uma cópia do site. Suspenda as gravações durante a atualização e reserve espaço em disco para o backup e o índice de tags.
2. Extraia a nova versão em outra pasta e execute o atualizador pelo site instalado. Defina `MDHAPS_SOURCE_DIR` com a pasta do novo código. Por padrão é criado um backup `before-update`. Os scripts podem parar serviços, migrar o banco, recompilar aplicações e atualizar o índice de busca.
3. Repita as verificações de prontidão e um login real. Confirme a retomada dos backups agendados e do monitoramento. Se a atualização falhar, mantenha o tráfego pausado e siga [Recuperação](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Se a instalação acompanha o Git diretamente, remova a variável `MDHAPS_SOURCE_DIR` e use o mesmo atualizador com `--ref` no Linux ou `-Ref` no Windows seguido de uma tag ou commit revisado. A cópia local usa o caminho de origem salvo se você não informar outro. Para mudar a URL pública das verificações de atualização, defina `MDHAPS_SITE_URL`.

Para usar a API separadamente, crie a imagem na raiz do projeto. O exemplo usa Python 3.12. Use volumes persistentes para dados, configuração, arquivos enviados e cópias. Passe os dados de conexão e as duas chaves secretas pelo ambiente. O exemplo de serviço Linux executa `core/api/start.sh` com `ENVIRONMENT=production`. Após reiniciar, verifique `GET /api/health/ready`. Se o banco estiver indisponível, espere HTTP 503.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```
