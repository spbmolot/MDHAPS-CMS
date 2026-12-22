# Perfis de acesso, permissões e sessões

## Escolha o perfil mínimo necessário

Em Usuários → Perfis de acesso, crie um perfil, atribua-o a um usuário de teste e entre por outro perfil do navegador. As mudanças valem na próxima solicitação. Recarregue as abas abertas. Teste ações permitidas e negadas, inclusive o acesso direto a uma URL salva.

| Tarefa | Permissões a revisar |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| Escrever rascunhos próprios e enviar imagens | `content:write:own`, `media:write:own`. Também permitem ler outros rascunhos e a biblioteca de mídia. |
| Moderar comentários | `comments:moderate` |
| Examinar traduções e SEO | `content:read`, `versions:read`, `translations:read` |
| Traduzir e publicar | `translations:write`, `translations:publish`. A publicação do original usa `content:publish`. |
| Criar formulários ou gerenciar leads | `forms:manage` e `leads:manage` são independentes. |

Confira as permissões herdadas ao salvar. Um perfil que permite ler outros rascunhos não isola clientes. Use [sites separados](fleet.md) para isolá-los. Revise perfis personalizados e contas inativas após atualizar.

## Sessões do navegador

O console usa cookies de sessão e o cabeçalho `X-MDHAPS-Session`. Use `apiFetch` no código de administração. Os tokens de acesso e renovação duram por padrão 15 minutos e 7 dias, respectivamente. Os de renovação são trocados a cada uso. Mudar a senha no perfil encerra as demais sessões. Se o login falhar repetidamente, aguarde o fim do limite temporário e confira o Redis e as origens permitidas do navegador.

## Chaves de integração

Em `/settings/api-keys`, crie uma chave de escopo limitado por serviço, defina a validade e guarde o valor retornado em um gerenciador de segredos. Teste uma solicitação permitida e outra restrita com a chave em um site de teste. Revogue as chaves substituídas. Os escopos de integração não abrangem todos os privilégios interativos. Confira `/settings/audit-log` após alterar o acesso. Consulte [API](api.md).
