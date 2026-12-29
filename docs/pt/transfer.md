# Importações e ambiente de testes

**A versão `2.0.0-beta.3` ainda não foi publicada. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

O [MDHAPS 2.0.0-beta.3](releases.md) verifica se você controla o site de origem antes de importar pelo domínio. As imagens permanecem privadas durante a revisão. Instale a mesma versão da API e do painel de administração.

Faça um backup do site e aplique as migrações até a `032` inclusive com `init_db.py`. Abra `/transfer` com a permissão `content:write`. Para importar por domínio, você também precisa de `settings:manage` e do Redis. O armazenamento temporário de imagens de arquivos também exige o Redis.

## Quem pode transferir conteúdo

Transfira o seu site ou atue a pedido do proprietário. Combine com o cliente as origens, o destino, o conteúdo, as imagens e o prazo de retenção. A verificação do domínio comprova o controle técnico. Confira separadamente as autorizações dos autores e as licenças. Respeite as exigências de login, os CAPTCHAs, as restrições de acesso e as proibições de download automático.

Confirme sua autorização somente se puder declarar o seguinte.

> Tenho autorização para transferir o conteúdo e as imagens selecionados e tratar os dados pessoais contidos nesses materiais. Verifiquei os termos de uso da origem e o escopo do serviço.

A migração é executada na sua instalação do MDHAPS. Guarde as exportações e os relatórios fora do Git e de diretórios públicos. Exclua senhas, chaves, dados de pagamento, listas de clientes e dados pessoais desnecessários. Confira também as legendas e os metadados das fotos. Restrinja o acesso aos responsáveis pela migração. Apague as cópias quando não forem mais necessárias.

## Importação por domínio

Digite `example.org` ou o endereço completo da instalação, como `https://example.org/blog`. Confirme sua autorização e escolha um método de verificação. Copie os valores exatos do assistente. Na tabela, `<base>` representa o endereço da instalação, `<host>` o nome do host e `<token>` o código recebido. Você tem 15 minutos e cinco tentativas. Aguarde a atualização do DNS ou do cache do site antes de tentar novamente.

| Método | Ação no site de origem |
| --- | --- |
| `dns` | Crie um registro TXT em `_mdhaps.<host>` com o valor `mdhaps-site-verification=<token>`. |
| `file` | Coloque em `<base>/.well-known/` um arquivo de texto com o nome e o conteúdo exatos indicados pelo assistente. |
| `meta` | Insira `<meta name="mdhaps-site-verification" content="<token>">` no `<head>` da página inicial da instalação. |
| `wordpress` | Baixe `mdhaps-ownership.php` pelo assistente, coloque o arquivo em `wp-content/plugins/` e ative o plugin. Digite o código em Configurações → MDHAPS. Verifique `<base>/wp-json/mdhaps/v1/ownership`. |
| `api` | Retorne `{"proof":"<token>"}` em `<base>/.well-known/mdhaps-verification.json`. |

Inicie a verificação. Até a confirmação, o assistente solicita apenas a prova de controle. Peça um novo código se o anterior expirar. Não compartilhe senhas, chaves de API ou acesso ao DNS. Publique apenas o código solicitado por você para essa instalação.

Sirva o arquivo como `text/plain` e a resposta da API como `application/json`. No MDHAPS Ownership, cole apenas o código e clique em `Publish for 15 minutes`. Para revogá-lo, clique em `Revoke` ou desative o plugin. Inicie a análise em até 15 minutos após receber o código. O assistente verifica o código novamente antes do download. O feed inteiro deve respeitar o limite de 8 MiB e 1.000 entradas, mesmo que você selecione menos.

Após a verificação, confira a origem detectada. Escolha um limite de 1 a 1.000 posts e páginas públicos do WordPress ou um único feed público RSS, Atom ou JSON Feed. Informe o caminho do feed dentro da instalação a partir da raiz do domínio, como `/blog/feed/`, sem parâmetros ou fragmentos. O download automático de imagens está disponível apenas para WordPress. Se a detecção falhar, confira o caminho ou envie manualmente uma exportação autorizada. Aguarde o fim da verificação dos materiais, remova a prova e desative o plugin temporário.

No assistente do WordPress, `wp_type` permite escolher posts (`posts`), páginas (`pages`) ou ambos (`both`, padrão). Neste último caso eles se alternam até o limite total. Confira em `wp_counts` (`total`, `included`, `skipped`, `remaining`) o total declarado, os itens incluídos, ignorados e restantes de cada tipo. Para o restante, escolha um tipo ou exporte por período no terminal. Omita a opção para feeds.

