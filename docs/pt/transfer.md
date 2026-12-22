# Importações e ambiente de testes

## Prepare um lote pequeno

Abra `/transfer` em uma sessão de usuário com `content:write`. No WordPress, exporte posts ou páginas no formato WXR em Ferramentas → Exportar. O exemplo em `examples/studio/wordpress-demo.xml` contém dois registros. Ambos viram rascunhos, mesmo que um estivesse publicado no WordPress. Também é possível usar CSV em UTF-8 ou um array JSON.

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

Preencha título, corpo e demais campos obrigatórios do esquema de destino. Cada arquivo deve ter menos de 2 MiB, com no máximo 200 registros, incluindo linhas ignoradas, e 120.000 caracteres por campo. Divida exportações grandes por data.

## Examine a prévia

1. Confira o texto limpo e os endereços. O assistente preserva a formatação básica e remove atributos, scripts, imagens incorporadas e destinos dos links. Restaure mídias e links manualmente. Autores, comentários, agendamentos, credenciais e taxonomias exigem um plano de migração à parte.
2. Resolva conflitos, selecione as linhas desejadas e importe. Confirme os novos registros em Conteúdo, revise as traduções e publique separadamente. Se o destino mudou entre a prévia e a importação, repita a prévia.

## Prepare as alterações selecionadas

Em `/sandbox`, limite a seleção a 1–1.000 registros. Crie uma cópia, edite campos ou blocos, compare os caminhos alterados e visualize. Os serviços conectados do Studio ainda podem exibir dados em tempo real. A cópia cobre o conteúdo selecionado e não serve como backup completo do servidor.

Aprove as alterações, confira os endereços de destino e aplique apenas os itens selecionados com `content:publish`. Os registros publicados são atualizados no site e os rascunhos continuam como rascunhos. Resolva conflitos com a versão atual antes de tentar novamente. Excluir o ambiente de testes não desfaz as alterações aplicadas. Use o [histórico de revisões](content.md) para revertê-las.
