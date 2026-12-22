# Licenças e atribuição

## Uso do MDHAPS

A MDHAPS Team publica seu software e documentação sob a [licença MIT](../../LICENSE). Você pode usar o projeto gratuitamente, modificá-lo, implantá-lo para clientes e vender produtos que o incluam. Mantenha os avisos de direitos autorais e permissão em todas as cópias ou partes substanciais. O mais simples é distribuir o arquivo `LICENSE` completo. O [texto MIT publicado pela OSI](https://opensource.org/license/mit) explica a permissão e a isenção de garantias.

A licença MIT torna opcional dar crédito público no rodapé. Para reconhecer o projeto, inclua um link para o [MDHAPS no GitHub](https://github.com/spbmolot/MDHAPS-CMS). Alterar o rodapé mantém a obrigação de incluir a licença nas cópias compartilhadas. Revise separadamente seu conteúdo, plugins de terceiros e mídias.

## O que acompanha o código-fonte

Os [avisos de terceiros](../../THIRD_PARTY_NOTICES.md) levam aos projetos de origem dos pacotes npm fixados, requisitos Python e serviços declarados no Compose. Suas licenças se aplicam separadamente. O pacote de código contém os seguintes avisos da interface.

- [Inter](https://github.com/rsms/inter) vem do [Fontsource](https://github.com/fontsource/font-files). Preserve o aviso dos autores e a [SIL Open Font License](../../licenses/inter-OFL.txt) junto aos arquivos da fonte.
- [Lucide](https://github.com/lucide-icons/lucide) inclui ícones derivados de [Feather](https://github.com/feathericons/feather). Preserve [ambos os avisos](../../licenses/lucide-react.txt) com os ícones distribuídos.
- [Tiptap](https://github.com/ueberdosis/tiptap) fornece o editor. O [aviso MIT](../../licenses/tiptap.txt) vem da revisão do código original usada pelo pacote.

O pacote de código não inclui dependências instaladas, imagens de contêineres, modelos externos nem conteúdo do site. O inventário inclui plataformas opcionais e ferramentas de desenvolvimento. Os requisitos Python descrevem dependências diretas. O conjunto exato de dependências transitivas varia conforme o ambiente de compilação.

No Windows, a licença do [Memurai Developer](https://docs.memurai.com/en/config-license) permite apenas desenvolvimento e testes. O serviço se encerra após dez dias de uso contínuo. Para produção, escolha um servidor Redis provisionado separadamente ou um serviço compatível com licença adequada. Confira os termos da distribuição real do servidor.

## Verificação e atualização dos avisos

Execute os comandos a seguir na raiz do repositório com Python 3.12. A verificação funciona offline em um clone limpo.

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. Após mudar dependências, confira as adições e remoções indicadas. Verifique a versão exata do pacote, o proprietário do repositório e os arquivos de licença do artefato publicado. Use metadados do pacote, o [registro npm](https://www.npmjs.com/) ou o [PyPI](https://pypi.org/). Mantenha os avisos originais dos subcomponentes.
2. Atualize `tools/credits/upstream.tsv` com a versão ou requisito revisado, licença e URL canônica do repositório. Não atribua MIT a entradas ausentes ou ambíguas. Se um recurso da interface mudar, confira o novo texto em `licenses/` com a versão original e atualize `ASSETS` em `tools/credits/generate.py`. Os hashes SHA-256 cobrem texto UTF-8 com finais de linha LF.
3. Gere o índice novamente, revise as diferenças e inclua todas as atualizações na mesma alteração.

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## Distribuição de uma compilação

Use uma cópia de trabalho limpa com instalação do pnpm congelada e um ambiente virtual dedicado com as dependências da plataforma de destino. Informe uma nova pasta de saída.

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. Revise `inventory.json`. A ferramenta copia os avisos npm disponíveis no nível superior e os arquivos de licença das distribuições Python, incluindo pacotes transitivos instalados. Inclui todas as distribuições do ambiente ativo. Compare o resultado com os arquivos efetivamente distribuídos.
2. Resolva cada entrada de `missing_texts` com a versão original correspondente. Confira separadamente os fragmentos compilados, o código aninhado ou de terceiros incorporado, as bibliotecas nativas e os recursos gerados. O sucesso do comando confirma o fim da coleta. Não certifica conformidade legal.
3. Inclua os textos de licença pertinentes, avisos de direitos autorais e atribuição e as informações exigidas sobre código-fonte ou modificações. Consulte [Apache 2.0, seção 4 sobre redistribuição](https://www.apache.org/licenses/LICENSE-2.0). Confira separadamente as versões reais dos serviços, especialmente a [matriz de versões do Redis](https://redis.io/legal/licenses/) e a [licença do Grafana](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE). Registre os digests das imagens antes de redistribuir.
