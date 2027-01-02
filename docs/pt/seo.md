# Auditoria de SEO e mapa de dependências

## Localize e corrija um problema

Abra `/audit` com `content:read`, `versions:read` e `translations:read` em uma sessão de usuário. A análise inicial continua após a saída. O relatório concluído continua disponível durante a próxima análise. Aguarde o estado pronto para decidir se é seguro excluir uma página.

1. Escolha o idioma e busque por título ou endereço. Inclua rascunhos ao investigar links para registros ainda não publicados. Examine separadamente links, metadados, títulos e idiomas ausentes ou desatualizados. A contagem de problemas pode superar o número de páginas.
2. Abra a origem, corrija o original ou a tradução, salve e volte. Alterar o endereço ou a visibilidade pode exigir a revisão de outras páginas que apontam para esta. Adicionar um destino ausente pode corrigir links existentes.
3. Em `/dependencies`, confira referências de entrada e saída e páginas afetadas indiretamente. Revise as versões privadas com um editor autorizado. Redirecione os links das páginas dependentes antes da exclusão e verifique o resultado.

## API em segundo plano

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

A primeira resposta com status `202` informa o progresso. Consulte em intervalos crescentes até receber `ready` ou `failed`. Obtenha o relatório quando `generation` mudar. Em caso de falha, confira o log do servidor e envie `refresh=true` uma única vez para repetir a análise completa. Consultas com atualização podem reiniciar tarefas custosas repetidamente.

## Capacidade e limites

Após o primeiro relatório, cada processo da API consulta o log de transações a cada cinco segundos. Alterações nos idiomas, domínio do site, tema, esquema, formulários ou mídia e lotes muito grandes podem gerar uma análise completa. Cada processo tem um cache local reconstruído ao reiniciar. A auditoria examina o conteúdo armazenado. Valide separadamente os códigos HTTP reais, as URLs canônicas e os links externos.

Ao reabrir `/launch`, a API recalcula os totais de traduções dos conteúdos alterados. A auditoria de SEO em segundo plano atualiza os grupos de títulos e links afetados. Cada processo mantém seu próprio cache. A API verifica as permissões a cada solicitação.

Com dados sintéticos de 100.000 registros em dez idiomas, uma análise completa levou 234 segundos. Com consultas ativas, uma alteração apareceu no relatório em 457–548 ms. O teste final com 32 editores concluiu 1.152 solicitações sem erros. O p95 geral foi de 2.932 ms. Use `tests/load/large_catalog.py` e `tests/load/editor_scale.py` apenas com um banco local descartável com o prefixo `mdhaps_scale_`. Essas medições não garantem a latência em produção.

## Testar carga mista na versão 2.0.0-rc.1

Use uma cópia separada sem arquivos `.env`. São necessários Python 3.12, Node.js 24, pnpm, Docker para o Redis e PostgreSQL com `initdb`, `pg_ctl` e `createdb` no caminho de busca. Execute os comandos na raiz como usuário comum. Escolha um nome novo para o diretório de resultados.

Para `--mixed`, libere as portas consecutivas de `127.0.0.1` indicadas na tabela. A variável `MDHAPS_SCALE_BASE_PORT` define a porta inicial `base` (65389 por padrão). No Windows, `--mixed --render-workers 2` requer oito portas, por isso a porta inicial deve estar no intervalo 1024–65528. Nos outros modos, o intervalo é 1024–65529.

