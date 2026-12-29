# Fluxo editorial e modelos de dados

## Defina um tipo de conteúdo

Use `/settings/content-types`. Defina um identificador estável e rótulos legíveis. Configure título, campos obrigatórios, validação e metadados opcionais. Use um objeto para agrupar campos relacionados, uma lista para entradas repetidas e blocos para seções que o editor ordena. Teste um registro com campos opcionais vazios e outro com vários itens aninhados.

Antes de renomear um campo, torná-lo obrigatório ou excluir um tipo, exporte o esquema e examine as dependências. Em integrações, use `GET /api/content-types/{name}/dependencies` e depois uma prévia com `dry_run=true` nas importações ou atualizações compatíveis. Para proteger a alteração, forneça o valor original de `expected_updated_at`. Um novo esquema também pode exigir migração de dados, ajustes nos modelos e regeneração de tipos.

## Edite uma página publicada

1. Localize o registro por tipo, título ou endereço. Abra uma revisão de trabalho para manter a versão pública atual disponível. Aguarde o número da revisão salva antes de fechar a aba.
2. Discuta as alterações no campo ou bloco correspondente. Marque a discussão como resolvida após corrigir o valor. As discussões internas são separadas dos comentários públicos dos leitores. Confira todas as [traduções](translations.md) alteradas nesta revisão.
3. Atribua um revisor com permissão para publicar ou deixe a revisão livre para um editor autorizado. Envie para análise. Os campos passam a ser somente leitura. O revisor pode aprovar ou devolver a revisão com comentários.
4. Publique a versão aprovada ou escolha um horário no fuso do navegador. O agendador processa a versão no próximo ciclo. Mudanças após a aprovação exigem nova revisão. Se o horário de retirada já passou, confira o log e reagende.

## Calendário, conflitos e histórico

Em `/calendar`, encontre o item na fila, mova-o para uma data, confirme o horário e reabra o cartão. Diferencie publicação, revisão agendada e retirada. Um rascunho em andamento e uma versão aprovada têm ações diferentes.

Se outro editor salvar primeiro, compare os valores de base, locais e do servidor. Escolha um valor por campo. Listas e blocos são selecionados por inteiro. Confirme o resultado combinado antes de retomar o salvamento automático. Se o navegador oferecer uma cópia de recuperação, confira a revisão e a conta antes de aplicá-la. Restaure versões anteriores como novos rascunhos e visualize antes de publicar.

## Revisão independente e prévia

Ative a revisão por outra pessoa nas configurações do site. Por padrão ela fica desativada. Salve o rascunho e abra a cópia de trabalho. Quem editou a versão ou suas traduções não pode aprová-la. O revisor precisa de acesso ao conteúdo e de `content:publish`, além de `translations:publish` para traduções. Após alterações solicite nova revisão. A publicação direta não permite ignorar a regra.

Com `settings:manage`, consulte `GET /api/editorial/policy` e envie `PUT /api/editorial/policy` com a `version` atual. Em caso de conflito, consulte a configuração novamente. O exemplo ativa a revisão em todo o site.

```json
{ "enabled": true, "version": 1 }
```

No campo de relação, procure serviços ou artigos pelo título no idioma escolhido. Antes de excluir, confira as páginas, cópias de trabalho, traduções e formulários visíveis para você. As discussões acompanham o bloco por seu identificador permanente. Se o bloco for removido ou o vínculo antigo não puder ser confirmado, a nota ficará no histórico.

Compare a página publicada com o rascunho também na tela de celular. Para conteúdo novo veja a página futura. O tema declara `previewRoutes` em `theme.json`. Use `/[locale]/catalog/[slug]` para o idioma no caminho ou `/services/[slug]?lang=[locale]` como parâmetro. Tipos personalizados precisam de uma página no tema. Encaminhe `preview_token` à API como `draft_token` com `require_preview=true` e desative o cache. Gere novos links de prévia após atualizar.

Para comparar, permita a incorporação das páginas do tema no painel. As publicações diretas já agendadas ficam suspensas durante a revisão independente. Confira o calendário antes de desativá-la.

## Fila editorial

Em `/content/work`, escolha um estado ou mostre apenas as tarefas atribuídas a você. Os dois filtros abrangem todas as tarefas acessíveis. Use os botões abaixo da lista para navegar de 30 em 30 tarefas. Atualize a lista para voltar às mais recentes.

Sem parâmetros, `GET /api/editorial` continua devolvendo até 150 registros. Para paginar, envie `paged=true` e `limit=30`. Se quiser, acrescente `state=review` e `assigned_to_me=true`. Leia `items` e envie `next_cursor` como `cursor` com os mesmos filtros até obter `null`. Use `offset` separadamente.
