# Publicação do código-fonte e do manual

## O que baixar

Baixe todos os arquivos da mesma versão na [página de lançamentos do MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases). Os nomes de arquivo abaixo correspondem à versão `1.3.1`.

| Arquivo                        | Finalidade                                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | Código-fonte para Linux com instaladores e exemplos de configuração                               |
| `mdhaps-1.3.1.zip`             | Os mesmos arquivos em formato ZIP para Windows                                                    |
| `manifest.json`                | Revisão do Git, versões das ferramentas, caminhos, tamanhos, permissões e SHA-256 de cada arquivo |
| `SHA256SUMS`                   | Somas de verificação dos dois pacotes de código e do manifesto                                    |
| `mdhaps-1.3.1-docs.zip`        | Manual offline em dez idiomas                                                                     |
| `mdhaps-1.3.1-docs.zip.sha256` | Soma de verificação do manual                                                                     |

Use os arquivos com o nome do projeto. Os pacotes Source code gerados pelo GitHub podem diferir em conteúdo e somas de verificação. A instalação baixa dependências pela rede. Para ler o manual offline, extraia o pacote inteiro do manual e abra `index.html` na pasta resultante.

## Verifique um download

Baixe o pacote da sua plataforma e `SHA256SUMS` na mesma pasta. Confirme o repositório, a tag e a origem da soma antes de executar o instalador. A soma detecta corrupção e por si só não comprova a identidade de quem publicou. Em caso de divergência, pare e baixe novamente os arquivos correspondentes da mesma versão.

No Linux, execute estes comandos na pasta de download. Para verificar os três arquivos juntos, baixe ambos os pacotes e o manifesto e execute `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

No Windows, use PowerShell. Escolha um caminho de extração ainda não usado.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Após verificar, abra `mdhaps-1.3.1` e siga o [guia de instalação](installation.md). Guarde o manifesto e o pacote para restaurar essa versão exata do programa em caso de reversão.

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

O gerador compara com o Git caminhos, tipos, modos e conteúdo dos arquivos em ambos os pacotes. Rejeita links, conflitos entre maiúsculas e minúsculas, arquivos locais de ambiente e dados comuns de execução nas pastas de código. Revise manualmente as alterações antes de enviar. Um filtro de caminhos não detecta segredos embutidos no código. Confira também [licenças e atribuição](licensing.md).

## Verificações e rascunhos no GitHub

1. A [CI](../../.github/workflows/ci.yml) testa a atualização com SQLite e o [teste de reversão](../../.github/workflows/profile.yml) usa PostgreSQL com acesso ao site pelo nginx. Ambos partem do código da versão `v1.0.0`, atualizam o esquema de `026` para `028` e verificam se é possível restaurar a versão anterior e seus dados. Para repetir o teste do SQLite localmente, execute `python deploy/installers/recovery_drill.py --require-node-build` em um clone do Git que contenha a tag da versão.
2. Teste uma versão candidata executando manualmente [Source distribution](../../.github/workflows/distribution.yml) no Actions. Linux e Windows geram e verificam ambos os pacotes, extraem o formato nativo, conferem os requisitos do instalador e instalam as dependências pelo arquivo de bloqueio.
3. Localize `mdhaps-source-Linux`, `mdhaps-source-Windows` e `mdhaps-offline-manual` nos resultados da CI. Os artefatos são retidos por 14 dias. Uma execução manual termina sem criar uma versão.
4. Só após decidir publicar, envie uma nova tag como `v1.3.1` para o commit verificado. Proteja as tags `v*` com regras do repositório. Criar a tag executa novamente a CI e o teste de atualização e reversão. Em caso de sucesso, outra tarefa com `contents: write` verifica manifestos, somas e commit marcado. Anexa os arquivos de uma compilação do código e da compilação separada do manual a um [rascunho não publicado](https://cli.github.com/manual/gh_release_create).
5. Abra o rascunho, confira os anexos e adicione instruções de migração e reversão às notas de lançamento. Se o envio foi interrompido, confira primeiro se há um rascunho parcial. Um mantenedor publica a versão. [Publicar pacotes no npm](../../.github/workflows/release.yml) e [atualizar servidores](../../.github/workflows/deploy.yml) são operações separadas.

Os dois testes também cobrem `1.2.0` → `1.3.0` e a atualização de `1.3.0` para o código atual sem mudança de esquema. Use o comando abaixo para testar localmente a última atualização e a reversão. Compare os conteúdos, arquivos e vínculos com a origem.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```