| `--render-workers` | Portas (`base=65389`) | Portas (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (padrão) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

Se as portas padrão estiverem ocupadas, defina `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422` antes da compilação e mantenha as variáveis no mesmo ambiente até o fim do teste. A API usa a primeira porta após a porta base e o site usa a seguinte.

O ambiente inicia instâncias separadas do Meilisearch 1.13.3 e do ClickHouse 24.8 no Docker. Para executar o Meilisearch localmente, acrescente a `scale_run.py` a opção `--meili-binary` com o caminho absoluto de um executável confiável da versão 1.13.3.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

Use `--require-mixed` para verificar a versão. São necessários os dois temas, a pesquisa, a análise de tráfego, duas medições da verificação prévia ao lançamento e o resultado `no_blockers_found` em `preflight-2.0.0.json`. O ambiente de teste regista o esquema de `examples/page-builder/content-types.json` antes de criar a página do Studio.

Compare o número de carregamentos de página bem-sucedidos, requisições a `/api/analytics/collect`, respostas `204` e linhas no ClickHouse. O relatório distingue falhas de entrega (`view delivery`) de divergências no banco de dados (`analytics reconciliation`). Investigue os dois casos.

O campo `visitor_keepalive_s` do relatório indica o limite de inatividade no teste de carga. O cliente HTTP compartilhado pelos visitantes deixa de reutilizar uma conexão após 2 s de inatividade, antes que o servidor da API a encerre aos 5 s. O tempo de espera continua em 30 s e o pool mantém o limite de 100 conexões, das quais até 20 podem estar ociosas. Os critérios de avaliação permanecem os mesmos. O teste não repete as solicitações `POST` e contabiliza todas as tentativas e visualizações de página não entregues.

Em cada série mista completa, cada editor deve salvar o conteúdo pelo menos 200 vezes. Cada leitor envia uma de cada quatro requisições ao Studio. Cada visualização simulada tem seu próprio identificador. A comparação com o ClickHouse revela omissões e duplicatas mesmo quando os totais coincidem. Por fim, o teste abre um artigo publicado em cada um dos dez idiomas. Para repetir a verificação, guarde `preflight-2.0.0.json` e `public-read.json` na mesma pasta que `full.json`.

Guarde os três arquivos juntos e sem alterações. O campo `evidence_sha256` em `full.json` vincula as medições a uma única execução. A verificação `--require-mixed` rejeita conjuntos antigos incompletos e arquivos de execuções diferentes. Compare `recovered_s` da fila do site com `search_recovered_s` da fila de busca. Ambos medem o tempo necessário para processar as tarefas pendentes na reinicialização. `mode_polls` conta as respostas de status por modo de auditoria de SEO.

O ambiente contém 100.000 publicações, 820.000 traduções em dez idiomas e uma página adicional do Studio com blocos. Primeiro trabalham 32 editores, depois 64. Cada grupo realiza três ensaios de 30 minutos com 1, 10 e 50 leitores simultâneos, respectivamente. Busca, análise, envio de formulários e auditoria de SEO em segundo plano funcionam em paralelo. Use `--profile quick` para diagnóstico.

Em cada ensaio, o p95 deve ficar em até 1 s para listar e salvar, 3 s para publicar e 1,5 s para carregar o HTML de cada tema, pesquisar e enviar formulários. A taxa de erros deve ser inferior a 0,1% por tipo de operação. Confira os contadores do ClickHouse e os índices de busca. Todas as alterações e solicitações confirmadas devem ser preservadas, o relatório de SEO deve estar atualizado e as filas devem ficar vazias após o processamento.

Inicie o teste com três processos da API. Dois atendem os editores e o terceiro cuida das demais solicitações. Para comparar os resultados, repita o teste com dois processos adicionais do Uvicorn. No nosso ambiente de testes com Windows, dois processos que compartilhavam uma porta deixaram de aceitar novas conexões. Por isso, nesse modo no Windows, cada tema tem seu próprio processo e sua própria porta. No Linux, os dois processos continuam compartilhando uma porta.

Somente as solicitações do servidor Next.js usam o endereço alternativo da API via `MDHAPS_API_URL`. As solicitações do navegador e da API pública, os formulários, a busca, a análise de dados, o SEO e o processo em segundo plano mantêm a configuração habitual. Reserve até dez conexões com o PostgreSQL por processo adicional. Compare `render_listener_workers`, `render_workers` e `api_processes` nos relatórios. Por padrão, os instaladores iniciam um único processo do Uvicorn.

Antes do lançamento, o GitHub executa o teste de carga mista com `--render-workers 2`. Os limites de desempenho são os mesmos para as duas configurações.

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## Processo separado para a fila

Por padrão, a API processa as tarefas de busca e de cache do tema. Para separá-las, execute primeiro em `core/api` o comando `python -m scripts.sync_worker` com `SYNC_EXTERNAL_WORKER=true`, o mesmo banco e as configurações dos canais ativos. Depois ative a opção em todas as instâncias da API e reinicie-as. O SEO permanece na API. Para reverter, desative a opção e reinicie a API antes de parar o processo separado.

O teste interrompe o processo de cache por 30 segundos na metade de cada ensaio. Meça a idade da tarefa mais antiga e o tempo desde a reinicialização até concluir as tarefas acumuladas. Antes de cada piloto, combine o tempo de recuperação (RTO) e a perda de dados aceitável (RPO).

## Resultados do ensaio da versão 1.9

A máquina Windows Server 2022 tinha 36 processadores lógicos e 63,8 GiB de RAM. Foram usados PostgreSQL 17.6, Redis 7, Node.js 24.24.0, dois processos de API para edição e um para leitura e SEO. A tabela mostra o pior p95 de cada operação entre os três ensaios, o pico da fila e a recuperação mais demorada.

| Editores | Lista, ms | Salvamento, ms | Publicação, ms | Formulário, ms | HTML, ms | Fila | Recuperação, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

Não houve erros em 236.280 operações. Foram conferidas 97.233 alterações e 1.081 solicitações sem perdas ou duplicatas. Um único cliente carregou HTML em sequência sem recursos do navegador. É preciso otimizar a seleção dos artigos vizinhos e relacionados. Os dados não definem a capacidade máxima.

## Revisão antes do lançamento

Na versão candidata 2.0, abra `/launch` como administrador em uma cópia isolada. Verifique a última importação WordPress não cancelada por origem e tipo, mídia, links, traduções, versões de formulários, entregas, aprovações, tema, plugins, fila e verificações manuais. Corrija na seção indicada e repita o teste. Teste os redirecionamentos, envie cada versão ativa do formulário, confirme o recebimento, confira as permissões do cliente e restaure um backup.

Somente um superadministrador pode confirmar uma verificação manual, registrar uma exceção a um aviso aprovada pelo proprietário ou revogar decisões. Guarde os comprovantes separadamente e informe uma referência como `QA-123`. Resolva os bloqueios. Revise as decisões após mudanças. O registro documenta a declaração do operador sem validar o consentimento de forma independente.

Baixe o relatório HTML para o cliente. Ele contém data, versão, estados e quantidades sem links internos, dados das solicitações, registros ou referências. Confira o arquivo antes de enviá-lo. Lançamento, publicação e troca de domínio são ações distintas.

Por padrão, `POST /api/launch/decisions` salva a decisão e retorna `204` sem corpo de resposta. Adicione `?include_report=true` para receber o relatório atualizado imediatamente com o código `200`. Se o servidor retornar `409`, reabra o relatório e confira o estado atual do item antes de decidir.

## Quando repetir as verificações de lançamento

Ao mudar o destinatário, faça um envio de teste em cada versão afetada do formulário e confirme o recebimento. Um canal desconectado bloqueia a verificação. Se o endereço de uma página do WordPress ou o tema mudar, teste os redirecionamentos novamente no navegador. Se as funções ou atribuições mudarem, confira o acesso como cliente. Se a confirmação em `/launch` retornar `409`, atualize o relatório e revise os itens afetados.
