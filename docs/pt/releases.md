# Publicação do código-fonte e do manual

**A versão `1.9.1` ainda não foi publicada. Use apenas uma cópia de teste isolada. Guarde o código anterior, faça uma cópia de segurança dos dados e teste a reversão antes de atualizar.**

A ramificação `maintenance/1.9` dá suporte à transição para a versão 2.0. A versão `1.9.1` mantém a revisão `031` do banco de dados da versão `1.9.0`. Antes de testar a versão 2.0, suspenda as gravações, guarde o código da versão 1.9.1 e [verifique o backup](recovery.md). Restaure o backup com esse código em um ambiente separado e vazio. Confira as publicações, as solicitações e os arquivos de mídia antes de reabrir o site.

## O que baixar

Os arquivos a seguir pertencem à mesma compilação local de `1.9.1`. As versões publicadas estão na [página de lançamentos do MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases).

| Arquivo                        | Finalidade                                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------------- |
| `mdhaps-1.9.1.tar.gz`          | Código-fonte para Linux com instaladores e exemplos de configuração                               |
| `mdhaps-1.9.1.zip`             | Os mesmos arquivos em formato ZIP para Windows                                                    |
| `manifest.json`                | Revisão do Git, versões das ferramentas, caminhos, tamanhos, permissões e SHA-256 de cada arquivo |
| `SHA256SUMS`                   | Somas de verificação dos dois pacotes de código e do manifesto                                    |
| `mdhaps-1.9.1-docs.zip`        | Manual offline em dez idiomas                                                                     |
| `mdhaps-1.9.1-docs.zip.sha256` | Soma de verificação do manual                                                                     |

Use os arquivos com o nome do projeto. Os pacotes Source code gerados pelo GitHub podem diferir em conteúdo e somas de verificação. A instalação baixa dependências pela rede. Para ler o manual offline, extraia o pacote inteiro do manual e abra `index.html` na pasta resultante.

## Verifique um download

Baixe o pacote da sua plataforma e `SHA256SUMS` na mesma pasta. Confirme o repositório, a tag e a origem da soma antes de executar o instalador. A soma detecta corrupção e por si só não comprova a identidade de quem publicou. Em caso de divergência, pare e baixe novamente os arquivos correspondentes da mesma versão.

No Linux, execute estes comandos na pasta de download. Para verificar os três arquivos juntos, baixe ambos os pacotes e o manifesto e execute `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.9.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.9.1.tar.gz
```

No Windows, use PowerShell. Escolha um caminho de extração ainda não usado.

```powershell
$archive = "mdhaps-1.9.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Após verificar, abra `mdhaps-1.9.1` e siga o [guia de instalação](installation.md). Guarde o manifesto e o pacote para restaurar essa versão exata do programa em caso de reversão.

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
python tools/release/source.py build --tag v1.9.1 --output dist/candidate
python tools/release/source.py verify --tag v1.9.1 --output dist/candidate
```

O gerador compara com o Git caminhos, tipos, modos e conteúdo dos arquivos em ambos os pacotes. Rejeita links, conflitos entre maiúsculas e minúsculas, arquivos locais de ambiente e dados comuns de execução nas pastas de código. Revise manualmente as alterações antes de enviar. Um filtro de caminhos não detecta segredos embutidos no código. Confira também [licenças e atribuição](licensing.md).

## Verificações e rascunhos no GitHub

