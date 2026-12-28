# Criação e troca de temas

## Escolha a interface

Um tema é uma aplicação Next.js com um manifesto `theme.json`. O processo do site serve as páginas. A API lê o manifesto ativo para validar recursos. Escolher um tema no painel altera a configuração. Implante a interface correspondente separadamente e encaminhe o tráfego a ela. O instalador padrão inicia o tema padrão.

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