O assistente usa HTTPS público na porta 443, valida os endereços, bloqueia redes internas, logins e redirecionamentos e respeita `robots.txt`. A varredura permite uma solicitação por segundo por host, até 240 solicitações em cinco minutos. Reduza a seleção se atingir o limite. Se o site proibir downloads, solicite uma exportação ao proprietário.

## Transferir um site WordPress grande em lotes

Na área de importação, escolha WordPress em lotes. Confirme o acesso à instalação correta, incluindo o caminho. Escolha artigos, páginas ou ambos. As imagens exigem a permissão `media:write:own`. Comece pelo inventário. O assistente lê até 100.000 itens públicos em lotes de 1 a 50 sem criar rascunhos.

Confira a lista e confirme a criação dos rascunhos em separado. Só nessa etapa as imagens entram na biblioteca. Os arquivos podem ter endereços públicos antes da publicação. O sistema salva as alterações e a posição de leitura de cada lote juntas. Você pode fechar a aba.

Cada verificação permite 240 solicitações, incluindo a confirmação do acesso e das regras do site. Verifique o mesmo endereço novamente após 15 minutos ou ao atingir a cota. Um novo código substitui a sessão anterior. Após uma falha de conexão ou uma reinicialização, abra a tarefa e continue do último lote salvo. Se a lista de origem mudou, refaça a comparação.

Após uma pausa, o assistente seleciona o último método de verificação registrado no histórico da tarefa e emite um novo código. O proprietário do site de origem publica o código e pode revogá-lo. O link para as configurações do plugin do WordPress não envia o código. Clique no botão de verificação. Após a confirmação, o assistente retoma o inventário ou a comparação. A criação de rascunhos ainda exige uma confirmação separada.

Antes do lançamento, compare o original, a última importação e o rascunho atual. As alterações da equipe editorial são preservadas. Confira conflitos, itens ausentes e arquivos indisponíveis. O cancelamento mantém os arquivos e diferencia os rascunhos intactos dos editados. O proprietário deve aprovar a publicação e a troca de domínio separadamente.

Baixe o registro de conteúdos, links e imagens `report.csv`, o mapa de endereços `redirects.csv` e o resumo dos lotes `summary.json`. Confira ciclos, cadeias e destinos ausentes. O mapa indica possíveis erros 404. Para conferir as respostas HTTP após publicar, salve o mapa com o nome indicado, substitua o endereço de exemplo pelo do seu site e execute o comando a seguir em `core/api`.

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

O comando verifica até 500 linhas por execução e faz no máximo uma solicitação por segundo sem seguir redirecionamentos. Para o próximo lote, mude `--offset` e o nome do arquivo de saída. Reverter a migração `030` exclui o registro e os pontos de retomada. Faça um backup antes.

## Cópias temporárias

O Redis mantém um espaço privado por conta durante 30 minutos a partir da verificação do domínio ou da criação do espaço para enviar arquivos. Um novo espaço substitui o anterior. O cancelamento ou o fim do prazo apaga a cópia temporária. Os rascunhos e arquivos já incorporados permanecem. Restrinja o acesso ao Redis no seu servidor. Instantâneos e backups podem reter os dados por mais tempo. Defina também o prazo de retenção deles.

O espaço privado comporta até 100 imagens com um total de 32 MiB, cada uma de até 8 MiB e 25 MP. O assistente aceita arquivos JPEG, PNG, WebP e GIF sem animação e remove os metadados.

O registro de auditoria inclui o método, o host, o identificador da operação, os eventos e os contadores. Exclui os códigos de verificação e os textos dos artigos. Restrinja o acesso ao registro e aos do proxy.

## Prepare a exportação

Para um arquivo local, confirme seus direitos antes da prévia. A API exige `rights: true` em `/api/transfer/preview` e `/api/transfer/apply`, mesmo para clientes antigos. Envie `confirm: true` apenas ao salvar a seleção revisada. Veja exemplos em `examples/migration/README.md`.

Cada envio em UTF-8 aceita no total até 8 MiB, 1.000 registros de origem incluindo os ignorados e 120.000 caracteres por campo. Divida exportações maiores por data ou página da API. A API anterior sem `migration: true` aceita até 2 MiB e 200 registros.

Os instaladores do servidor limitam o corpo da requisição a 12 MiB no Nginx e no IIS. Ao enviar arquivos locais, as sequências de escape de aspas e quebras de linha em JSON aumentam o tamanho da requisição. Se o servidor a recusar por causa do tamanho, divida a exportação em partes menores mesmo que o arquivo não ultrapasse 8 MiB.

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
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

