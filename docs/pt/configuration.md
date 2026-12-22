# Configuração e limites entre serviços

## Qual processo lê cada valor

Coloque as configurações da API em `core/api/.env` ou no ambiente do serviço. Mantenha valores de produção fora dos pacotes de código-fonte. Reinicie o processo afetado após mudanças. Toda variável com prefixo `NEXT_PUBLIC_` é visível no navegador e pode ser incorporada na compilação. Nunca use esse prefixo para credenciais. Consulte [a lista completa de variáveis](routes.md).

| Processo | Configurações e verificações |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`, `DEBUG`, `API_HOST`, `API_PORT`. Implante com configurações de produção e depuração desativada. Escute apenas na interface prevista. |
| Sessões da API | `SECRET_KEY` e `JWT_SECRET_KEY`. Gere dois valores aleatórios independentes de pelo menos 32 caracteres. Use os mesmos valores em todos os processos de trabalho. Preveja nova autenticação ao trocá-los. |
| Dados | `DATABASE_URL`, `REDIS_URL`, `CONFIG_DIR`, `UPLOADS_DIR`, `BACKUPS_DIR`. Use caminhos absolutos consistentes na API, no agendador e nas tarefas de manutenção. |
| Compilação do painel | `ADMIN_BASE_PATH` costuma ser `/admin` em produção. Defina `NEXT_PUBLIC_API_URL` com a origem pública da API ou deixe vazio para acesso da mesma origem. Recompile ao alterar qualquer um deles. |
| Execução do tema | `MDHAPS_API_URL` é uma URL do servidor que inclui `/api` e substitui a URL de compilação na configuração do SDK no servidor. Use o mesmo `REVALIDATE_SECRET` nos dois lados e defina `THEME_REVALIDATE_URL` na API. |

## Exemplos de conexões locais

O exemplo a seguir pressupõe a API em execução em `core/api` e o Redis do repositório mapeado na porta 6381. Use o instalador local na primeira vez. Preserve os segredos existentes ao atualizar.

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

Para PostgreSQL, use o esquema `postgresql+asyncpg` e codifique as credenciais nas URLs. Reserve conexões para manutenção. O limite do pool da API é o número de processos multiplicado pela soma de `DB_POOL_SIZE` e `DB_POOL_MAX_OVERFLOW` por processo. Monitore `GET /api/health/operations/pool` antes de aumentar os limites.

## Monitoramento opcional com Grafana

Antes de iniciar a pilha de monitoramento separada, forneça `GF_SECURITY_ADMIN_PASSWORD` ao Docker Compose pelo ambiente ou por arquivo de ambiente fora do controle de versão. Use uma senha exclusiva. O Grafana a usa ao inicializar um novo banco de dados. Em instalações existentes, mude a senha no Grafana.

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

A pilha publica as portas em `127.0.0.1`. Abra o Grafana no host pela porta indicada pelo Compose.

## Valide a implantação

1. Configure `ALLOWED_HOSTS` com os nomes de host reais e liste as origens confiáveis do navegador com esquema e porta. Use o mesmo host para cookies. Aceite encaminhamento apenas do proxy confiável. Mantenha banco de dados, Redis, busca e servidor de plugins fora da rede pública.
2. Confira `GET /api/health/live` e `GET /api/health/editorial`. Entre, recarregue uma página, salve um rascunho e abra a prévia. Desconectar o Redis afeta a renovação, a revogação e os limites de frequência. Verifique a integridade das dependências antes de liberar o acesso.
3. Ative os serviços opcionais de [busca](search.md), [análise de dados](analytics.md), [formulários](forms.md) e [plugins](plugins.md) um por vez. Confira uma operação real de teste e examine os logs antes de ativar o próximo.
