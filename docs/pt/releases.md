# Publicação do código-fonte e do manual

**`2.0.0-rc.1` é uma versão candidata. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

## Transição para a versão candidata

O ramo `maintenance/1.9` disponibiliza a versão de transição `1.9.1` com verificação dos ficheiros da cópia de segurança e revisão `031` da base de dados. Guarde o código com a cópia do site. A atualização a partir de `2.0.0-beta.3` mantém a revisão `032`. Em caso de reversão, restaure em conjunto os dados e o código correspondente.

A atualização de `2.0.0-beta.2` para `2.0.0-rc.1` requer a migração `031` → `032`. Atualize a API, os processos em segundo plano e o painel administrativo em conjunto. Antes de continuar, confira a [cópia](recovery.md), a [fila editorial](content.md), as [traduções](translations.md) e a [preparação para o lançamento](seo.md).

A migração `032` indexa as tags dos conteúdos existentes e das traduções publicadas. O site usa o índice para filtrar por tag e encontrar artigos relacionados. Cada alteração de tags atualiza o índice na mesma transação. Meça o tempo da migração `032` em uma cópia do site. Suspenda as gravações durante a atualização e reserve espaço em disco para o backup e o índice de tags.

## O que baixar

Baixe os arquivos da versão `2.0.0-rc.1` na [página do lançamento](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1). Confira as somas de verificação antes de descompactar os arquivos.

| Arquivo                        | Finalidade                                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Código-fonte para Linux com instaladores e exemplos de configuração                               |
| `mdhaps-2.0.0-rc.1.zip`             | Os mesmos arquivos em formato ZIP para Windows                                                    |
| `manifest.json`                | Revisão do Git, versões das ferramentas, caminhos, tamanhos, permissões e SHA-256 de cada arquivo |
| `SHA256SUMS`                   | Somas de verificação dos dois pacotes de código e do manifesto                                    |
| `mdhaps-2.0.0-rc.1-docs.zip`        | Manual offline em dez idiomas                                                                     |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | Soma de verificação do manual                                                                     |

Use os arquivos com o nome do projeto. Os pacotes Source code gerados pelo GitHub podem diferir em conteúdo e somas de verificação. A instalação baixa dependências pela rede. Para ler o manual offline, extraia o pacote inteiro do manual e abra `index.html` na pasta resultante.

## Verifique um download

Baixe o pacote da sua plataforma e `SHA256SUMS` na mesma pasta. Confirme o repositório, a tag e a origem da soma antes de executar o instalador. A soma detecta corrupção e por si só não comprova a identidade de quem publicou. Em caso de divergência, pare e baixe novamente os arquivos correspondentes da mesma versão.

No Linux, execute estes comandos na pasta de download. Para verificar os três arquivos juntos, baixe ambos os pacotes e o manifesto e execute `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

No Windows, use PowerShell. Escolha um caminho de extração ainda não usado.

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Após verificar, abra `mdhaps-2.0.0-rc.1` e siga o [guia de instalação](installation.md). Guarde o manifesto e o pacote para restaurar essa versão exata do programa em caso de reversão.

## Compilações locais para mantenedores

Use um clone limpo da branch de lançamento. Confira as versões em `.node-version` e `package.json`, ative um ambiente Python 3.12 e instale as dependências. Se o Linux oferecer apenas `python3`, use-o no lugar de `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

A versão do site em `package.json`, a do projeto em `core/api/pyproject.toml` e `__version__` em `core/api/app/__init__.py` devem coincidir. Faça commit das mudanças antes de empacotar. O gerador lê `HEAD` com os finais de linha originais do Git para criar pacotes de código reproduzíveis. Edições locais, alterações preparadas e arquivos não rastreados ficam fora desses pacotes. O gerador HTML lê a árvore de trabalho.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

O código fica em `dist/release` e o manual offline em `dist/manual`. Para uma nova compilação, use pastas de saída vazias. É possível escolher outra para o código. O exemplo também verifica se a tag solicitada corresponde ao número da versão.

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

O gerador compara com o Git caminhos, tipos, modos e conteúdo dos arquivos em ambos os pacotes. Rejeita links, conflitos entre maiúsculas e minúsculas, arquivos locais de ambiente e dados comuns de execução nas pastas de código. Revise manualmente as alterações antes de enviar. Um filtro de caminhos não detecta segredos embutidos no código. Confira também [licenças e atribuição](licensing.md).

## Verificações e rascunhos no GitHub

Avalie a candidata em cópias isoladas. A versão estável 2.0 exige autorização de cada proprietário e 30 dias de observação por projeto. Verifique os pedidos e o CRM num site de serviços, a aprovação e a publicação num jornal e a importação e pesquisa num catálogo. Resolva as falhas críticas, as perdas de dados e as divergências inexplicadas antes do lançamento. O período de suporte da versão 1.x continua por definir.

