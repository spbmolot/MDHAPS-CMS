# Gerenciamento de sites de clientes

## Separe os ambientes dos clientes

Defina `FLEET_DIR` apenas na API da agência. Use um diretório absoluto com acesso restrito fora do repositório e dos uploads públicos. Reinicie a API. Uma única instalação da agência controla o cadastro. Atribua a cada cliente banco de dados, segredos, uploads, portas e instâncias de Redis e busca próprios. Os nomes dos índices de busca podem coincidir entre sites.

1. Abra `/sites` como `admin` ou `super_admin` com `users:manage` e `settings:manage`. Em Identidade visual, configure nome da agência, cor de destaque e logotipo opcional. O design de cada site e as preferências pessoais são independentes.
2. Escolha o modelo inicial de revista ou Studio. Dê ao projeto um código exclusivo como `forma-studio`. Confira as portas geradas em `sites/forma-studio/instance.json` e recupere em sigilo as credenciais iniciais de `private/forma-studio.json` no cadastro. Mude a senha no primeiro acesso.
3. Prepare um Redis isolado. Este exemplo de PowerShell pressupõe uma instância local pronta na porta 6388 e um novo site na pasta indicada. Aguarde a mensagem de prontidão e confira o site pelo console.

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## Delegação e operações

Crie uma conta em Acesso. Selecione o cliente e salve a atribuição. O perfil `fleet_client` mostra resumos dos sites atribuídos. A edição exige outro perfil no próprio site. Entre como cliente restrito e confirme que outros sites, backups e ações do operador estão indisponíveis.

Use Verificar todos para conferir serviços, versões, último backup e histórico de operações. Antes de atualizar CMS, tema ou plugins, faça backup do site e depois confira o resultado. Cadastrar um domínio não comprova propriedade. Para o lançamento público, configure DNS, processos de produção e TLS, revise o trecho de configuração do proxy e aplique-o após cada mudança de domínio. O inicializador local é para desenvolvimento. Consulte [implantação no servidor](production.md) e [recuperação](recovery.md).

## Atualizar um grupo de sites

Defina `FLEET_RELEASE_DIR` com o diretório de uma versão verificada. Verifique os sites e selecione de um a dez na ordem desejada. Primeiro é atualizado um site, depois até três e, por fim, até seis. Confirme cada grupo seguinte. Os sites são atualizados um por vez. Se os arquivos da versão mudarem ou alguma verificação falhar, a fila para antes do próximo site.

O cartão mostra a versão do CMS, o domínio, o certificado e as operações disponíveis. Para SQLite, use `data/site.db`. Para PostgreSQL, reserve um banco e uma função exclusivos, defina `DATABASE_URL` em `core/api/.env` com o prefixo `postgresql+asyncpg://` e instale as ferramentas de cliente do PostgreSQL. Se houver mudanças nas migrações do PostgreSQL, atualize o esquema separadamente durante a manutenção. O Fleet para antes de substituir o código.

Antes de atualizar cada site do grupo, o Fleet cria uma cópia de segurança e testa a restauração. Você também pode iniciar o teste separadamente. Ele verifica o banco, as mídias, as configurações, os vínculos de importação, a busca, o acesso à conta, uma publicação de teste e o envio de um formulário. O Fleet registra a data e a duração do último teste bem-sucedido e a idade da cópia no início do teste. Esse valor estima o intervalo de possível perda de dados. Por padrão, o teste usa um processo separado com banco temporário. Com a busca ativa, instale `meilisearch` no servidor de teste.

Para testar em outro servidor, defina `FLEET_RECOVERY_RUNNER` com o caminho absoluto de um programa confiável. Ele deve transmitir o arquivo por um canal seguro à entrada padrão do primeiro comando abaixo e retornar apenas o JSON resultante. A cópia contém segredos. Domínios públicos exigem um observador independente. Defina `FLEET_PROBE_RUNNER` para executar o segundo comando da mesma forma a partir de uma rede externa. Substitua o domínio pelo seu. O observador verifica HTTPS, a página inicial, a disponibilidade da API e a versão. O resultado expira após 15 minutos.

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

Execute a restauração com uma conta separada sem privilégios. O PostgreSQL precisa das ferramentas de servidor na máquina de teste. Mantenha os diretórios padrão e chaves exclusivas para cada site. Para um domínio, coloque a cadeia de certificados em `tls/fullchain.pem` mesmo com emissão automática. Se o processo for interrompido, verifique manualmente o último site antes de reiniciar.

Se precisar reiniciar, compile e inicie o site atualizado e retome a verificação. Se as solicitações mudaram desde a cópia, salve-as, compare-as com a cópia, confirme a conferência no cartão e inicie outro grupo. Cancelar mantém as alterações já feitas. O Fleet nunca restaura automaticamente um banco antigo.
