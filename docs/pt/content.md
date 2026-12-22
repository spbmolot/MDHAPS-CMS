# Fluxo editorial e modelos de dados

## Defina um tipo de conteúdo

Use `/settings/content-types`. Defina um identificador estável e rótulos legíveis. Configure título, campos obrigatórios, validação e metadados opcionais. Use um objeto para agrupar campos relacionados, uma lista para entradas repetidas e blocos para seções que o editor ordena. Teste um registro com campos opcionais vazios e outro com vários itens aninhados.

Antes de renomear um campo, torná-lo obrigatório ou excluir um tipo, exporte o esquema e examine as dependências. Em integrações, use `GET /api/content-types/{name}/dependencies` e depois uma prévia com `dry_run=true` nas importações ou atualizações compatíveis. Para proteger a alteração, forneça o valor original de `expected_updated_at`. Um novo esquema também pode exigir migração de dados, ajustes nos modelos e regeneração de tipos.

## Edite uma página publicada

1. Localize o registro por tipo, título ou endereço. Abra uma revisão de trabalho para manter a versão pública atual disponível. Aguarde o número da revisão salva antes de fechar a aba.
2. Discuta as alterações no campo ou bloco correspondente. Marque a discussão como resolvida após corrigir o valor. As discussões internas são separadas dos comentários públicos dos leitores. Confira todas as [traduções](translations.md) alteradas nesta revisão.
3. Atribua um revisor com permissão para publicar ou deixe a revisão livre para um editor autorizado. Envie para análise. Os campos passam a ser somente leitura. O revisor pode aprovar ou devolver a revisão com comentários. É possível aprovar o próprio trabalho, então combine uma segunda revisão se necessário.
4. Publique a versão aprovada ou escolha um horário no fuso do navegador. O agendador processa a versão no próximo ciclo. Mudanças após a aprovação exigem nova revisão. Se o horário de retirada já passou, confira o log e reagende.

## Calendário, conflitos e histórico

Em `/calendar`, encontre o item na fila, mova-o para uma data, confirme o horário e reabra o cartão. Diferencie publicação, revisão agendada e retirada. Um rascunho em andamento e uma versão aprovada têm ações diferentes.

Se outro editor salvar primeiro, compare os valores de base, locais e do servidor. Escolha um valor por campo. Listas e blocos são selecionados por inteiro. Confirme o resultado combinado antes de retomar o salvamento automático. Se o navegador oferecer uma cópia de recuperação, confira a revisão e a conta antes de aplicá-la. Restaure versões anteriores como novos rascunhos e visualize antes de publicar.