1. A [CI](../../.github/workflows/ci.yml) testa a atualização com SQLite e o [teste de reversão](../../.github/workflows/profile.yml) usa PostgreSQL com acesso ao site pelo nginx. Ambos partem do código da versão `v1.0.0`, atualizam o esquema de `026` para `032` e verificam se é possível restaurar a versão anterior e seus dados. Para repetir o teste do SQLite localmente, execute `python deploy/installers/recovery_drill.py --require-node-build` em um clone do Git que contenha a tag da versão.
2. Teste uma versão candidata executando manualmente [Source distribution](../../.github/workflows/distribution.yml) no Actions. Linux e Windows geram e verificam ambos os pacotes, extraem o formato nativo, conferem os requisitos do instalador e instalam as dependências pelo arquivo de bloqueio.
3. Localize `mdhaps-source-Linux`, `mdhaps-source-Windows` e `mdhaps-offline-manual` nos resultados da CI. Os artefatos são retidos por 14 dias. Uma execução manual termina sem criar uma versão.
4. Só após decidir publicar, envie uma nova tag como `v2.0.0-rc.1` para o commit verificado. Proteja as tags `v*` com regras do repositório. Criar a tag executa novamente a CI e o teste de atualização e reversão. Em caso de sucesso, outra tarefa com `contents: write` verifica manifestos, somas e commit marcado. Anexa os arquivos de uma compilação do código e da compilação separada do manual a um [rascunho não publicado](https://cli.github.com/manual/gh_release_create).
5. Abra o rascunho, confira os anexos e adicione instruções de migração e reversão às notas de lançamento. Se o envio foi interrompido, confira primeiro se há um rascunho parcial. Um mantenedor publica a versão. [Publicar pacotes no npm](../../.github/workflows/release.yml) e [atualizar servidores](../../.github/workflows/deploy.yml) são operações separadas.

Ambas as verificações abrangem a passagem de `1.2.0` para `1.3.0` sem alteração do esquema e as atualizações de `1.3.0` e `1.3.1` para a versão atual. O comando seguinte testa a última atualização e a reversão. Compare os registos, os ficheiros e as associações de importação.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Previsão de compatibilidade em modo somente leitura

Em `core/api` da versão candidata, configure `DATABASE_URL` para uma cópia de teste, `CONFIG_DIR` e `THEMES_DIR`. Para os plugins ativos, aponte `PLUGINS_DIR` para uma cópia dos arquivos. O SQLite exige um banco de dados offline com o diário e o WAL vazios ou ausentes. O PostgreSQL usa uma única transação de leitura. Os dois comandos geram JSON sem consultar serviços externos.

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

O primeiro comando verifica os requisitos da versão 2.0.0-rc.1. O segundo faz uma previsão para 2.0.0 com base nos esquemas, blocos de página, temas, plugins, integrações e filas conhecidos. Por padrão, a versão da API acompanha a versão de destino. Para indicar outras versões, use `--target-api`, `--target-sdk` e `--target-plugin-api`. Na instalação de teste 1.9.0, o tema ativo Default aceita 1.9 e retorna `theme_incompatible` para 2.0 devido ao limite `<2.0.0`. Use uma versão testada do tema. Alterar apenas o limite não comprova a compatibilidade.

O código de saída 0 indica que não há impedimentos conhecidos, 1 um erro de verificação e 2 impedimentos ou falta de informações. Resolva os problemas de `blockers`, reúna evidências para `unknowns` e analise `warnings` e `not_checked`. Registre à parte as exceções aprovadas com justificativa, responsável e data de revisão. Elas não anulam as falhas. Repita a verificação após as correções.

## Ensaio de atualização e reversão

Na raiz de um clone confiável com a tag `v1.3.1`, prepare o Python 3.12 com as dependências da API, o Docker para Redis e os utilitários do PostgreSQL em `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`). No Linux, use uma conta sem privilégios. O exemplo usa uma cópia salva do código-fonte de 1.9.1 em `../mdhaps-1.9.1` sem pressupor a existência de uma tag publicada. Escolha um nome novo para o relatório.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

No SQLite e no PostgreSQL, verifique três caminhos com restauração da cópia de segurança. Passe de 1.3.1 a 2.0.0-rc.1 diretamente ou pela cópia salva de 1.9.1. O terceiro caminho parte de 1.9.1. Repita `--via` em ordem crescente para outras versões intermediárias anteriores à última 1.x.

Cada etapa verifica a revisão do banco de dados, o conteúdo, a tradução, os blocos, o arquivo de mídia, o formulário e as solicitações. Também testa uma nova publicação e uma nova solicitação. Na [reversão](recovery.md), a cópia inicial é restaurada em outro banco vazio com o código anterior. Os dados salvos devem permanecer e os registros de teste posteriores devem desaparecer. Em produção, suspenda antes as gravações ou combine como transferir as alterações feitas após a cópia.

