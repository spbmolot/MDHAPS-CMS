# Visão geral do MDHAPS

**A versão `2.0.0-rc.1` ainda não foi publicada. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

O **Molotilo Digital Headless CMS** combina uma API de conteúdo em FastAPI com um espaço de trabalho editorial em Next.js e dois temas, Default e Studio. Você pode gerenciar uma única publicação ou instalações separadas para diferentes clientes.

[Leia o manual](README.md) · [Instalação no servidor](production.md) · [Pacotes de lançamento](releases.md) · [Avisos de terceiros](../../THIRD_PARTY_NOTICES.md)

## Execução local

Use Node.js 24.24.0, pnpm 8.15.0, Python 3.12 e Docker com Compose para o Redis. No Windows, abra o PowerShell em um caminho com a letra da unidade em maiúscula. Verifique a soma de verificação do arquivo local e extraia-o em um novo diretório. Comece no diretório pai. Confira se `package.json` indica `2.0.0-rc.1`.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

Quando solicitado, informe seu próprio e-mail e senha de administrador. O instalador cria o ambiente Python, instala os pacotes do arquivo de bloqueio do espaço de trabalho, prepara a configuração local e aplica as migrações do banco de dados. Consulte o [guia de automação](installation.md) para usar `node install.js --yes`, um Redis existente ou PostgreSQL. Mantenha todos os segredos fora do Git.

| Serviço                           | Endereço local                                  |
| --------------------------------- | ----------------------------------------------- |
| Administração                     | [http://127.0.0.1:3011](http://127.0.0.1:3011)  |
| Tema padrão                       | [http://127.0.0.1:3010](http://127.0.0.1:3010)  |
| Integridade da API                | [Integridade](http://127.0.0.1:8020/api/health) |
| API interativa em desenvolvimento | [OpenAPI](http://127.0.0.1:8020/docs)           |

## Por onde começar

- [Publique sua primeira página](first-site.md), crie layouts no [editor visual](visual-editor.md) e revise as [traduções](translations.md).
- Adicione [formulários](forms.md), [busca](search.md) e [análise de dados](analytics.md). A busca exige Meilisearch e a análise de dados exige ClickHouse.
- Confira [links e SEO](seo.md), [transfira conteúdo](transfer.md) e gerencie [sites de clientes](fleet.md).
- Conecte um [cliente headless](api.md), crie [temas](themes.md) e adicione [plugins](plugins.md).

## Compilação e verificação

Use uma cópia de trabalho com as dependências instaladas e Python 3.12 no PATH. O comando `pnpm docs:build` cria o manual offline com busca em `dist/docs/index.html`. O pacote de código-fonte é gerado a partir dos arquivos registrados em `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## Atualizar para o MDHAPS 2.0.0-rc.1

A atualização de `1.3.1` para `2.0.0-rc.1` requer a migração `032`. Atualize a API, o painel e o tema ativo em conjunto. A comparação das traduções muda no PostgreSQL. A migração mantém as páginas existentes intactas. Consulte o [guia de traduções](translations.md).

Ao atualizar a partir da versão 1.9.1 ou `2.0.0-beta.2`, migre o banco de dados de `031` para `032`. Os temas Default e Studio incluídos na versão candidata declaram o intervalo `>=1.8.0 <2.1.0` para o CMS e a API. A compatibilidade é verificada com o contrato `2.0.0`. Repita a [verificação prévia](releases.md) para seus próprios temas e plugins.

O ramo `maintenance/1.9` disponibiliza a versão de transição `1.9.1` com verificação dos ficheiros da cópia de segurança e revisão `031` da base de dados. Guarde o código com a cópia do site. A atualização a partir de `2.0.0-beta.3` mantém a revisão `032`. Em caso de reversão, restaure em conjunto os dados e o código correspondente.

Avalie a candidata em cópias isoladas. A versão estável 2.0 exige autorização de cada proprietário e 30 dias de observação por projeto. Verifique os pedidos e o CRM num site de serviços, a aprovação e a publicação num jornal e a importação e pesquisa num catálogo. Resolva as falhas críticas, as perdas de dados e as divergências inexplicadas antes do lançamento. O período de suporte da versão 1.x continua por definir.

Antes de atualizar um site existente, [faça um backup e teste a restauração](recovery.md). Ao [atualizar o servidor](production.md), use a API, o painel de administração e o tema ativo da mesma versão. Na atualização de `1.0.1` para `1.2.0`, o banco de dados passa da revisão `027` para a `028`. Uma nova tabela vincula os rascunhos às respectivas fontes. A reversão do esquema remove esses vínculos, mas mantém os rascunhos e os arquivos enviados.

Na atualização de `1.2.0` para `1.3.1`, o banco de dados permanece na revisão `028`. Atualize as dependências da API a partir de `core/api/requirements.txt` para instalar `dnspython`. Se você usa um cliente de importação próprio, envie `rights: true` na prévia e na importação. Acrescente `confirm: true` ao criar os rascunhos após a revisão.

Experimente um conjunto de páginas no [editor visual](visual-editor.md). Ao salvar os estilos globais, eles passam a valer imediatamente para todo o tema. O [assistente de importação](transfer.md) permite conferir os endereços e criar rascunhos para publicar separadamente.

## Comunidade e licenças

Você pode usar o MDHAPS gratuitamente sob a [licença MIT](../../LICENSE), inclusive para fins comerciais. Preserve os avisos de direitos autorais e de licença ao distribuir cópias ou partes substanciais. As dependências mantêm seus próprios termos. Consulte [atribuição e repositórios de origem](../../THIRD_PARTY_NOTICES.md).

[Contribua](contributing.md) · [Relate um problema de segurança em particular](security.md) · [Traduza o manual](localization.md)
