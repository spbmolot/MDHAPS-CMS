# Busca e indexação

## Ative a busca por palavras-chave

Com `SEARCH_ENABLED=false`, a API retorna 503 para as buscas. Ela deixa de verificar o serviço, suspende as tarefas de indexação pendentes e não cria novas tarefas. Se a busca estiver ativa e o Meilisearch falhar, o monitoramento informa a falha e as mudanças se acumulam na fila. Inicie o contêiner local na raiz do projeto e confira o estado dele.

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

Para uma API no host, adicione estas configurações a `core/api/.env` e reinicie o processo. O Compose local expõe apenas uma porta de loopback. Em um servidor, configure a autenticação do Meilisearch, forneça a chave `MEILISEARCH_MASTER_KEY` correspondente apenas ao servidor e bloqueie o acesso direto do navegador. Use instâncias de busca separadas para sites distintos.

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

Para conteúdo existente, execute a reindexação completa em `core/api` com o ambiente Python ativo. Use o mesmo banco de dados e as mesmas configurações de busca da API em execução. Antes, confirme os hosts de destino e o espaço livre para índices temporários.

```sh
python scripts/reindex_search.py
```

Para um único tipo, como posts de blog, substitua o comando completo por `python scripts/reindex_search.py --type post`. O sistema cria índices separados e faz a troca após processá-los com sucesso. Evite reindexações simultâneas no mesmo site. Se a fila estiver ocupada, confira nas configurações e deixe a tarefa ativa terminar.

## Confira os resultados

Cada combinação de tipo de conteúdo e idioma tem seu índice. O idioma padrão usa o original. Para resultados públicos em outro idioma, tanto o original quanto a tradução precisam estar publicados. Enquanto a tradução estiver pendente, visitantes ainda podem encontrar o original no idioma padrão. Solicitações sem `locale` usam o idioma padrão ativo. Confirme que esteja configurado.

Para testar, publique um `post` com a palavra garden no título. Ative o inglês e publique a tradução em inglês se esse não for o idioma padrão. Faça as solicitações sem sessão de editor. No Windows, use `curl.exe` nestes exemplos.

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- Compare `hits` com os registros publicados. A API pública confere os resultados com o banco de dados. Uma correspondência desatualizada pode desaparecer até a atualização do índice. Editores com acesso a rascunhos podem ver resultados diferentes.
- Defina `limit` entre 1 e 100 registros e escolha a posição inicial com `offset`. A contagem `total` é estimada. O limite padrão de 1.000 correspondências por índice impede usar a resposta para contar todo o catálogo.
- O campo `processing_time_ms` informa o tempo de processamento da busca. Meça a solicitação HTTP completa para obter a latência percebida. Confira buscas frequentes sem resultados em [Análise de dados](analytics.md).

## Busca híbrida e vetorial

Por padrão, a busca usa palavras-chave. Para comparar com a busca semântica, prepare um laboratório separado com Meilisearch 1.13.3 do Compose e Ollama local. Baixe o modelo na máquina que executa o Ollama.

```sh
ollama pull bge-m3
```

Estas configurações pressupõem Docker Desktop com Ollama no host. Use um endereço acessível pelo Meilisearch. No Linux, pode ser um endereço em uma rede privada de contêineres. Verifique a conexão ao serviço do modelo, reinicie a API e reindexe. Gerar vetores para um acervo grande pode levar bastante tempo.

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

Compare a mesma consulta para um único `content_type` e idioma com vários valores de `semantic_ratio`. Zero usa apenas palavras-chave, um escolhe busca semântica e valores intermediários combinam ambas. Um valor positivo exige um único índice.

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

Para usar uma API de embeddings compatível, defina `SEARCH_SEMANTIC_PROVIDER=openai`, `SEARCH_SEMANTIC_OPENAI_BASE_URL` e opcionalmente `SEARCH_SEMANTIC_OPENAI_API_KEY`. Escolha um modelo disponível no provedor. Defina `SEARCH_SEMANTIC_DIMENSIONS` apenas se souber a dimensão exata. **O provedor recebe o texto dos documentos indexados, incluindo rascunhos, e as consultas de busca.** Confira se pode compartilhar esses dados antes de ativá-lo. Use HTTPS em conexões externas e restrinja o acesso a chaves e backups do serviço de busca.

## Piloto com dois sites

Em `core/api`, em uma máquina isolada com Docker e Python 3.12, crie um ambiente separado. O contêiner acessa pela rede o serviço temporário do modelo. Este exemplo de PowerShell mantém modelos e resultados fora do repositório. Use um arquivo de saída novo por execução. Os dados de controle usam consultas em inglês e russo para dois sites fictícios e um modelo local de CPU, `multilingual-e5-small`. É um experimento separado. Repita a avaliação com seus dados e modelo antes de alterar um site em produção.

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

Com dados próprios, prepare pelo menos dois arquivos conforme os exemplos de [revista](../../core/api/scripts/pilot/corpora/journal.json) e [catálogo de serviços](../../core/api/scripts/pilot/corpora/studio.json). Remova dados pessoais, defina `source` como `pilot`, indique um código exclusivo de site e liste documentos relevantes para cada consulta. Passe os caminhos com `--data`. Compare por site e idioma a proporção de consultas com resultado relevante entre os cinco primeiros (`hit_at_5`) e a latência `p95_ms`. Revise separadamente as consultas sem resposta adequada.

## Solução de problemas

- Para 400, confira idioma ativo, identificador do tipo e ativação da busca semântica. Para 422, confira os intervalos dos parâmetros e envie uma consulta não vazia.
- Para 503, confira endereço e chave do Meilisearch, disponibilidade do modelo e logs da API. Após iniciar o serviço de busca, a API espaça as tentativas de reconexão em pelo menos 30 segundos.
- Sem resultados, confira o status de publicação e a [tradução](translations.md) e depois a sincronização. Reindexe após importar dados antigos. Se demorar demais após mudar de modelo, confira a carga do serviço e os logs das tarefas antes de aumentar `MEILISEARCH_REINDEX_TIMEOUT_SECONDS`.
