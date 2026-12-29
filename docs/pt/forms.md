# Formulários, leads e entrega

## Crie um formulário de consulta

1. Com a permissão `forms:manage`, abra `/forms`. No Studio, publique pelo menos um serviço e um especialista. Escolha o modelo de consulta e mantenha `consultation` para os links automáticos. Em sites sem catálogo, use o modelo de feedback. O endereço fica fixo após salvar.
2. Ordene os campos arrastando ou usando as setas. Faça o telefone depender de um seletor de contato acima dele. Ao escolher e-mail, só esse campo deve aparecer. Atualize as regras dependentes antes de remover uma opção. Confira rótulos, campos obrigatórios e texto de consentimento em cada idioma de destino.
3. Teste todos os caminhos na prévia. Isso não registra visualizações nem cria leads. Ative o recebimento de respostas e salve. Abra o formulário no site público e faça um envio real de teste com dados fictícios. Confira se as respostas ocultas ficaram de fora.

Leia o aviso do editor antes de retirar o último serviço ou especialista do catálogo público. Se uma lista obrigatória ficar sem opções, o visitante verá uma explicação. Publique um formulário `contact` independente dessas listas para oferecer outra forma de contato. Recarregue a página após publicar novamente os itens.

O Studio mostra o prazo do serviço escolhido. Se ele mudar entre a página do serviço e o formulário, o visitante verá os dois prazos. A solicitação guarda as condições exibidas e os números de versão do serviço escolhido. Clientes próprios devem enviar o valor assinado `offer.token` da opção selecionada em `offers.<key>.current` e, quando disponível, `offer.previous.token` em `offers.<key>.previous`. Substitua `<key>` pela chave do campo. Solicite o formulário novamente após 24 horas.

Para exibir um link, use `link_service=` sem valor ou `link_service=house` para um único serviço. Omita esse parâmetro ao exibir o formulário completo. Temas antigos sem `offers` ainda podem enviar solicitações, mas as condições não serão registradas.

## Anexos e permissões

Um formulário aceita até dois campos de arquivo, cada um com um PDF, JPEG ou PNG de até 5 MiB. O limite por imagem é de 25 megapixels. Os arquivos ficam com os dados do site e são baixados pelo endpoint protegido do lead. A validação não inclui verificação antivírus. Restrinja o acesso aos backups e defina uma política de exclusão.

A equipe com `leads:manage` pode filtrar envios, baixar anexos, atualizar o status, adicionar notas, tentar a entrega novamente e excluir leads. O lead salvo mantém os rótulos enviados, os campos visíveis, o idioma e os detalhes do consentimento mesmo após alterações no formulário.

## Conecte um canal

| Canal    | Configurações do servidor                                                                                                                |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| E-mail   | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Configure `FORM_ADMIN_URL` e apenas os canais desejados no servidor. Reinicie a API e teste com um destinatário de teste autorizado. Confira o histórico de entrega antes de tentar novamente. Se o CRM confirmou uma solicitação e a resposta se perdeu, confira primeiro o identificador do lead. Compare visualizações, progresso nos campos e envios concluídos em [Análise de dados](analytics.md).

## Catálogo e confirmação

Cada consulta devolve até 50 opções. A pesquisa usa o título publicado no idioma do visitante ou o slug. Substitua `version` pela versão do formulário. Para buscar especialistas, use `kind=specialist`. Passe `next_cursor` sem alterações como `cursor` e recomece ao mudar a consulta.

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

Envie `catalog_version=2` e os valores assinados para cada serviço e especialista escolhido. Ao receber `409 offer_changed`, mostre as duas versões de `detail.option.offer`. Envie as duas assinaturas e `offers.<key>.confirmed=true` somente após a aceitação do visitante. Sem comparação, recarregue o formulário. Se o prazo passar de 12 para 16 semanas após o envio, a solicitação manterá as 12 semanas.

## Envio das condições ao CRM

Por padrão, `v1` envia respostas sem anexos. Para `v2`, liste as chaves exatas dos campos do formulário. O evento `lead.created` mantém `id`, `locale` e `form_version`. Apenas as respostas permitidas aparecem em `values` e os nomes, prazos e versões aceitos em `offers`. Uma lista vazia exclui ambos os conteúdos. Arquivos, assinaturas, condições anteriores e notas internas ficam de fora.

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

O destinatário HTTPS deve salvar a solicitação e sua chave exclusiva `Idempotency-Key`, igual a `id`, na mesma transação. Em caso de repetição, deve confirmar o sucesso sem criar outro registro. Ative `FORM_CRM_IDEMPOTENT=true` somente após testar a perda da resposta.

Por padrão, um resultado incerto interrompe a entrega em `reconcile`. Procure no CRM o ID da ficha. Confirme o recebimento se a solicitação existir. Autorize o reenvio apenas se tiver certeza de que ela falta. Em caso de dúvida, deixe a verificação pendente. Mudanças de endereço ou configuração podem impedir o reenvio.
