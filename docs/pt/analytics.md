# Análise de dados e recomendações editoriais

## Conecte o ClickHouse

A coleta fica desativada enquanto `CLICKHOUSE_HOST` estiver vazio. Com a API local no host e o ClickHouse no Docker, antes de criar o contêiner defina uma senha exclusiva na variável de ambiente `CLICKHOUSE_PASSWORD` do processo do Compose. O ClickHouse exige essa senha ao iniciar. Redis e Meilisearch podem iniciar sem ela. Forneça o segredo pelo ambiente ou por um arquivo `.env` na raiz fora do controle de versão. Inicie o serviço na raiz do projeto.

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

Adicione estas configurações em `core/api/.env`. Substitua a senha de exemplo pela fornecida ao contêiner. A aplicação e o Compose leem arquivos de configuração distintos. Dê a cada site isolado um banco de dados e uma conta próprios. Reinicie a API.

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

A conta precisa de permissões para criar o banco de dados e as tabelas, alterar o esquema, gravar e ler. Ao se conectar, a API prepara `page_views`, `search_queries` e `form_events`. Se a API estiver em outra rede, configure um host acessível pelo processo dela. Restrinja o acesso direto ao ClickHouse.

## Confira a coleta de eventos

1. Abra um artigo publicado em um navegador comum. Procure `POST /api/analytics/collect` e HTTP 204 no painel de rede. Os eventos chegam ao banco em lotes. Uma resposta 204 por si só não confirma a gravação de uma linha.
2. Entre com `analytics:read` e abra Análise de dados após o intervalo de gravação. Confira caminho, idioma e horário no resumo e nos últimos 30 minutos de atividade.
3. Faça uma [busca](search.md) pública por uma frase que você sabe que falta. Só a primeira página de resultados conta. Buscas com acesso a rascunhos ficam de fora. Para conferir o funil, abra um [formulário](forms.md) publicado, coloque o foco em um campo e envie uma solicitação de teste.

## Use as recomendações

O resumo inclui hoje. As recomendações comparam dias UTC completos com o período anterior de igual duração. Abra uma sugestão e examine os dados que a fundamentam antes de alterar o conteúdo. O servidor aplica regras sem consultar um modelo de linguagem. Exibe no máximo uma recomendação por seção e nunca publica alterações automaticamente.

| Indicador                                                                   | O que conferir                                                                                                                 |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Pelo menos dois envios atribuídos a um caminho interno conhecido            | Identifique a última página antes da abertura do formulário. Compare taxa e volume de envios. Confira as vendas separadamente. |
| Queda de pelo menos 25% a partir de 10 ou mais visualizações                | Confira disponibilidade, mudanças de URL, sazonalidade e cobertura da coleta nos dois períodos.                                |
| Pelo menos três buscas sem resultados                                       | Confira o idioma e a integridade do índice. Considere incluir no conteúdo os termos do leitor.                                 |
| Pelo menos cinco visualizações de uma versão em um idioma que exige atenção | Abra a [central de traduções](translations.md) e procure textos ausentes ou alterados.                                         |
| Pelo menos dez visualizações e 90 dias sem alterações                       | Confira datas, preços, contatos e links do artigo.                                                                             |
| O mesmo campo foi o último em pelo menos três tentativas incompletas        | Confira o rótulo, a obrigatoriedade e a entrada no celular. O último campo em foco não explica o abandono.                     |

A emissão de um token conta como abertura do formulário. O primeiro campo em foco ou o envio marca o início. Cada tentativa tem uma janela de 30 minutos. Envios excluídos ou marcados como spam depois permanecem nas estatísticas de eventos. Os números podem diferir da caixa de entrada atual.

As recomendações de conteúdo exigem `content:read`. As traduções também exigem `translations:read` e `versions:read`. O construtor requer `forms:manage`. A correspondência com o catálogo cobre até 500 caminhos populares e 500 pares de caminho e idioma. Para URLs personalizadas, confira as regras em `core/api/app/services/insights.py`.

## Leitura do relatório de formulários

Compare aberturas, inícios de preenchimento, envios e abandonos por formulário, versão e idioma. Uma abertura sem envio após 30 minutos conta como abandono, mesmo que o visitante não tenha selecionado nenhum campo. A data de abertura em UTC determina o período do relatório. Repetir um evento não aumenta os contadores.

O relatório mostra até 30 combinações em ordem de aberturas. Ele sinaliza listas reduzidas, ausência de eventos, idiomas desconhecidos e arquivos antigos que agrupam idiomas. As tentativas sem registro de abertura são contadas separadamente. Um traço substitui a taxa de conversão dos grupos com tentativas em andamento ou dados incompletos. Avalie a conversão com solicitações de visitantes reais.

Uma recomendação semanal abre a tradução correspondente ou o formulário atual no idioma do visitante. O editor seleciona o campo se ele ainda existir e avisa quando a versão mudou. Grupos incompletos não geram recomendações sobre campos.

## Relatório semanal e API

Abra a aba Relatório semanal em `/analytics?tab=weekly`. Em instalações sob `/admin`, adicione esse prefixo. Escolha uma semana e use a impressão para salvar um PDF. A partir de segunda-feira às 01:00 UTC, a API arquiva a semana anterior de segunda a domingo. Após uma falha temporária, tenta novamente em cinco minutos. O retrato fica no banco principal do site. Eventos tardios não alteram relatórios arquivados.

Há até 12 semanas completas disponíveis no prazo de retenção. Sem um retrato salvo, o relatório usa os eventos restantes e o catálogo atual. A interface identifica esses recálculos. Comparar dois períodos de 30 dias exige pelo menos 61 dias incluindo hoje. A cobertura real pode ser menor se a coleta começou recentemente.

As consultas de leitura exigem autenticação. Veja exemplos de caminhos a seguir. Consulte a [referência de rotas](routes.md) para o inventário da API.

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## Eventos ausentes e privacidade

- Se a API retornar `{"enabled": false}`, confira a configuração do processo ativo. Para 503, verifique porta, senha, permissões e logs da API. As tentativas de conexão têm intervalo mínimo de 30 segundos. Durante uma indisponibilidade, use relatórios semanais arquivados.
- Cada buffer em memória comporta até 50.000 eventos. Em caso de excesso, os mais antigos são descartados. Reiniciar pode perder eventos pendentes. Confira a continuidade da coleta antes de concluir que o tráfego caiu.
- O identificador do visitante muda diariamente conforme a data UTC. Uma pessoa pode contar em vários dias e um proxy compartilhado pode agrupar visitantes. Os sinais DNT e GPC são respeitados. Eventos de campo omitem as respostas. Termos de busca e títulos podem conter informações pessoais. Limite o acesso a eles e aos backups.
