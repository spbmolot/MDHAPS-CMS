# Criação e troca de temas

## Escolha a interface

Um tema é uma aplicação Next.js com um manifesto `theme.json`. O processo do site serve as páginas. A API lê o manifesto ativo para validar recursos. Escolher um tema no painel altera a configuração. Implante a interface correspondente separadamente e encaminhe o tráfego a ela.

Para um site novo com o Studio, defina `MDHAPS_THEME=studio`. O valor inicial é `default`. Os exemplos requerem uma base de dados e uma pasta de configuração vazias. As atualizações mantêm o tema escolhido. O instalador verifica o tema ativo na API e compara a versão, os idiomas e os blocos em execução com o manifesto.

| Tema    | Local            | Porta local | Blocos de página                                                                                       |
| ------- | ---------------- | ----------- | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`      | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`      | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

Cada `container` admite de 1 a 12 secções na lista `blocks`. Pode incluir mais um nível de contentores. Mantenha `hero` e `service_grid` no nível superior. As mesmas regras aplicam-se às traduções.

Default inclui blog, páginas de conteúdo e busca. Studio é um catálogo de serviços com perfis de especialistas e consultas. Ambos oferecem dez idiomas de interface. Os dicionários fornecem os rótulos e o CMS, o material traduzido. Se a interface mudar de idioma e um artigo continuar no original, confira o [fluxo de tradução](translations.md).

## Execute o Default localmente

Comece com a API inicializada em `8020`. Após instalar as dependências, execute estes comandos na raiz do repositório. No Windows, use a letra da unidade em maiúscula. Os scripts do pacote selecionam o webpack.

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

Publique uma página padrão, abra a URL localizada e confira título, links e mídias. Solicite `/api/theme-runtime` ao processo do tema. Os campos `theme`, `version`, `locales`, `reservedSlugs` e `pageBlocks` descrevem a compilação real.

- Antes de compilar, defina `NEXT_PUBLIC_API_URL` com a origem acessível ao navegador sem `/api`. O código compilado do navegador mantém esse valor. Recompile o tema após alterações.
- Ao iniciar, defina `MDHAPS_API_URL` com o endereço do lado do servidor, incluindo `/api`. Mantenha endereços privados e credenciais fora das configurações do navegador.
- Para atualizações imediatas no Default, aponte `THEME_REVALIDATE_URL` na API para a rota `/api/revalidate` do tema. Configure o mesmo segredo privado `REVALIDATE_SECRET` nos dois serviços. Ao publicar, a API verifica a rota vizinha de execução. Consulte [configuração](configuration.md).

## Teste o Studio isoladamente

A demonstração repetível mais rápida usa instalações descartáveis da API. Ative o ambiente Python, instale as dependências do projeto e execute estes comandos na raiz. O teste importa o exemplo, executa um tema compilado e verifica páginas reais no Chromium. Simula as respostas do perfil.

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

Para uma demonstração persistente, use uma API vazia em `8021` com banco de dados, configurações, uploads e segredos próprios. Permita a origem do navegador na configuração da API. Inicie o Studio na raiz do repositório em outro terminal.

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

O Studio busca conteúdo a cada solicitação. Na API, aponte `THEME_RUNTIME_URL` para `http://127.0.0.1:3012/api/theme-runtime`. Deixe `THEME_REVALIDATE_URL` sem definir nessa instalação. Confira se a resposta de execução identifica o Studio. Use o token de acesso do administrador de destino em `MDHAPS_TOKEN`. Em `core/api`, execute cada comando de prévia, examine o plano e só então execute o equivalente com `--apply`. Em um destino limpo, isso publica seis registros de exemplo e 54 traduções.

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

A opção `--set-source-ru` altera o idioma padrão de todo o site. Use-a apenas na demonstração com originais em russo. Informe o prazo mínimo comum em `minimum_weeks` e o especialista em `specialist`. Para prazos sem número de semanas, traduza `duration`.

