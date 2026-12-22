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