1. A [CI](../../.github/workflows/ci.yml) testa a atualização com SQLite e o [teste de reversão](../../.github/workflows/profile.yml) usa PostgreSQL com acesso ao site pelo nginx. Ambos partem do código da versão `v1.0.0`, atualizam o esquema de `026` para `031` e verificam se é possível restaurar a versão anterior e seus dados. Para repetir o teste do SQLite localmente, execute `python deploy/installers/recovery_drill.py --require-node-build` em um clone do Git que contenha a tag da versão.
2. Teste uma versão candidata executando manualmente [Source distribution](../../.github/workflows/distribution.yml) no Actions. Linux e Windows geram e verificam ambos os pacotes, extraem o formato nativo, conferem os requisitos do instalador e instalam as dependências pelo arquivo de bloqueio.
3. Localize `mdhaps-source-Linux`, `mdhaps-source-Windows` e `mdhaps-offline-manual` nos resultados da CI. Os artefatos são retidos por 14 dias. Uma execução manual termina sem criar uma versão.
4. Só após decidir publicar, envie uma nova tag como `v1.9.1` para o commit verificado. Proteja as tags `v*` com regras do repositório. Criar a tag executa novamente a CI e o teste de atualização e reversão. Em caso de sucesso, outra tarefa com `contents: write` verifica manifestos, somas e commit marcado. Anexa os arquivos de uma compilação do código e da compilação separada do manual a um [rascunho não publicado](https://cli.github.com/manual/gh_release_create).
5. Abra o rascunho, confira os anexos e adicione instruções de migração e reversão às notas de lançamento. Se o envio foi interrompido, confira primeiro se há um rascunho parcial. Um mantenedor publica a versão. [Publicar pacotes no npm](../../.github/workflows/release.yml) e [atualizar servidores](../../.github/workflows/deploy.yml) são operações separadas.

Ambas as verificações abrangem a passagem de `1.2.0` para `1.3.0` sem alteração do esquema e as atualizações de `1.3.0` e `1.3.1` para a versão atual. O comando seguinte testa a última atualização e a reversão. Compare os registos, os ficheiros e as associações de importação.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Previsão de compatibilidade em modo somente leitura

Em `core/api` da versão candidata, configure `DATABASE_URL` para uma cópia de teste, `CONFIG_DIR` e `THEMES_DIR`. Para os plugins ativos, aponte `PLUGINS_DIR` para uma cópia dos arquivos. O SQLite exige um banco de dados offline com o diário e o WAL vazios ou ausentes. O PostgreSQL usa uma única transação de leitura. Os dois comandos geram JSON sem consultar serviços externos.

```sh
python -B -m scripts.upgrade_preflight --target 1.9.1
python -B -m scripts.upgrade_preflight
```

O primeiro comando verifica os requisitos da versão 1.9.1. O segundo faz uma previsão para 2.0.0 com base nos esquemas, blocos de página, temas, plugins, integrações e filas conhecidos. Por padrão, a versão da API acompanha a versão de destino. Para indicar outras versões, use `--target-api`, `--target-sdk` e `--target-plugin-api`. Na instalação de teste 1.9.0, o tema ativo Default aceita 1.9 e retorna `theme_incompatible` para 2.0 devido ao limite `<2.0.0`. Use uma versão testada do tema. Alterar apenas o limite não comprova a compatibilidade.

O código de saída 0 indica que não há impedimentos conhecidos, 1 um erro de verificação e 2 impedimentos ou falta de informações. Resolva os problemas de `blockers`, reúna evidências para `unknowns` e analise `warnings` e `not_checked`. Registre à parte as exceções aprovadas com justificativa, responsável e data de revisão. Elas não anulam as falhas. Repita a verificação após as correções.

## Ensaio de atualização e reversão

Na raiz de um clone confiável com a tag `v1.3.1`, prepare o Python 3.12 com as dependências da API, o Docker para Redis e os utilitários do PostgreSQL em `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`). No Linux, use uma conta sem privilégios. O exemplo usa uma cópia salva do código-fonte de 1.8.0 em `../mdhaps-1.8.0` sem pressupor a existência de uma tag publicada. Escolha um nome novo para o relatório.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.8.0 --direct --engine both --redis-docker --report rehearsal.json
```

Os testes com SQLite e PostgreSQL cobrem 1.3.1 → 1.8.0 → 1.9.1, 1.8.0 → 1.9.1 e a atualização direta 1.3.1 → 1.9.1. Sem uma cópia da versão 1.8.0, substitua `--latest-1x ../mdhaps-1.8.0` por `--latest-ref v1.3.1` para testar somente a atualização direta. Repita `--via` em ordem crescente para as versões intermediárias anteriores à última 1.x.

Cada etapa verifica a revisão do banco de dados, o conteúdo, a tradução, os blocos, o arquivo de mídia, o formulário e as solicitações. Também testa uma nova publicação e uma nova solicitação. Na [reversão](recovery.md), a cópia inicial é restaurada em outro banco vazio com o código anterior. Os dados salvos devem permanecer e os registros de teste posteriores devem desaparecer. Em produção, suspenda antes as gravações ou combine como transferir as alterações feitas após a cópia.

Compare `preflight_before` e `preflight_after`. Impedimentos ou dúvidas que persistam ao final fazem a verificação falhar. No ensaio de 1.9, `two_ready` permanece falso. Para testar 2.0, são necessários a última versão 1.x separada, o código real da candidata, ambos os bancos de dados e `--candidate ../mdhaps-2.0.0 --require-2`. A previsão por si só não testa migrações futuras.

**Resultados da versão 1.9.0.** No Windows, os seis testes de atualização e reversão passaram com SQLite 3.49.1 e PostgreSQL 17.6. Na versão 1.3.1, `schema_upgrade_required` indicou a revisão 028. Após a migração para 031, as seis verificações retornaram `no_blockers_found`. A restauração preservou todos os registros e solicitações verificados das cópias.

## Instalação limpa e reinicialização

Os [testes de carga e atualização](../../.github/workflows/scale.yml) e os [testes de instalação](../../.github/workflows/installation-rehearsal.yml) são executados antes da criação do rascunho da versão. Estes últimos cobrem diretórios limpos, reinício dos processos, atualização, restauração e Studio no Linux e no Windows. Para testes locais, instale as dependências do fluxo de trabalho, incluindo o Chromium. Nos ambientes Windows hospedados, `--tcp-fixture` ativa um emulador do Redis.

**Resultados da versão 1.9.0.** Os testes locais cobriram a instalação no Windows com Studio e apenas a API em um contêiner Linux com Python pré-instalado. Nenhum dos sistemas operacionais foi reiniciado.

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Verifique uma reinicialização real separadamente em máquinas de teste limpas com Windows e Linux. A ferramenta cria publicações, formulários e solicitações. Instale a versão 1.3.1 e execute os comandos a partir de uma cópia separada da candidata na mesma máquina. Substitua `https://cms.test` por uma origem HTTPS cujo nome resolva para o IP local da máquina. Use `--ca` para uma autoridade certificadora de teste. Mantenha o mesmo arquivo de acompanhamento fora da instalação. Para o Studio, repita todas as etapas em outro site com um arquivo de acompanhamento diferente, a importação de `examples/studio` e `--theme studio`.

Defina temporariamente as variáveis de ambiente `MDHAPS_ADMIN_EMAIL` e `MDHAPS_ADMIN_PASSWORD`. Verifique o acesso, a publicação e o recebimento de uma solicitação.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Reinicie o sistema operacional manualmente, defina as variáveis novamente e aguarde os serviços. A ferramenta verifica se a mesma máquina foi reiniciada.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Crie e verifique uma cópia de segurança, atualize o site para 1.9.1 e confira os dados antigos e novos.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 1.9.1 --receipt ../machine.json --disposable-site
```

Restaure o código da versão 1.3.1 e os dados salvos, mantendo o arquivo de acompanhamento.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Confira as publicações e solicitações originais. Os dados criados somente na candidata devem ter desaparecido. Salve os resultados de cada sistema e tema. O reinício automático de processos não comprova a reinicialização da máquina.
