# Tradução e publicação do manual

## Fonte de referência

`docs/manual.json` lista os identificadores dos capítulos em ordem de leitura e os dez idiomas registrados. `en` e `ru` estão publicados. O árabe (`ar`) usa leitura da direita para a esquerda. Os demais idiomas publicados são `de`, `es`, `fr`, `hi`, `ja`, `pt` e `zh`. Adicionar um idioma aqui afeta apenas o manual. As traduções da aplicação e o conteúdo do CMS têm fluxos separados.

Edite o arquivo Markdown em UTF-8 de cada pasta publicada. Preserve nome do arquivo, hierarquia dos títulos, listas, dimensões das tabelas, identificadores em linha, blocos de código e links relativos. Traduza o texto e os rótulos dos links. Mantenha os comandos executáveis e os exemplos sem credenciais. Registre cada nova página no manifesto e adicione-a ao `README.md` de cada idioma.

## Prepare outro idioma

Primeiro registre no manifesto um código disponível de duas letras, o nome do idioma, a direção do texto e os rótulos de navegação. O exemplo pressupõe que você registrou italiano (`it`) e ainda não o publicou. Execute o comando na raiz para criar um rascunho a partir do inglês. Ele se recusa a sobrescrever traduções existentes.

```sh
python tools/docs.py init it
```

1. Traduza cada capítulo de `docs/it`, incluindo o índice. Remova a marca de pendência somente após revisar cada página. Preserve URLs, letras dos identificadores e caminhos de arquivos. Confira no celular formulários, texto bidirecional, rolagem das tabelas e cópia de código.
2. Confira os seis rótulos do idioma em `navigation` pela ordem de uso. Cobrem campo de busca, consulta de exemplo, mensagem sem resultados, links anterior e próximo e avisos de terceiros. Adicione o idioma a `published` no manifesto. Até lá ele não aparece no seletor offline. Peça a alguém fluente nos dois idiomas que compare instruções, restrições, avisos e valores numéricos. Verificações estruturais não avaliam a qualidade da tradução.
3. Ao alterar rotas ou configurações da API, ative o ambiente virtual da API e gere `routes.md` novamente. O gerador cria a referência para cada idioma publicado. Adicione títulos e descrições traduzidos do novo idioma a `tools/reference.py` antes de publicá-lo. Confira os novos identificadores em todos os idiomas antes de integrar as mudanças.

```sh
python tools/reference.py
python tools/reference.py --check
python tools/docs.py check
python -m unittest discover -s tools/docs_tests
pnpm docs:build
```

## Publique e verifique

Abra `dist/docs/index.html` sem conexão de rede. Busque uma rota da API, troque o idioma da página e avance para o próximo capítulo. Teste o modo escuro e a navegação por teclado. O [fluxo de publicação](releases.md) empacota o manual separadamente. Sincronize também a apresentação do projeto na raiz, a política de segurança e os guias de contribuição.
