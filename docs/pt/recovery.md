# Backup, restauração e reversão

O backup do site contém o banco de dados, os uploads com variantes WebP, a configuração, os plugins locais com `approved.json` e uma cópia de `core/api/.env` chamada `api.env` quando presente. Mantenha-o em sigilo. Guarde separadamente a versão do código ou o commit exato do Git, configurações de serviços, certificados e segredos externos ao arquivo. Planeje à parte a recuperação do Redis, do ClickHouse e do armazenamento externo. O índice de busca é reconstruído a partir do conteúdo.

## Crie e verifique um backup

Execute como operador de backup. Os comandos usam os locais padrão dos instaladores de serviços. Em desenvolvimento, execute em `core/api` com o interpretador de `.venv` da raiz. Para uma cópia consistente de migração, pause as gravações, incluindo API, tarefas em segundo plano e servidor de plugins. Um backup agendado com o site ativo pode capturar arquivos e linhas do banco em momentos ligeiramente diferentes.

Substitua o caminho de exemplo pelo nome exato do log de criação. `verify` lê o arquivo sem substituir dados do site. `--match-release` exige arquivos de API e migração correspondentes. Se necessário, use `--expected-revision` com a revisão registrada para esse backup específico.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- `--keep` se aplica separadamente a cada rótulo. A tarefa noturna mantém 14 arquivos sem rótulo. As atualizações mantêm 10 cópias `before-update`. `--keep 0` desativa a limpeza nesse comando. Monitore o espaço ocupado pelas cópias `pre-restore` e pelos snapshots de versões.
- Confira `mdhaps-backup.timer` no Linux e a tarefa agendada `MDHAPS backup` no Windows. Verifique a última execução e o espaço livre. Agendar um backup não comprova que ele foi concluído com sucesso.
- Para um local personalizado de plugins, informe `--plugins-dir` antes do subcomando e use-o sempre no agendamento, criação e recuperação. O formato antigo 1 mantém os arquivos de plugins locais intactos. Guarde uma cópia separada desses arquivos.

## Armazenamento externo

1. Monte um destino separado para este site. Confirme que o serviço de backup acessa o volume previsto. Só então crie o marcador vazio `.mdhaps-offsite` na pasta montada. O marcador ajuda a detectar a falta da montagem.
2. Prepare uma pasta privada de chaves fora da instalação, das pastas de dados e dos dois locais de backup. Execute `keygen` uma vez. Guarde uma cópia protegida independente da chave e mantenha as antigas enquanto precisar dos arquivos correspondentes.
3. Adicione os dois caminhos absolutos a `core/api/.env`. No Windows, escolha um caminho acessível à tarefa agendada, inclusive um UNC se necessário. Ambos os valores vazios mantêm os backups locais. A falta da chave ou do marcador ou uma configuração incompleta faz o backup falhar.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

Repita a criação. Confirme o arquivo criptografado `.tar.gz.enc` no armazenamento externo e confira `config/.last-offsite-backup.json`. O arquivo local `.tar.gz` continua confidencial. Teste a restauração pela cópia externa com a chave guardada separadamente. Um ponto de montagem local por si só não confirma que outra máquina tenha uma cópia.

## Restaure em um destino separado

1. Use código confiável correspondente ao arquivo, ambiente Python preparado, pastas de dados vazias e o mesmo mecanismo de banco de dados. Preserve o site e o banco originais. Para PostgreSQL, prepare um banco vazio separado com `pg_dump`, `pg_restore` e `psql` disponíveis. Não execute `init_db.py` antes de restaurar. Reserve espaço temporário para o arquivo extraído e cópias das pastas de dados.
2. Mantenha o destino da recuperação offline. Pare a API e o servidor de plugins, desative gravações agendadas, notificações de saída e integrações. Configure instâncias diferentes de Redis e busca para o teste. Nunca conecte a instalação de teste a um banco de produção.
3. Verifique o backup no destino. Se estiver criptografado, forneça a chave correspondente via `MDHAPS_BACKUP_KEY_FILE`. Se precisar das configurações arquivadas, use `verify --extract-env` com um novo arquivo privado fora do site. Revise e adapte credenciais, caminhos e URLs antes de gravar `core/api/.env` no destino. A restauração preserva esse arquivo.
4. Os comandos a seguir substituem o banco e as pastas de dados gerenciadas do destino. Confira antes os caminhos e o backup. Mantenha ativo o backup automático de segurança. Se o esquema PostgreSQL diferir da revisão arquivada, restaure em um banco vazio. Se o backup for de outra versão, prepare primeiro o código correspondente.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## Reverta uma atualização malsucedida

Mantenha o tráfego pausado. Pare todos os processos de gravação e aguarde o fim dos backups. No servidor afetado, use o backup `before-update` verificado e a cópia anterior do código indicados no log de atualização. Os exemplos pressupõem instalação por código local, arquivo escolhido e revisado explicitamente, configurações corretas de destino e outro backup verificado. No PostgreSQL, escolha um banco vazio separado antes de restaurar entre versões de esquema. Como o código atual pode diferir do anterior, verifique separadamente com o código correspondente antes de operar na própria instalação.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

Uma instalação Git usa um commit anterior em vez da pasta da versão. Nesse caso, pule as verificações anteriores da pasta de código. Após restaurar os dados correspondentes, remova a variável `MDHAPS_SOURCE_DIR` e execute o atualizador instalado com `--ref COMMIT --no-backup` ou `-Ref COMMIT -NoBackup`. Substitua `COMMIT` pelo identificador anotado. Essas opções pulam o backup do atualizador. Use-as apenas com uma cópia de recuperação verificada.

## Confirme a recuperação

Confira o acesso dos serviços às pastas de dados e proteja os segredos da configuração. Verifique a [prontidão do servidor](production.md), login de administrador, publicações traduzidas, URLs de mídia, aprovações de plugins, busca e próximo backup. Se a busca estiver ativa e o atualizador não reconstruiu o índice, execute `python scripts/reindex_search.py` em `core/api` com o ambiente de destino. Compare os dados com a última publicação conhecida. Registre o horário do snapshot e a duração da restauração antes de retomar o tráfego.

## Verificação dos originais

Ao criar, verificar e restaurar a cópia, o sistema compara os originais aos registros da biblioteca de mídia no instantâneo do SQLite ou PostgreSQL. Confere a presença, o tamanho e a soma `SHA-256` quando registrada. Uma divergência impede a aceitação da nova cópia antes da rotação. Suspenda as gravações, refaça a cópia e teste a restauração separadamente.

Na primeira restauração do SQLite, a pasta padrão de plugins pode conter `plugins/README.md` sem alterações e arquivos `.gitkeep` vazios. Se houver outros dados, preserve-os e escolha pastas de destino vazias.
