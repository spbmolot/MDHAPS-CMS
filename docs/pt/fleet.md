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