Cada execução, mesmo com `--resume`, exige `--confirm-rights` e `--verify`. Escolha um dos cinco métodos acima. Coloque o novo código no local indicado e pressione Enter em até 15 minutos. Remova o código após a exportação. Salve os dados em uma pasta privada fora do Git e da raiz do site. Durante uma exportação longa, a ferramenta verifica o código e o `robots.txt` a cada cinco minutos. Se o processo durar mais de 15 minutos, escolha um método que mantenha o código disponível, como um arquivo.

Após uma interrupção, repita o comando com `--resume`. Use uma pasta nova se os filtros ou dados mudarem. Selecione `--types posts pages`, um intervalo em UTC como `--after 2024-01-01 --before 2025-01-01` ou um limite como `--limit 500`. Consulte `--help`. Para o conteúdo, selecione um ou mais arquivos `part-*.json` da mesma execução. O assistente os combina em ordem numérica. A seleção completa não pode ultrapassar 8 MiB nem 1.000 registros.

Com `--media`, a ferramenta pode salvar imagens JPEG, PNG, WebP e GIF de `wp-content/uploads` do mesmo site para `img src` e `featured_media`. Cada arquivo pode ter até 8 MiB e 25 MP. Defina `--media-limit` entre 1 e 1.000 URLs. Mantenha `media-map.json` junto de `media/`.

## Revise e importe

1. Confira o HTML limpo, os avisos e os campos obrigatórios. O título e o corpo não podem estar vazios. Scripts, marcações incompatíveis e links inseguros são removidos.
2. Confira a transliteração do cirílico e os endereços reservados. Se houver conflito, escolha um nome livre. O assistente não sobrescreve conteúdo existente.
3. Itens já importados são ignorados mesmo após renomeação. Nas exportações do WordPress via WXR e CLI, o endereço do site e o ID do registro formam uma chave estável quando ambos estão disponíveis. Nos demais casos, a identificação usa a URL absoluta antiga ou, se ela faltar, uma impressão digital do conteúdo. Compare manualmente as versões marcadas como `changed`.
4. Para as imagens, é preciso ter `media:write:own`. Na importação de arquivos, selecione toda a pasta exportada em separado. Confira as imagens associadas antes de confirmar a criação dos rascunhos. Qualquer pessoa com a URL pode acessar as imagens adicionadas à biblioteca, mesmo quando o texto ainda é um rascunho.
5. Importe os rascunhos selecionados em lotes de 50. Se o destino mudar, repita a prévia. Com Default, os links por URL para conteúdos selecionados e já importados são ajustados para `/blog/slug` em posts e `/slug` em páginas. Confira os demais links manualmente.
6. Baixe o relatório de URLs em CSV ou JSON. Revise os rascunhos e publique-os separadamente antes de configurar os redirecionamentos. Verifique os temas personalizados e o Studio à parte. O Studio exige `blocks` nas páginas e não tem blog.

Planeje separadamente a migração de outros arquivos, contas, temas, plugins, comentários, vínculos entre traduções e configurações.

## Revogação da autorização e reclamações dos titulares de direitos

Se você é titular dos direitos, entre em contato em particular com o responsável pelo site de destino. Informe as URLs do original e da cópia, o conteúdo em questão, seus direitos, a medida solicitada e um canal seguro para resposta. Evite expor documentos pessoais ou senhas em discussões públicas.

Como responsável, publique um canal de contato. Interrompa a migração, apague a cópia temporária, peça ao administrador de origem que remova o código e revogue o acesso se necessário. Restrinja o acesso às páginas, imagens e cópias em cache afetadas durante a análise. Confira a autorização, as licenças e os registros pertinentes. Documente a decisão, corrija ou remova as cópias afetadas e responda em particular. Apenas remover o código não desfaz a importação.

## Prepare as alterações selecionadas

Em `/sandbox`, limite a seleção a 1–1.000 registros. Crie uma cópia, edite campos ou blocos, compare os caminhos alterados e visualize. Os serviços conectados do Studio ainda podem exibir dados em tempo real. A cópia cobre o conteúdo selecionado e não serve como backup completo do servidor.

Aprove as alterações, confira os endereços de destino e aplique apenas os itens selecionados com `content:publish`. Os registros publicados são atualizados no site e os rascunhos continuam como rascunhos. Resolva conflitos com a versão atual antes de tentar novamente. Excluir o ambiente de testes não desfaz as alterações aplicadas. Use o [histórico de revisões](content.md) para revertê-las.