Compare `preflight_before` e `preflight_after`. Bloqueios ou dúvidas pendentes fazem o teste falhar. Com `--require-2`, `two_ready` confirma o sucesso dos seis cenários. O GitHub exige uma tag publicada da última versão 1.x a partir da 1.9.1. Uma cópia local basta para o ensaio. Para esta versão candidata, o GitHub verifica o código-fonte da tag `v1.9.1`. O rascunho da versão candidata usa `--draft --prerelease`.

**Resultados da versão 1.9.0.** No Windows, os seis testes de atualização e reversão passaram com SQLite 3.49.1 e PostgreSQL 17.6. Na versão 1.3.1, `schema_upgrade_required` indicou a revisão 028. Após a migração para 031, as seis verificações retornaram `no_blockers_found`. A restauração preservou todos os registros e solicitações verificados das cópias.

## Instalação limpa e reinicialização

Os [testes de carga e atualização](../../.github/workflows/scale.yml) e os [testes de instalação](../../.github/workflows/installation-rehearsal.yml) são executados antes da criação do rascunho da versão. Estes últimos cobrem diretórios limpos, reinício dos processos, atualização, restauração e Studio no Linux e no Windows. Para testes locais, instale as dependências do fluxo de trabalho, incluindo o Chromium. Nos ambientes Windows hospedados, `--tcp-fixture` ativa um emulador do Redis.

Com `--clean`, os dois temas são instalados em pastas distintas, o Studio é aberto em dez idiomas e os processos da aplicação são reiniciados. Em Linux com o Redis instalado, acrescente `--redis-server` para dispensar o Docker.

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Verifique uma reinicialização real separadamente em máquinas de teste limpas com Windows e Linux. A ferramenta cria publicações, formulários e solicitações. Instale a versão 1.3.1 e execute os comandos a partir de uma cópia separada da candidata na mesma máquina. Substitua `https://cms.test` por uma origem HTTPS cujo nome resolva para o IP local da máquina. Use `--ca` para uma autoridade certificadora de teste. Mantenha o mesmo arquivo de acompanhamento fora da instalação. Para o Studio, repita todas as etapas em outro site com um arquivo de acompanhamento diferente, a importação de `examples/studio` e `--theme studio`.

Defina temporariamente as variáveis de ambiente `MDHAPS_ADMIN_EMAIL` e `MDHAPS_ADMIN_PASSWORD`. Verifique o acesso, a publicação e o recebimento de uma solicitação.

Em cada servidor de teste com uma instalação limpa de Windows ou Linux, execute `installed` e `rebooted` com a versão `2.0.0-rc.1`. Para o Studio acrescente `--theme studio` aos dois comandos. Entre as etapas reinicie apenas o servidor de teste. Não inicie serviços manualmente antes da segunda verificação. A prova compara os identificadores da máquina e do arranque, verifica o arranque automático da API, da administração, do tema e do serviço de plugins e confirma que as publicações e pedidos continuam disponíveis. Use um ficheiro por servidor.

O exemplo cobre o ciclo completo a partir de uma versão anterior. Para testar a candidata, altere a versão nos dois primeiros comandos e termine após a verificação do reinício.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Reinicie o sistema operacional manualmente, defina as variáveis novamente e aguarde os serviços. A ferramenta verifica se a mesma máquina foi reiniciada.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Crie e verifique uma cópia de segurança, atualize o site para 2.0.0-rc.1 e confira os dados antigos e novos.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

Restaure o código da versão 1.3.1 e os dados salvos, mantendo o arquivo de acompanhamento.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Confira as publicações e solicitações originais. Os dados criados somente na candidata devem ter desaparecido. Salve os resultados de cada sistema e tema. O reinício automático de processos não comprova a reinicialização da máquina.

O resumo dos registos de uma versão omite os endereços e os identificadores das máquinas e dos dados. Indique um ficheiro distinto por sistema para a candidata. O código 0 exige os dois sistemas e dois arranques distintos em cada máquina. Confirme a autenticidade dos ficheiros à parte.

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## Registro dos três pilotos

Guarde o arquivo fora do repositório. Use códigos anônimos distintos para o site de serviços, a publicação e o catálogo. Informe referências de permissões e verificações, RTO e RPO acordados em segundos, data de início UTC e 30 dias consecutivos com os números dos relatórios. Registre diariamente falhas críticas abertas, perdas de dados confirmados e omissões inexplicadas. Informe zero somente após conferir.

Transfira os registos antigos para o novo modelo. Preencha `actual_rto_seconds` e `actual_rpo_seconds` com os valores medidos. Devem respeitar os limites acordados. Documente as quatro verificações do modelo de cada projeto.

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

É preciso comprovar um envio ou uma publicação, sem perdas ou omissões no período e sem falhas críticas abertas no final. O modelo vazio falha. A equipe verifica as permissões e os documentos e decide sobre o lançamento.
