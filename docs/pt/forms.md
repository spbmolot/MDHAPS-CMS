# Formulários, leads e entrega

## Crie um formulário de consulta

1. Com a permissão `forms:manage`, abra `/forms`. No Studio, publique pelo menos um serviço e um especialista. Escolha o modelo de consulta e mantenha `consultation` para os links automáticos. Em sites sem catálogo, use o modelo de feedback. O endereço fica fixo após salvar.
2. Ordene os campos arrastando ou usando as setas. Faça o telefone depender de um seletor de contato acima dele. Ao escolher e-mail, só esse campo deve aparecer. Atualize as regras dependentes antes de remover uma opção. Confira rótulos, campos obrigatórios e texto de consentimento em cada idioma de destino.
3. Teste todos os caminhos na prévia. Isso não registra visualizações nem cria leads. Ative o recebimento de respostas e salve. Abra o formulário no site público e faça um envio real de teste com dados fictícios. Confira se as respostas ocultas ficaram de fora.

## Anexos e permissões

Um formulário aceita até dois campos de arquivo, cada um com um PDF, JPEG ou PNG de até 5 MiB. O limite por imagem é de 25 megapixels. Os arquivos ficam com os dados do site e são baixados pelo endpoint protegido do lead. A validação não inclui verificação antivírus. Restrinja o acesso aos backups e defina uma política de exclusão.

A equipe com `leads:manage` pode filtrar envios, baixar anexos, atualizar o status, adicionar notas, tentar a entrega novamente e excluir leads. O lead salvo mantém os rótulos enviados, os campos visíveis, o idioma e os detalhes do consentimento mesmo após alterações no formulário.

## Conecte um canal

| Canal | Configurações do servidor |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| E-mail | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID` |
| CRM | `FORM_CRM_URL`, `FORM_CRM_TOKEN` |

Configure `FORM_ADMIN_URL` e apenas os canais desejados no servidor. Reinicie a API e teste com um destinatário de teste autorizado. Confira o histórico de entrega antes de tentar novamente. Se o CRM confirmou uma solicitação e a resposta se perdeu, confira primeiro o identificador do lead. Compare visualizações, progresso nos campos e envios concluídos em [Análise de dados](analytics.md).
