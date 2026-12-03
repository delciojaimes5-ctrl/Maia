# Deploy: Fly + Vercel + Supabase

Três peças, nesta ordem. Nada disto precisa de ser feito à mão nos menus: os
ficheiros de configuração já estão no repo.

```
Site (Vercel)  ──/api/*──▶  API (Fly)  ──▶  Supabase (Postgres)
                                  │
                                  └─ escreve em `comandos` (pendente)
                                          ▼
              ESP32 (polling com DEVICE_TOKEN) ── série ──▶ Arduino Uno
```

---

## 1. Supabase — a base de dados

1. Criar um projecto novo em supabase.com (região `eu-west-1` ou a mais próxima).
2. SQL Editor → colar **todo** o `supabase/schema.sql` → Run.
3. Guardar três valores (Project Settings):
   - **Connection string → URI** (usar a do *pooler*, porta `6543`) → `DB_URL`
   - **API → anon public** → `SUPABASE_ANON_KEY` (vai para o ESP32)
   - **API → service_role** → `SUPABASE_SERVICE_KEY` (só no servidor, nunca no browser)

O `usuarios` e o `embeddings_faciais` ficam fechados à chave pública; só a API
lhes chega.

## 2. Fly — a API

```bash
fly auth login
fly launch --no-deploy --name maia-yl2ska --region jnb
fly secrets set \
  DB_URL="postgresql://..." \
  SUPABASE_URL="https://xxxx.supabase.co" \
  SUPABASE_SERVICE_KEY="eyJ..." \
  GROQ_API_KEY="gsk_..." \
  FLASK_SECRET_KEY="$(openssl rand -hex 32)"
fly deploy
```

O Fly pede um cartão de crédito no registo, mesmo no plano gratuito.

Verificar: `curl https://maia-yl2ska.fly.dev/saude` → `{"estado":"ok","modo":"nuvem"}`

## 3. Vercel — o site

```bash
cd painel
vercel --prod
```

Não leva variáveis de ambiente: o `vercel.json` já encaminha `/api/*` para o Fly.
Se o nome da app no Fly for outro, muda lá o destino.

---

## O que só o dono da conta pode fazer

| Passo | Porquê |
|---|---|
| Criar o projecto no Supabase | É autenticação da tua conta |
| `fly auth login` e o cartão | Idem, e o Fly exige cartão |
| Criar a app na Vercel | Idem |
| Copiar as três chaves | São segredos da tua conta |

Tudo o resto — schema, Dockerfile, `fly.toml`, migração do MySQL, painel — já está feito neste branch.

---

## O que muda em relação ao projecto local

- **MySQL → Postgres.** `banco/conexao.py` usa `DB_URL`; `lastrowid` passou a
  `RETURNING id`; o booleano do consentimento passou a `TRUE`/`FALSE`.
- **Comandos das lâmpadas.** Com `MODO_NUVEM=1`, `POST /api/lampadas` escreve um
  registo na tabela `comandos` e devolve o id. Sem essa variável, continua a ir
  pela porta série como antes.
- **Quem executa o comando.** `ponte_local.py` no PC (USB) ou o ESP32 (WiFi +
  série para o Uno), ambos a ler a mesma tabela `comandos`.
- **Áudio.** `static/audio` no Fly é efémero: os ficheiros regeneram-se a cada
  máquina acordada. Se quiseres histórico de áudio, o passo seguinte é mandá-los
  para o Storage do Supabase.

## Ainda por fazer

- **Firmware do ESP32** — é o próximo passo: WiFi + polling a
  `GET /api/dispositivo/pendente` com `DEVICE_TOKEN`, e UART para o Arduino Uno.
- ~~Listener local~~ — feito: `ponte_local.py`, na raiz do repo. Corre no PC onde
  o Arduino está ligado e leva os comandos do Supabase à porta USB
  (`python ponte_local.py --porta COM3`).
- **Histórico no painel** — `GET /api/estado` já devolve os últimos comandos; o
  `painel/index.html` ainda não os mostra.
- **Cadastro de novos rostos** — as páginas `cadastro.html` e `registo_facial.html`
  continuam a ser Jinja, por isso o registo faz-se no Fly
  (`https://maia-yl2ska.fly.dev/cadastro`), não no site da Vercel.
- **Áudio no Storage** — hoje regenera; se quiseres guardar, é o passo seguinte.
