# Painel (Vercel)

`index.html` é o frontend da Maiia tal como estava em `templates/`, sem Jinja.
O `vercel.json` faz de proxy para a API que corre no Fly, por isso os pedidos a
`/api/...` funcionam sem alterar uma linha de JavaScript e sem problemas de CORS
nem de cookies (é tudo o mesmo domínio, o do site).

Nota: se o nome da app no Fly deixar de ser `maia-yl2ska`, muda o destino no
`vercel.json`.
