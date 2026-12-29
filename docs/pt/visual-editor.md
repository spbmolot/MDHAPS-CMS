# Editor visual e seções reutilizáveis

## Ative o editor

No esquema da página, confira se `page.blocks` é do tipo `blocks` e se o tema ativo aceita os tipos de bloco necessários. Consulte `examples/page-builder/content-types.json`. Faça backup do esquema atual e visualize a importação antes de aplicá-la. O editor exige permissão de gravação no registro ou na tradução.

Abra o editor visual ao lado de uma página ou no formulário de edição. Também é possível abrir uma revisão de trabalho acrescentando `&visual=1` à URL atual. Os bloqueios de revisão continuam em vigor.

Em sites existentes, atualize primeiro o tema. Se o campo `blocks` já existir, abra as configurações do tipo `page` e clique em **Adicionar secções em falta**. Os campos e as seções existentes permanecem intactos. Revise a lista e salve o esquema. Para o Studio, consulte o exemplo `examples/studio/site.json`.

## Monte uma página

1. Escolha um layout ou uma seção da biblioteca. Se já houver conteúdo, os itens novos entram após o bloco selecionado. Default aceita capa, cartões, texto, galeria e chamada para ação. Studio inclui capa e catálogo de serviços. Os dois temas também oferecem indicadores (`stats`), etapas (`steps`), citações (`quote`), planos e preços (`pricing`) e perguntas frequentes (`faq`).
2. Edite o texto diretamente. Use o painel lateral para links, imagens e listas aninhadas. Arraste a alça ou use as setas. Use Estrutura para localizar seções em páginas longas.
3. Ajuste o espaçamento interno e o raio dos cantos. Escolha as cores do texto e do fundo, a imagem de fundo, a fonte, o tamanho, o peso e o alinhamento. Nas grades, defina de 1 a 4 colunas e o espaço entre os itens.
4. Para reutilizar a formatação, copie-a, selecione outra seção e cole os estilos. O conteúdo da segunda seção permanece intacto. A cópia inclui as configurações de todos os tamanhos de tela.

## Contêineres e colunas

Adicione um contêiner (`container`) e abra-o na estrutura. Arraste uma seção para dentro dele ou utilize os botões de deslocação. A lista `blocks` deve conter de 1 a 12 elementos. Pode incluir mais um nível de contêineres. Mantenha a capa `hero` e o catálogo de serviços `service_grid` no nível superior.

Escolha de 1 a 4 colunas. Em `tracks`, atribua a cada coluna um peso de 1 a 12. Com `[2, 1]`, a primeira coluna terá o dobro da largura da segunda. Defina o espaçamento e o alinhamento vertical (`vertical`). Em cada seção interna, indique quantas colunas ocupa (`span`, de 1 a 4). Altere as proporções no tablet ou use `[1]` no celular. Cada seção fica limitada às colunas disponíveis. Se a largura da grade for inferior a 240 pixels, ela passa a ter apenas uma coluna para manter o conteúdo legível.

## Adapte a seção às diferentes telas

Digite uma largura entre 320 e 2560 pixels na barra de ferramentas superior. O editor muda automaticamente para o modo correspondente.

1. Computador, 1280 pixels. Defina os estilos de base para todas as telas. Por exemplo, exiba os planos em três colunas.
2. Tablet, 768 pixels. Em larguras abaixo de 1024 pixels, os ajustes do tablet substituem apenas os valores de base alterados. Escolha duas colunas.
3. Celular, 390 pixels. Em larguras abaixo de 640 pixels, os ajustes do celular se sobrepõem aos do tablet. Escolha uma coluna. Redefina esse valor no celular para voltar às duas colunas do tablet. Redefina-o também no tablet para recuperar as três colunas iniciais.

A visibilidade segue as mesmas regras. Para exibir no celular uma seção oculta no tablet, mude para a visualização do celular. Selecione a seção em **Estrutura** e desmarque **Ocultar seção** em **Estilo**. Os blocos ocultos continuam no código da página. Nunca guarde dados privados nesses blocos.

Se você ocultar a capa principal e nenhum outro título de primeiro nível ficar visível, o tema exibirá o título da página como `h1`.

Ao remover a imagem de fundo na visualização do celular, ela permanece nas telas maiores. Redefina a configuração da imagem para recuperar o fundo herdado. Também é possível redefinir todos os ajustes de um tamanho de tela ou restaurar os estilos do tema em todas as telas.

Troque o idioma e confira o contraste e as quebras de linha nas três larguras. Clique em **Aplicar** para transferir as alterações ao formulário da página. Salve o rascunho e abra a prévia do site antes de publicar.

## Conjuntos de páginas e estilos globais

A biblioteca inclui três conjuntos. Sora destina-se a uma oficina de cerâmica, Loopline a um estúdio de produtos digitais e Bruma a cabanas na floresta. Verifique os endereços propostos e altere-os se necessário. Depois de verificar as permissões e os endereços, o sistema cria três rascunhos de uma só vez. Em caso de conflito, não cria rascunhos nem substitui páginas existentes. Pode também inserir uma cópia de uma página após a seção selecionada. Antes de publicar, reveja as links, os textos e os preços de exemplo em euros.

No painel de design da capa, escolha uma ilustração por tamanho de tela ou restaure a do tema. No Default, a imagem de capa enviada tem prioridade.

Com a permissão `settings:manage`, pode pré-visualizar os estilos de um conjunto e ajustar a paleta, os tipos de letra, a largura da página, os espaços e os cantos arredondados. A pré-visualização não altera o site. Os estilos globais são salvos em separado e afetam de imediato todas as páginas do tema ativo, mesmo quando está a editar um rascunho. As definições da seção em `_design` prevalecem sobre as globais. A paleta escura e a cor de destaque pessoal do visitante mantêm a prioridade.

## Reutilizar e desfazer

Use desfazer e refazer ao editar. Salve uma seção de uso frequente na biblioteca e insira uma cópia em outra página. Revise links, traduções e textos alternativos das imagens da cópia. Para alterações já salvas, use o [histórico de revisões](content.md). Confira a compatibilidade do tema antes de trocar de modelo.

No Studio, o editor e o site consultam os serviços publicados por `POST /api/public/studio/services`, até 100 identificadores por solicitação. O catálogo fornece o prazo no idioma escolhido. Se faltar um serviço, confira o endereço e a publicação.

## Manter a ligação entre secções

Ao mover uma secção, o identificador mantém-se. Uma cópia e os blocos que a compõem recebem novos identificadores. Pode alterar a ordem na tradução. O Studio herda o estilo das secções associadas ao original. O Default permite estilos próprios. Para uma secção independente, escolha a opção de utilização apenas no idioma atual.

Se duas citações não puderem ser associadas automaticamente, compare-as com o original no editor de traduções e indique a origem de cada uma. Se o original ainda não tiver identificadores, guarde-o com permissões de edição ou peça ao administrador que prepare as páginas antigas. Antes de publicar, verifique a vista móvel e a opção de anular.
