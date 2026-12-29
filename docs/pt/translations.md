# Central de traduções

## Configure os idiomas

Ative os idiomas e escolha o padrão em `/settings/locales`. A interface oferece inglês, russo, árabe, alemão, espanhol, francês, hindi, japonês, português e chinês. O idioma da interface é independente do idioma do conteúdo. O idioma solicitado pode não ter conteúdo publicado. Revise a navegação, os formulários e os metadados em cada idioma público.

## Uma mudança de 12 para 16 semanas

1. Publique um serviço com prazo de 12 semanas e prepare duas traduções. Salve o original novamente com 16 semanas. Abra `/translations`, filtre por tipo ou título e selecione as traduções desatualizadas.
2. Abra uma célula. Compare o original anterior, o novo e o valor traduzido. Corrija o texto e os valores repetidos nos blocos. Confirme a tradução em relação ao original atual e envie ou publique conforme suas permissões.
3. Volte ao mesmo filtro. O segundo idioma deve continuar pendente. Repita o processo nesse idioma e confira a página pública e o [relatório de SEO](seo.md).

Quando `minimum_weeks` passa de 12 para 16, o Studio atualiza o rótulo automaticamente. Confira as descrições que ainda mencionam o prazo antigo. O exemplo acima pressupõe que ambas as traduções o mencionem. Alterar apenas um campo compartilhado não exige refazer todas as traduções.

Ao abrir uma nova tradução, o editor carrega o esquema e o conteúdo em paralelo. Se uma das solicitações falhar, tente carregar os dados novamente. O editor aguarda as duas respostas para evitar que apareça um campo vazio.

## Como ler a matriz

| Estado      | O que fazer                                                                   |
| ----------- | ----------------------------------------------------------------------------- |
| `missing`   | Crie uma tradução para o idioma de destino.                                   |
| `unknown`   | O histórico do original está incompleto. Compare o texto inteiro manualmente. |
| `stale`     | Confira as diferenças salvas e atualize a tradução.                           |
| `draft`     | Conclua a edição antes de solicitar revisão.                                  |
| `review`    | Peça uma decisão ao revisor responsável.                                      |
| `published` | Confirme a URL pública e o original atual.                                    |

A matriz conta células de idioma. Cada página de resultados contém originais distintos. Em edições simultâneas, reabra a tradução mais recente e concilie as diferenças antes de salvar. O servidor usa a identidade e a versão da revisão para distinguir uma tradução substituída de uma edição. A primeira solicitação após reiniciar cria um índice de estados na memória.

Para comparar traduções no PostgreSQL, aplique todas as migrações pendentes até a `032`, inclusive. A matriz ignora os estilos de bloco em `_design` e os campos de primeiro nível com `shared: true`. O histórico mantém todas as alterações. Se a tradução ainda tiver um número antigo, corrija-o ou confirme a diferença. Na API, envie `confirm_numbers` com o valor atual de `expected_source_version`.

O percentual mede o preenchimento dos campos de texto traduzíveis, inclusive os aninhados. Campos compartilhados e mídia ficam de fora. Textos vazios e cópias inalteradas do original em rascunhos não contam. É possível aprovar um texto idêntico ao publicar. Você pode omitir campos, mas os valores enviados devem corresponder ao tipo indicado. Revise dados antigos se houver divergências.

Em `core/api`, execute `python -m scripts.translation_quality` para verificar sem gravar. Após fazer uma cópia, execute `python -m scripts.translation_quality --apply` para recalcular os percentuais salvos sem alterar o texto.

A verificação procura algarismos junto à palavra que indica semanas. Confira manualmente os prazos escritos por extenso. Se o número anterior corresponder a outro serviço, confirme a diferença após a revisão.

## Verificar páginas existentes

Execute o primeiro comando a partir de `core/api`. Não grava dados. Verifique o relatório e a cópia de segurança. Suspenda a edição enquanto executa o segundo comando. Este acrescenta identificadores aos registos atuais e às correspondências inequívocas nas traduções. Os textos e o histórico são preservados.

```sh
python -m scripts.block_identity
python -m scripts.block_identity --apply
```

Reveja `unresolved` no editor. Corrija os registos em `invalid`. Se houver `conflicts`, repita a verificação. Os primeiros 50 casos aparecem em `examples`. Uma nova execução mantém os identificadores atribuídos.

Se duas citações não puderem ser associadas automaticamente, compare-as com o original no editor de traduções e indique a origem de cada uma. Se o original ainda não tiver identificadores, guarde-o com permissões de edição ou peça ao administrador que prepare as páginas antigas. Antes de publicar, verifique a vista móvel e a opção de anular.

## Revisão de números

Se o prazo passar de 12 para 16 semanas, confira cada campo sinalizado em cada idioma afetado. A verificação também reconhece ١٢, １２ e १२. Corrija a tradução ou confirme cada diferença intencional separadamente. Repita a revisão depois de editar.

Em `submit`, a resposta `422` com o código `review_numbers` lista todos os campos afetados em `detail.checks`. Reenvie a mesma revisão com os valores conferidos de `numbers[].id` em `number_confirmations`. A opção geral `confirm_numbers` vale apenas para a atualização direta de uma tradução individual. Ao receber `number_review_expired`, cancele a publicação agendada, se houver, reabra a revisão e envie-a novamente para aprovação.