Confira `/services/house` e `/specialists/vera`, mude para árabe e teste o formulário de consulta em um ambiente de entrega isolado. Omita `--content` nas próximas importações de perfis para evitar conflitos com endereços existentes.

## Desenvolva e implante uma variante

1. Copie um tema existente para uma nova pasta em `themes/`, excluindo compilações, dependências e arquivos de ambiente. Use nome de pacote e identificador de pasta exclusivos. Atualize manifesto, rota de execução, scripts e porta. Confirme que a API vê a pasta por meio de `THEMES_DIR`.
2. Implemente cada bloco declarado no renderizador, reserve as rotas fixas da aplicação e atualize os dicionários. Compare o resultado com o [editor visual](visual-editor.md). Gere tipos pelo [guia da API](api.md). Teste uma tradução longa no celular, uma ausente e um registro vinculado ainda não publicado.
3. Confira se um slug inexistente retorna HTTP 404. Evite `loading.tsx` acima de rotas que chamam `notFound()`, pois o streaming pode já ter enviado HTTP 200. Mantenha as prévias de rascunhos fora dos caches públicos.
4. Faça backup do site. Implante primeiro o novo renderizador em uma porta livre, confira os recursos e altere juntos a configuração e o roteamento do proxy. Guarde a compilação anterior e a configuração para reversão. Uma publicação recusada pode indicar que o renderizador implantado não aceita um bloco solicitado.

Os dois temas usam os idiomas ativos entre os dez disponíveis. Confira a URL sem prefixo para o idioma principal. Se faltar uma tradução, verifique o original e `canonical`. Inclua em `hreflang` apenas versões publicadas disponíveis. Defina o endereço público em `NEXT_PUBLIC_SITE_URL`. Compare os títulos e links antes de publicar e depois de retirar a tradução.

## Primeiro site com o gerador

Na raiz do repositório escolha uma agência `agency`, uma revista `journal` ou um catálogo com pedidos de informação `catalog`. Use uma pasta nova. Adicione `--javascript` para JavaScript ou `--no-tailwind` para CSS puro.

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

Abra `/ru/services` na porta 3000. Sem API, os exemplos são locais e o envio de pedidos fica desativado. Pare o servidor. Use um CMS de teste vazio com Redis e sem revisão obrigatória. No terminal, defina `MDHAPS_API_URL` com o sufixo `/api` e um token temporário de administrador em `MDHAPS_TOKEN`. Use HTTPS fora da máquina local.

```bash
pnpm cms:check
pnpm cms:apply
```

O primeiro comando verifica `theme.json`, permissões e conflitos sem gravar. O segundo cria modelos, traduções e formulário e publica exemplos. Guarde `.mdhaps-starter.json` fora do Git para retomar ou limpar. Remova o token. Mantenha o endereço da API e configure a origem pública em `MDHAPS_SITE_URL`.

```bash
pnpm lint
pnpm build
pnpm start
```

As páginas são geradas sob demanda. Salve as configurações, limpe `THEME_REVALIDATE_URL`, aponte `THEME_RUNTIME_URL` para `/api/theme-runtime` da nova versão e reinicie a API antes de ativar. Para limitar por IP, encaminhe `/api/public/forms/` diretamente à API por um proxy confiável.

Publique um serviço em um endereço novo. Para a revista verifique `/ru/articles` e para o catálogo `/ru/products`. Teste a troca de idioma no celular, o título, `canonical`, a resposta 404 e o recebimento de um pedido. Coloque o manifesto em `themes/my-site/` no servidor da API, ative o tema e direcione o tráfego ao processo testado. Ao atualizar, aumente a versão do manifesto e repita o teste antes da troca.

Para limpar o mesmo site de teste, restaure o token temporariamente e execute `pnpm cms:remove`. Examine os itens ignorados. Conteúdos alterados ou referenciados, modelos, idiomas, formulário e pedidos são mantidos. Prepare sua própria página inicial antes de remover os exemplos.
