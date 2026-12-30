# Instalação e atualização do MDHAPS

**A versão `2.0.0-rc.1` ainda não foi publicada. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

Para desenvolver em uma estação de trabalho, use o inicializador local. Ele escuta na interface de loopback e executa o Next.js em modo de desenvolvimento. Para um site público, use o instalador de Linux ou Windows Server em um servidor dedicado. Esses scripts instalam pacotes, alteram configurações de serviços e do proxy e podem emitir um certificado.

## Escolha a origem do código

Verifique a soma de verificação do arquivo local e extraia-o em um novo diretório. Comece no diretório pai. Confira se `package.json` indica `2.0.0-rc.1`.

Ao atualizar a partir da versão 1.9.1 ou `2.0.0-beta.2`, migre o banco de dados de `031` para `032`. Meça o tempo da migração `032` em uma cópia do site. Suspenda as gravações durante a atualização e reserve espaço em disco para o backup e o índice de tags.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## Requisitos locais

- Node.js `>=24.24.0 <25`, pnpm `8.15.0`, Python `3.12` com `venv` e `pip`.
- Docker com Compose v2 compatível com `up --wait` ou uma instância existente do Redis. Se usar uma instância separada, defina `MDHAPS_REDIS_URL` antes da verificação. As sessões administrativas exigem o Redis.
- Acesso pela rede aos registros de dependências e permissão de gravação na pasta de trabalho. No Windows, use a letra da unidade em maiúscula, como em `D:\Projects\MDHAPS-CMS`.
- O SQLite já está incluído. O PostgreSQL requer um banco de dados existente e um usuário com permissão para criar e migrar seu esquema.

Se necessário, instale a versão especificada do pnpm. Este comando global do npm altera o gerenciador de pacotes da máquina. Se a detecção automática selecionar o interpretador errado, indique o caminho do executável do Python em `MDHAPS_PYTHON`.

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

A verificação preliminar lê a árvore de código-fonte e confere as versões das ferramentas. Ela não instala pacotes, cria bancos de dados, inicia contêineres nem se conecta a bancos externos. Confira se o serviço do Docker está em execução antes de instalar.

## Primeira execução local

```sh
node install.js
node start.js --check
node start.js
```

Quando solicitado, informe o e-mail do administrador e uma senha exclusiva com no mínimo 8 caracteres e no máximo 72 bytes em UTF-8. O instalador pede confirmação e oculta a senha durante a digitação.

1. O instalador cria `.venv`, instala as dependências de `core/api/requirements.txt` e `pnpm-lock.yaml` e compila o SDK.
2. Se não houver uma URL externa do Redis, o Compose inicia apenas o Redis em `127.0.0.1:6381`. A instalação cria `core/api/.env` com segredos aleatórios para a aplicação, a sessão e a revalidação. Mantenha esse arquivo em sigilo.
3. O instalador verifica o Redis, aplica as mesmas migrações e cria os mesmos perfis de acesso e administrador que `core/api/app/db/init_db.py`. O banco de dados local padrão é `data/mdhaps.db`.
4. `node start.js --check` verifica os arquivos instalados, as portas livres, as configurações da API e o Redis. O inicializador aguarda a resposta de `/api/health/editorial` antes de iniciar as duas interfaces web. A primeira solicitação de uma página pode demorar mais enquanto o Next.js a compila.

| Componente | URL padrão | Variável da porta |
| --------- | -------------------------------------------------------- | ------------- |
| Site | [http://127.0.0.1:3010](http://127.0.0.1:3010) | `THEME_PORT` |
| Administração | [http://127.0.0.1:3011](http://127.0.0.1:3011) | `ADMIN_PORT` |
| API | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT` |

Use sempre o mesmo nome de host para a administração e a API. Ao iniciar, o inicializador lê o tema ativo de `config/theme-settings.json`. O tema padrão usa a porta `3010` e o Studio usa `3012`. Pressione `Ctrl+C` para parar o inicializador. Os serviços do Compose continuam em execução. Para parar apenas o Redis incluído depois que a API encerrar, use `docker compose stop redis`. Para iniciá-lo novamente, execute `docker compose up -d --wait redis`.

## Instalar o Studio com conteúdo de exemplo

Num site novo, escolha o Studio antes da primeira instalação. Use uma base de dados e uma pasta de configuração vazias. O instalador cria seis conteúdos e 54 traduções. Abra [Studio](http://127.0.0.1:3012/services/house?lang=ar) e confirme a leitura da direita para a esquerda. A reinstalação preserva as alterações. Ignore esta opção para um site padrão.

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## Automação local

Forneça `MDHAPS_ADMIN_EMAIL` e `MDHAPS_ADMIN_PASSWORD` no ambiente da etapa de instalação. Mantenha a senha fora do histórico do terminal, dos logs e dos arquivos do repositório. Em um terminal interativo, use a entrada oculta para fornecê-la apenas nessa etapa. Na CI, injete os dois valores a partir do cofre de segredos e execute `node install.js --yes` diretamente. A falta de uma credencial causa um erro antes da instalação das dependências.

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| Configuração opcional | Exemplo | Efeito |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | PostgreSQL para a instalação local. Use codificação percentual nas credenciais da URL. |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | Usa este Redis e dispensa o Docker. Uma instância existente também pode usar `rediss://`. |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | Interpretador usado para criar o ambiente virtual. |

Repita a instalação com o mesmo e-mail de administrador para reparar dependências ou migrar uma cópia local de desenvolvimento após atualizar o código. A senha e os segredos gerados são preservados. O instalador recusa um arquivo `core/api/.env` criado manualmente, um banco SQLite sem vínculo ou uma URL de conexão diferente em uma instalação gerenciada. Use uma pasta vazia para um novo site. Guarde os dados e as credenciais separadamente antes de mudar de versão.

## Próximos passos

Faça login na URL de administração e siga o guia [Crie seu primeiro site](first-site.md). Para adicionar serviços opcionais, consulte [Busca](search.md), [Análise de dados](analytics.md) e [Plugins](plugins.md). Consulte [Implantação no servidor](production.md) para automatizar a instalação e as atualizações no servidor, [Backup e recuperação](recovery.md) para proteger os dados e [Solução de problemas](troubleshooting.md) se alguma verificação falhar.
