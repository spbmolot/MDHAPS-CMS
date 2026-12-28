# Importações e ambiente de testes

## Prepare a exportação

Faça um backup do site e execute `init_db.py` para aplicar a migração `028`. Abra `/transfer` com a permissão `content:write`. Cada envio em UTF-8 aceita no total até 8 MiB, 1.000 registros de origem incluindo os ignorados e 120.000 caracteres por campo. Divida exportações maiores por data ou página da API. A API anterior sem `migration: true` aceita até 2 MiB e 200 registros.

Exporte apenas conteúdo que você possa compartilhar. Remova segredos e dados pessoais antes do envio. O assistente identifica o formato pela estrutura e ignora os registros que reconhece como privados, protegidos por senha ou reservados ao sistema. Evite misturar formatos e usar DTDs ou declarações de entidades em XML. Os novos exemplos estão em `examples/migration/`.

| Origem | O que salvar | Exemplo |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | Em “Ferramentas → Exportar”, selecione posts ou páginas em XML. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | Salve a resposta JSON com `type`, `link`, `title.rendered` e `content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | Use `data.posts` ou `db[0].data.posts`. O HTML tem prioridade. Verifique se faltam cartões após a simplificação de Lexical, Mobiledoc e texto. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | Salve `data` de `node--article` ou `node--page` com `attributes.body` e `path.alias`. Prefira o texto processado. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | Use `data` de `/api/index.php/v1/content/articles` com `attributes.text` ou com `introtext` e `fulltext`. Inclua apenas artigos públicos. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | Use `items` com `content_html` ou `content_text`, `item` com `content:encoded` no RSS ou `entry` com `content` no Atom. Confira os títulos inferidos e os resumos usados quando falta o texto completo. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | Forneça `title` e `body` ou `content`. Use CSV com cabeçalho, um array JSON ou um objeto com `items`. Inclua a antiga `url` se disponível. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## Exportação opcional do WordPress pela linha de comando

Em `core/api`, troque o endereço de exemplo pelo endereço público da raiz do site. São aceitos apenas posts e páginas públicos sem senha via HTTPS na porta 443. Não há suporte a login, proxies ou redirecionamentos.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

Após uma interrupção, repita o comando com `--resume`. Use uma pasta nova se os filtros ou dados mudarem. Selecione `--types posts pages`, um intervalo em UTC como `--after 2024-01-01 --before 2025-01-01` ou um limite como `--limit 500`. Consulte `--help`. Para o conteúdo, selecione um ou mais arquivos `part-*.json` da mesma execução. O assistente os combina em ordem numérica. A seleção completa não pode ultrapassar 8 MiB nem 1.000 registros.

Com `--media`, a ferramenta pode salvar imagens JPEG, PNG, WebP e GIF de `wp-content/uploads` do mesmo site para `img src` e `featured_media`. Cada arquivo pode ter até 8 MiB e 25 MP. Defina `--media-limit` entre 1 e 1.000 URLs. Mantenha `media-map.json` junto de `media/`.

## Revise e importe

1. Confira o HTML limpo, os avisos e os campos obrigatórios. O título e o corpo não podem estar vazios. Scripts, marcações incompatíveis e links inseguros são removidos.
2. Confira a transliteração do cirílico e os endereços reservados. Se houver conflito, escolha um nome livre. O assistente não sobrescreve conteúdo existente.
3. Itens já importados são ignorados mesmo após renomeação. Nas exportações do WordPress via WXR e CLI, o endereço do site e o ID do registro formam uma chave estável quando ambos estão disponíveis. Nos demais casos, a identificação usa a URL absoluta antiga ou, se ela faltar, uma impressão digital do conteúdo. Compare manualmente as versões marcadas como `changed`.
4. Para copiar as imagens associadas, selecione separadamente toda a pasta de exportação e confirme o envio com `media:write:own`. O servidor não acessa URLs remotas. Se você cancelar a importação, os arquivos enviados permanecerão na biblioteca compartilhada.
5. Importe os rascunhos selecionados em lotes de 50. Se o destino mudar, repita a prévia. Com Default, os links por URL para conteúdos selecionados e já importados são ajustados para `/blog/slug` em posts e `/slug` em páginas. Confira os demais links manualmente.
6. Baixe o relatório de URLs em CSV ou JSON. Revise os rascunhos e publique-os separadamente antes de configurar os redirecionamentos. Verifique os temas personalizados e o Studio à parte. O Studio exige `blocks` nas páginas e não tem blog.

Planeje separadamente a transferência de arquivos, usuários, temas, comentários, traduções e configurações. Esses itens não são migrados automaticamente.

## Prepare as alterações selecionadas

Em `/sandbox`, limite a seleção a 1–1.000 registros. Crie uma cópia, edite campos ou blocos, compare os caminhos alterados e visualize. Os serviços conectados do Studio ainda podem exibir dados em tempo real. A cópia cobre o conteúdo selecionado e não serve como backup completo do servidor.

Aprove as alterações, confira os endereços de destino e aplique apenas os itens selecionados com `content:publish`. Os registros publicados são atualizados no site e os rascunhos continuam como rascunhos. Resolva conflitos com a versão atual antes de tentar novamente. Excluir o ambiente de testes não desfaz as alterações aplicadas. Use o [histórico de revisões](content.md) para revertê-las.
