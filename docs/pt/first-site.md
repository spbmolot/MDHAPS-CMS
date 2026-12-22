# Publique sua primeira página

## Confira a instalação

1. Conclua a [instalação](installation.md) e inicie os três processos. Abra [o console](http://127.0.0.1:3011) com a conta de administrador que você criou. Nos servidores, o console costuma ficar em `/admin`. Os caminhos no restante do manual são relativos a esse console.
2. Em Configurações, informe o nome do site, a URL pública canônica e os dados de contato. Teste os links com a origem pública real. Confira o tema ativo antes de criar conteúdo. Default e Studio têm requisitos diferentes de conteúdo e blocos.
3. Abra `/settings/locales`. Confira os idiomas ativos e o padrão para novos conteúdos. O perfil armazena o idioma e a cor da interface e o modo claro ou escuro. Alterar a interface não traduz artigos.

## Use uma página de teste

Em Conteúdo, selecione o tipo de página, crie um registro e dê a ele um endereço exclusivo como `about-team`. Adicione um título e uma breve introdução. Preencha os campos obrigatórios e salve o rascunho. Se o tipo não aparecer, confira o esquema em `/settings/content-types` e o [contrato do tema](themes.md).

Visualize a página como editor e confira o layout em dispositivos móveis. Abra a URL pública normal em uma janela anônima sem o token de pré-visualização. Uma página nova ainda não publicada deve permanecer privada. Com a permissão adequada, publique imediatamente ou siga a [revisão editorial](content.md). Use o link do tema para confirmar o título e o idioma da página publicada.

## Testes de aceitação

- Recarregue a página sem fazer login. Se a versão anterior persistir, confira a invalidação do cache do tema e a [solução de problemas](troubleshooting.md).
- Crie uma [tradução](translations.md), troque de idioma no site público e gere o [relatório de SEO](seo.md).
- Entre com uma conta restrita e confira se apenas as ações atribuídas estão disponíveis. Antes de convidar a equipe, configure os [backups](recovery.md).
