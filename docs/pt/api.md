# API e integrações

## Leia a primeira página

Inicie a API e publique um post pelo painel de administração. Estes exemplos de terminal usam Bash, curl e a porta de desenvolvimento local. Em um site implantado, use a origem HTTPS pública. Consulte verbos, caminhos e parâmetros de consulta na [referência HTTP](routes.md). Em desenvolvimento, abra `/docs` para ver os modelos de solicitação e resposta.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Leia `items` e avance com `page` até `pages`. Use o `slug` do item em `GET /api/content/{content_type}/{slug}`. O tipo de conteúdo determina a estrutura de `fields`. Consultas públicas retornam material publicado. Uma lista vazia pode indicar que só há rascunhos. Para uma listagem localizada, passe `locale=ru` após ativar esse idioma.

Em `GET /api/content/{content_type}/{slug}`, `published_locales` lista os idiomas ativos com traduções publicadas. Não use esse campo como referência para rascunhos. Para `hreflang`, inclua o idioma principal e confira a disponibilidade de cada página.

Para `post` e `page`, adicione `?include_translation=ru` ao endereço do conteúdo para obter o original e uma tradução em uma única solicitação. O objeto `published_translation` contém `fields` e `meta` somente para uma tradução publicada em um idioma ativo. Os campos originais são preservados. O objeto é omitido se a tradução não existir, ainda não tiver sido publicada ou se a solicitação usar `draft_token`.

## Escolha as credenciais

- Para um serviço, um administrador com `api_keys:manage` cria uma chave em Configurações → Chaves de API. Copie o segredo uma única vez para o cofre do servidor, defina a validade e conceda apenas as [permissões](roles.md) necessárias. Envie `X-API-Key` ou `Authorization: Bearer`. Uma chave de máquina não pode gerenciar usuários nem emitir outras chaves.
- Para integrar um usuário, envie e-mail e senha em JSON para `POST /api/auth/login` via HTTPS. Envie o token de acesso como Bearer. Ao expirar, use `POST /api/auth/refresh` com `refresh_token` uma única vez, substitua os dois tokens juntos e execute as renovações simultâneas em série. Encerre a sessão com `POST /api/auth/logout`.
- O painel de administração usa `apiFetch` de `core/admin/lib/api.ts`, cookies de sessão, Redis e `X-MDHAPS-Session`. Defina `ADMIN_ORIGINS` conforme a [configuração](configuration.md). Nunca inclua chaves de serviço no código do navegador nem em variáveis de ambiente públicas.

## Salvar as preferências do perfil

Consulte `profile_key` e as preferências atuais com `GET /api/auth/session/appearance`. Para `PATCH /api/auth/session/appearance`, a chave, uma sessão válida do navegador, uma origem autorizada e o cabeçalho `X-MDHAPS-Session: 1` continuam obrigatórios. Se a conta tiver mudado, a API retorna `409`.

O formato das solicitações comuns permanece o mesmo. Para uma atualização condicional, inclua no objeto `expected` os valores anteriores de todos os campos que vai alterar, sem incluir outros (`accent_color`, `theme`, `locale`). Cada preferência aceita `null`. Se mudar apenas o tema de `light` para `dark`, defina `expected` como `{"theme":"light"}`.

A API verifica e grava os valores em uma operação atômica. Se algum valor divergir, retorna `412` sem alterar nenhum campo. Atualize a API antes das interfaces para permitir novas tentativas condicionais.

## Escreva um rascunho sem sobrescrever alterações

Use um site de teste com o esquema padrão `post`. Carregue uma chave com `content:read` e `content:write` em `MDHAPS_API_KEY`. Escolha um endereço exclusivo. Execute a solicitação de criação uma única vez.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Leia `version`. Use o valor como `expected_version` no corpo JSON de `PUT /api/content/post/integration-demo`. Substitua a versão de exemplo pelo valor lido.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. Em caso de `409`, preserve as alterações locais, obtenha o conteúdo atual e resolva o conflito antes de reenviar. Para `422`, confira campos obrigatórios, restrições do esquema e validação de plugins. Para `401` ou `403`, confira a validade das credenciais e as permissões.
3. Publicar exige `content:publish`. Para `POST /api/content/post/integration-demo/publish`, passe `expected_version` na string de consulta. Se houver exigência de aprovações, use o fluxo editorial do painel de administração. Confira o resultado público sem credenciais.

## GraphQL e TypeScript

O esquema GraphQL somente leitura acompanha os tipos de conteúdo ativos. Use o campo singular com `slug` para um registro ou `postList` para uma coleção. Confira o array `errors` mesmo com HTTP 200. A gravação usa REST. A introspecção é desativada em produção.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

Em um projeto TypeScript do espaço de trabalho com `@mdhaps/sdk`, a URL base inclui `/api`. Crie um cliente por sessão de usuário para isolar as credenciais.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Gere os tipos de campo a partir da raiz após definir `MDHAPS_API_KEY` com `content_types:read`. Gere novamente após mudanças no esquema ou nos plugins e execute a verificação de tipos da aplicação que os usa.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Verifique e processe webhooks

1. Cadastre um receptor HTTPS, escolha eventos de `GET /api/webhooks/events` como `content.published` e guarde em sigilo o segredo da assinatura. Use `POST /api/webhooks/{webhook_id}/test` antes de ativar ações de negócio.
2. Verifique `X-Webhook-Signature` com o JSON interpretado e serializado com chaves ordenadas e formatação padrão do Python. O remetente assina essa representação. Reproduza exatamente o código de `core/api/app/core/webhooks.py`, incluindo escapes e espaços. Rejeite assinaturas ausentes ou inválidas.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Elimine duplicatas por assinatura e `X-Webhook-Event-ID`, salve o evento antes de retornar `2xx` e processe operações lentas de forma assíncrona. Confira as tentativas de entrega em `GET /api/webhooks/{webhook_id}/deliveries`. Garanta que as novas tentativas sejam seguras se o mesmo evento chegar duas vezes.

Uma secção num campo `blocks` pode conter um `_block_id` de 32 carateres hexadecimais em minúsculas. Mantenha-o ao editar, mover, exportar e importar. Use o mesmo identificador para a tradução associada. Atribua um novo a cada cópia. Não pode haver identificadores repetidos num registo ou numa tradução.
