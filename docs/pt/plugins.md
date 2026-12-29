# Desenvolvimento e implantação de plugins

## Comece com dois exemplos

O processo separado `core/plugin-host` carrega módulos JavaScript e Python e atende solicitações da API. Os módulos executam com as permissões da conta de serviço. Revise código e dependências antes de iniciá-lo. Use um site de teste com o tipo de conteúdo padrão `post`.

1. Na raiz do repositório, instale as dependências e ative o ambiente Python. Em um terminal privado, gere um valor aleatório de `PLUGIN_HOST_SECRET` para o laboratório, por exemplo com o comando a seguir. Passe o valor aos dois processos pelos respectivos ambientes. Não inclua o segredo em commits nem logs.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Defina `PLUGIN_HOST_URL=http://127.0.0.1:8030` no ambiente da API. Reinicie a API após configurar os dois valores. Se o site funcionar sem plugins, deixe ambas as variáveis sem definir. Consulte [configuração](configuration.md).
3. Use uma pasta nova para os dois exemplos revisados. Execute os comandos PowerShell a seguir na raiz com `PLUGIN_HOST_SECRET` já definido nesse terminal. Nas próximas execuções, escolha outra pasta ainda não usada.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. Em outro terminal, verifique `GET http://127.0.0.1:8030/health`. Como administrador, abra Plugins, selecione Sincronizar com o servidor e ative `seo` e `reading-time`. Recarregue o painel para atualizar os recursos disponíveis. Reinicie o serviço e sincronize sempre que arquivos de plugins mudarem.

## Confira o resultado

- Salve um rascunho com título e um parágrafo em `body`. Deixe `meta_title` e `meta_description` em branco. O plugin de SEO preenche os campos vazios e mantém o texto digitado manualmente. Após configurar `siteUrl`, solicite `GET /api/ext/seo/sitemap.xml` pela API do CMS. Confirme que nenhum endereço de rascunho apareça.
- O exemplo Python grava `meta.reading_minutes`. Defina `maxWords` com um valor positivo baixo e tente salvar um post mais longo. Deve ocorrer um erro de validação e a versão anterior deve permanecer intacta. Volte o limite a zero.
- A rota de estimativa exige sessão de editor. No Bash, defina `MDHAPS_TOKEN` com o token de acesso do usuário obtido conforme o [guia da API](api.md). Na velocidade padrão, o resultado indica três palavras e um minuto.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Catálogo de exemplos

O diretório `examples/plugins` contém os exemplos revisados da tabela abaixo. Cada pasta tem um `README.md` com os passos de instalação, as configurações e os limites. Copie as pastas necessárias para `PLUGINS_DIR`, depois reinicie o serviço, sincronize e ative os plugins como descrito acima. Os botões dos editores e da biblioteca de mídia aparecem depois de recarregar o painel administrativo e exigem permissões de editor. Os exemplos em Python são executados com o interpretador de `PLUGIN_PYTHON`.

| Plugin              | Ambiente   | Onde funciona                                               | O que faz                                                                                                                                                                       |
| ------------------- | ---------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript | Editor de conteúdo, Editor de tradução, Biblioteca de mídia | Sugere traduções, reescritas, textos de SEO e Open Graph e descrições de imagens por meio do Ollama ou de uma API compatível com OpenAI. Uma pessoa revisa e salva o resultado. |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                                | Fornece um feed Atom 1.0 com os 20 posts publicados mais recentes.                                                                                                              |
| `brand-dictionary`  | JavaScript | Editor de conteúdo                                          | Confere o texto com os termos de marca preferidos sem alterar o rascunho.                                                                                                       |
| `image-palette`     | JavaScript | Biblioteca de mídia                                         | Encontra as duas cores mais frequentes de uma imagem e as copia como códigos HEX.                                                                                               |
| `indexnow`          | JavaScript | Após publicar, alterar e despublicar                        | Informa aos mecanismos de busca via IndexNow o endereço de um post alterado.                                                                                                    |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                          | Fornece um feed JSON Feed 1.1 com os 20 posts publicados mais recentes.                                                                                                         |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                           | Fornece a marcação schema.org Article em JSON-LD de um post publicado: título, datas, autor e imagem.                                                                           |
| `markdown-export`   | Python     | Editor de conteúdo                                          | Baixa o artigo atual em Markdown sem salvar alterações.                                                                                                                         |
| `photo-redaction`   | JavaScript | Biblioteca de mídia                                         | Cobre as áreas selecionadas com retângulos pretos opacos em uma nova cópia PNG.                                                                                                 |
| `photo-studio`      | JavaScript | Biblioteca de mídia                                         | Cria uma capa 16:9, uma miniatura quadrada e uma cópia WebP na biblioteca de mídia.                                                                                             |
| `reading-time`      | Python     | Ao salvar, `POST /api/ext/reading-time/estimate`            | Grava `meta.reading_minutes` nos posts e pode impor um limite de palavras.                                                                                                      |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                                 | Fornece um feed RSS 2.0 com os 20 posts publicados mais recentes.                                                                                                               |
| `seo`               | JavaScript | Ao salvar, `GET /api/ext/seo/sitemap.xml`                   | Preenche os campos vazios `meta_title` e `meta_description` dos posts e fornece o mapa do site.                                                                                 |
| `text-stats`        | JavaScript | Editor de conteúdo                                          | Conta as palavras ou os caracteres de cada campo de texto sem alterar o rascunho.                                                                                               |
| `translation-check` | Python     | Editor de tradução                                          | Encontra números e marcadores ausentes em cada campo traduzido.                                                                                                                 |
| `typographer`       | Python     | Editor de conteúdo                                          | Mostra uma prévia de aspas e travessões russos sem editar o texto original.                                                                                                     |
| `utm-builder`       | JavaScript | Editor de conteúdo                                          | Monta links de campanha com parâmetros UTM sem alterar o rascunho.                                                                                                              |
| `watermark`         | JavaScript | Biblioteca de mídia                                         | Salva uma cópia WebP assinada na biblioteca de mídia e mantém o original inalterado.                                                                                            |

