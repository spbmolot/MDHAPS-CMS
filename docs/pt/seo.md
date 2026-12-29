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

Com dados sintéticos de 100.000 registros em dez idiomas, uma análise completa levou 234 segundos. Com consultas ativas, uma alteração apareceu no relatório em 457–548 ms. O teste final com 32 editores concluiu 1.152 solicitações sem erros. O p95 geral foi de 2.932 ms. Use `tests/load/large_catalog.py` e `tests/load/editor_scale.py` apenas com um banco local descartável com o prefixo `mdhaps_scale_`. Essas medições não garantem a latência em produção.

## Repetir o ensaio da versão 1.9

Use uma cópia separada sem arquivos `.env`. São necessários Python 3.12, Node.js 24, pnpm, Docker para o Redis e PostgreSQL com `initdb`, `pg_ctl` e `createdb` no caminho de busca. Libere as portas 65389–65393. Execute os comandos na raiz como usuário comum. Escolha um nome novo para o diretório de resultados.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --profile full --output measurements
python tests/load/scale_gate.py measurements/full.json
```

O ambiente temporário inclui 100.000 conteúdos e 820.000 versões em dez idiomas. Comece com 32 editores e depois passe para 64. Cada grupo faz três ensaios de 30 minutos com leitura do site, envio de formulários e auditoria de SEO em segundo plano. Use `--profile quick` para diagnóstico. O p95 geral do teste anterior não permite comparação direta com os valores por operação.

Com 32 editores, cada ensaio exige p95 de até 1 s para a lista, 1,5 s para salvar e 3 s para publicar. Com 64, meça a latência e o crescimento da fila. Em ambos os casos exigem-se menos de 0,1% de erros, preservação das alterações e solicitações confirmadas, relatório de SEO atualizado e fila vazia ao fim do processamento.

## Processo separado para a fila

Por padrão, a API processa as tarefas de busca e de cache do tema. Para separá-las, execute primeiro em `core/api` o comando `python -m scripts.sync_worker` com `SYNC_EXTERNAL_WORKER=true`, o mesmo banco e as configurações dos canais ativos. Depois ative a opção em todas as instâncias da API e reinicie-as. O SEO permanece na API. Para reverter, desative a opção e reinicie a API antes de parar o processo separado.

O teste interrompe o processo de cache por 30 segundos na metade de cada ensaio. Meça a idade da tarefa mais antiga e o tempo desde a reinicialização até concluir as tarefas acumuladas. A busca e a análise estão desligadas. Antes de cada piloto, combine o tempo de recuperação (RTO) e a perda de dados aceitável (RPO).

## Resultados do ensaio da versão 1.9

A máquina Windows Server 2022 tinha 36 processadores lógicos e 63,8 GiB de RAM. Foram usados PostgreSQL 17.6, Redis 7, Node.js 24.24.0, dois processos de API para edição e um para leitura e SEO. A tabela mostra o pior p95 de cada operação entre os três ensaios, o pico da fila e a recuperação mais demorada.

| Editores | Lista, ms | Salvamento, ms | Publicação, ms | Formulário, ms | HTML, ms | Fila | Recuperação, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

Não houve erros em 236.280 operações. Foram conferidas 97.233 alterações e 1.081 solicitações sem perdas ou duplicatas. Um único cliente carregou HTML em sequência sem recursos do navegador. É preciso otimizar a seleção dos artigos vizinhos e relacionados. Os dados não definem a capacidade máxima.

## Revisão antes do lançamento

Na versão beta 2.0, abra `/launch` como administrador em uma cópia isolada. Verifique a última importação WordPress não cancelada por origem e tipo, mídia, links, traduções, versões de formulários, entregas, aprovações, tema, plugins, fila e verificações manuais. Corrija na seção indicada e repita o teste. Teste os redirecionamentos, envie cada versão ativa do formulário, confirme o recebimento, confira as permissões do cliente e restaure um backup.

Somente um superadministrador pode confirmar uma verificação manual, registrar uma exceção a um aviso aprovada pelo proprietário ou revogar decisões. Guarde os comprovantes separadamente e informe uma referência como `QA-123`. Resolva os bloqueios. Revise as decisões após mudanças. O registro documenta a declaração do operador sem validar o consentimento de forma independente.

Baixe o relatório HTML para o cliente. Ele contém data, versão, estados e quantidades sem links internos, dados das solicitações, registros ou referências. Confira o arquivo antes de enviá-lo. Lançamento, publicação e troca de domínio são ações distintas.

## Quando repetir as verificações de lançamento

Ao mudar o destinatário, faça um envio de teste em cada versão afetada do formulário e confirme o recebimento. Um canal desconectado bloqueia a verificação. Se o endereço de uma página do WordPress ou o tema mudar, teste os redirecionamentos novamente no navegador. Se as funções ou atribuições mudarem, confira o acesso como cliente. Se a confirmação em `/launch` retornar `409`, atualize o relatório e revise os itens afetados.
