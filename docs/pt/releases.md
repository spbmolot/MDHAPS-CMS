# Publicação do código-fonte e do manual

## O que baixar

Escolha uma versão na [página de lançamentos do MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases). Os nomes a seguir usam `1.0.0` como exemplo. Confira as versões publicadas na página do projeto.

| Arquivo | Finalidade |
| ------------------------------ | ------------------------------------------------------------------------------- |
| `mdhaps-1.0.0.tar.gz` | Código-fonte para Linux com instaladores e exemplos de configuração |
| `mdhaps-1.0.0.zip` | Os mesmos arquivos em formato ZIP para Windows |
| `manifest.json` | Revisão do Git, versões das ferramentas, caminhos, tamanhos, permissões e SHA-256 de cada arquivo |
| `SHA256SUMS` | Somas de verificação dos dois pacotes de código e do manifesto |
| `mdhaps-1.0.0-docs.zip` | Manual offline em dez idiomas |
| `mdhaps-1.0.0-docs.zip.sha256` | Soma de verificação do manual |

Use os arquivos com o nome do projeto. Os pacotes Source code gerados pelo GitHub podem diferir em conteúdo e somas de verificação. A instalação baixa dependências pela rede. Para ler o manual offline, extraia o pacote inteiro do manual e abra `index.html` na pasta resultante.

## Verifique um download

Baixe o pacote da sua plataforma e `SHA256SUMS` na mesma pasta. Confirme o repositório, a tag e a origem da soma antes de executar o instalador. A soma detecta corrupção e por si só não comprova a identidade de quem publicou. Em caso de divergência, pare e baixe novamente os arquivos correspondentes da mesma versão.

No Linux, execute estes comandos na pasta de download. Para verificar os três arquivos juntos, baixe ambos os pacotes e o manifesto e execute `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.0.0.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.0.0.tar.gz
```

No Windows, use PowerShell. Escolha um caminho de extração ainda não usado.

```powershell
$archive = "mdhaps-1.0.0.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Após verificar, abra `mdhaps-1.0.0` e siga o [guia de instalação](installation.md). Guarde o manifesto e o pacote para restaurar essa versão exata do programa em caso de reversão.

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
python tools/release/source.py build --tag v1.0.0 --output dist/candidate
python tools/release/source.py verify --tag v1.0.0 --output dist/candidate
```

O gerador compara com o Git caminhos, tipos, modos e conteúdo dos arquivos em ambos os pacotes. Rejeita links, conflitos entre maiúsculas e minúsculas, arquivos locais de ambiente e dados comuns de execução nas pastas de código. Revise manualmente as alterações antes de enviar. Um filtro de caminhos não detecta segredos embutidos no código. Confira também [licenças e atribuição](licensing.md).

## Verificações e rascunhos no GitHub

1. No primeiro lançamento não há versões anteriores no repositório. A [CI](../../.github/workflows/ci.yml) e o [teste de reversão](../../.github/workflows/profile.yml) usam uma base de teste na revisão `025` do esquema, atualizam para `026` e migrações posteriores e verificam a recuperação. Isso testa a atualização do esquema com o código atual. Quando houver uma versão com esquema anterior, obtenha a tag confiável e execute `python deploy/installers/recovery_drill.py --from-ref <tag>` substituindo `<tag>` por essa tag para testar uma atualização real entre versões.
2. Teste uma versão candidata executando manualmente [Source distribution](../../.github/workflows/distribution.yml) no Actions. Linux e Windows geram e verificam ambos os pacotes, extraem o formato nativo, conferem os requisitos do instalador e instalam as dependências pelo arquivo de bloqueio.
3. Localize `mdhaps-source-Linux`, `mdhaps-source-Windows` e `mdhaps-offline-manual` nos resultados da CI. Os artefatos são retidos por 14 dias. Uma execução manual termina sem criar uma versão.
4. Só após decidir publicar, envie uma nova tag como `v1.0.0` para o commit verificado. Proteja as tags `v*` com regras do repositório. Criar a tag executa novamente a CI e o teste de atualização e reversão. Em caso de sucesso, outra tarefa com `contents: write` verifica manifestos, somas e commit marcado. Anexa os arquivos de uma compilação do código e da compilação separada do manual a um [rascunho não publicado](https://cli.github.com/manual/gh_release_create).
5. Abra o rascunho, confira os anexos e adicione instruções de migração e reversão às notas de lançamento. Se o envio foi interrompido, confira primeiro se há um rascunho parcial. Um mantenedor publica a versão. [Publicar pacotes no npm](../../.github/workflows/release.yml) e [atualizar servidores](../../.github/workflows/deploy.yml) são operações separadas.