## Escreva um plugin

Para iniciar em JavaScript, execute o gerador interativo. Ele cria uma pasta no diretório atual. Copie a pasta revisada para `PLUGINS_DIR`. Consulte os tipos em `packages/plugin-api` e uma implementação em `examples/plugins/seo`.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Em Python, crie uma pasta chamada `title-check` com estes dois arquivos. O nome deve coincidir com `slug`. Escolha um interpretador com as dependências do plugin já instaladas.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

Teste um título de duas letras e outro mais longo. A primeira tentativa de salvar deve falhar com `422`. Um hook anterior à gravação pode retornar substituições de `fields` e `meta`. Ao substituir, preserve os valores alheios à mudança. A API controla `slug` e `status`. Mantenha o hook curto, pois ele roda dentro da transação de gravação. Para integrações independentes após a confirmação, use [webhooks](api.md).

## Empacote e aprove uma versão

1. Revise o código antes de empacotar. A validação executa o módulo. Por padrão, a ferramenta usa `examples/plugins`. Especifique outra pasta pai com `--source`. Inclua explicitamente scripts e dados extras em `releaseFiles`. Mantenha as credenciais fora do pacote.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. Em versões assinadas do GitHub, confira a soma de verificação, o emissor e a identidade do fluxo de trabalho antes de extrair. Substitua os valores pelo repositório e pela versão confiáveis. Execute na pasta com os três arquivos baixados.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Pare o serviço e copie a pasta verificada. Com `NODE_ENV=production`, liste as versões exatas aprovadas em `PLUGINS_DIR/approved.json`. Inclua apenas plugins revisados. Um array vazio desativa todos. A lista verifica identidade e versão, então restrinja a gravação à conta de implantação.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. Reinicie, sincronize, ative e teste um rascunho antes de publicar. Se uma verificação obrigatória configurada não puder rodar, a gravação pode retornar `503`. Confira o log do serviço, a versão aprovada, o segredo compartilhado e o interpretador. Para reverter, restaure juntos a pasta anterior de plugins e as aprovações, reinicie e sincronize novamente.

## Compatibilidade de temas e extensões

Antes da implantação envie o manifesto completo a `POST /api/themes/check-compatibility` ou `POST /api/plugins/check-compatibility`. A resposta contém versões e recursos. Em caso de `409 extension_incompatible`, corrija os requisitos ou escolha uma versão compatível. Veja exemplos para tema e plugin.

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

Use versões estáveis `x.y.z`. Os operadores aceitos são `=`, `>`, `>=`, `<`, `<=`, `^` e `~`. Todas as condições separadas por espaços devem ser atendidas. Declare apenas os recursos necessários da lista do seu tipo.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

Manifestos antigos sem `requires` e as chaves `mdhapsVersion` e `requires.mdhaps` ainda são aceitos. Ao atualizar, mova a restrição para `requires.cms`, adicione os intervalos testados, aumente a versão do plugin e atualize `approved.json`. Teste a sincronização e o salvamento de um rascunho no ambiente de homologação.
