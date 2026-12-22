# Mídia e comentários

## Prepare e organize os arquivos

1. Abra `/media` e envie uma imagem que você possa redistribuir. Abra a prévia para editar o texto alternativo e o ponto focal. Descreva a informação transmitida pela imagem e confira o recorte no tema.
2. Crie uma pasta para armazenamento e coleções para reutilização. Um arquivo pode estar em no máximo uma pasta e em várias coleções. O envio com um grupo selecionado adiciona o arquivo a esse grupo. Excluir o grupo preserva os arquivos.
3. Filtre por nome, texto alternativo ou legenda. Selecione até 20 arquivos editáveis para uma ação em lote. Mudar de página ou filtro limpa a seleção. As mudanças de pasta preservam as URLs públicas existentes.

## Duplicatas e variantes

O filtro de duplicatas compara os bytes originais. Imagens recodificadas podem parecer idênticas e ter assinaturas diferentes. Confira as referências em páginas existentes antes de excluir uma cópia. As variantes WebP são geradas em segundo plano. Faça backup da pasta de uploads e execute o comando a seguir em `core/api` para imagens antigas.

```sh
python scripts/generate_media_variants.py
```

Se uma imagem antiga retornar 404, confira `UPLOADS_DIR` e o caminho do proxy `/uploads/`. Revise a transferência proposta com `python scripts/migrate_uploads.py --dry-run` antes de mover os arquivos antigos.

## Modere os comentários dos leitores

Ative `commentsEnabled` nas configurações do site e abra uma postagem publicada no Default. Envie um comentário de teste em uma janela anônima. Um moderador com `comments:moderate` o revisa antes da exibição pública. Confira se os comentários pendentes permanecem ocultos. Mantenha as discussões internas sobre campos no [fluxo editorial](content.md).
