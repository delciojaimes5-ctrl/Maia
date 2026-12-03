-- =========================================================
-- Maia — esquema Supabase (Postgres)
-- Correr no SQL Editor do Supabase, de uma só vez.
-- =========================================================

create extension if not exists pgcrypto;

-- ---------------------------------------------------------
-- Utilizadores (a Maiia lê e escreve aqui pelo serviço)
-- Mantém os nomes que o app.py já usa.
-- ---------------------------------------------------------
create table if not exists usuarios (
    id                       bigint generated always as identity primary key,
    nome                     text        not null,
    username                 text        not null unique,
    email                    text        not null unique,
    password_hash            text        not null,
    papel                    text        not null default 'usuario',
    estado                   text        not null default 'ativo',
    consentimento_biometrico boolean     not null default false,
    consentimento_em         timestamptz,
    criado_em                timestamptz not null default now()
);

-- ---------------------------------------------------------
-- Embeddings faciais
-- Mantém-se bytea (128 floats float32), como no MySQL:
-- a comparação é feita em Python, não em SQL.
-- ---------------------------------------------------------
create table if not exists embeddings_faciais (
    id         bigint generated always as identity primary key,
    usuario_id bigint      not null references usuarios(id) on delete cascade,
    modelo     text        not null,
    dimensao   integer     not null,
    embedding  bytea       not null,
    criado_em  timestamptz not null default now()
);

create index if not exists embeddings_faciais_usuario_idx
    on embeddings_faciais (usuario_id, modelo);

-- ---------------------------------------------------------
-- Fila de comandos: a API escreve, o ESP32 vem buscar.
-- Estados: pendente -> enviado -> executado | falhou
-- ---------------------------------------------------------
create table if not exists comandos (
    id           bigint generated always as identity primary key,
    dispositivo  text        not null default 'esp32-1',
    comando      text        not null,
    estado       text        not null default 'pendente'
                 check (estado in ('pendente', 'enviado', 'executado', 'falhou')),
    origem       text,                      -- 'painel', 'voz', 'api'
    usuario_id   bigint,
    detalhe      text,
    criado_em    timestamptz not null default now(),
    enviado_em   timestamptz,
    executado_em timestamptz
);

create index if not exists comandos_fila_idx
    on comandos (dispositivo, estado, id);

-- ---------------------------------------------------------
-- Eventos / logs
-- ---------------------------------------------------------
create table if not exists eventos (
    id         bigint generated always as identity primary key,
    usuario_id bigint references usuarios(id) on delete set null,
    tipo       text        not null,
    detalhe    jsonb,
    criado_em  timestamptz not null default now()
);

-- =========================================================
-- Segurança (RLS)
-- =========================================================
alter table usuarios           enable row level security;
alter table embeddings_faciais enable row level security;
alter table comandos           enable row level security;
alter table eventos            enable row level security;

-- Ninguém acede a estas tabelas por fora: a API chega-lhes pela ligação
-- directa (DB_URL) e o ESP32 fala com a API, não com o Supabase.
-- Por isso não há políticas nem GRANTs para `anon`/`authenticated`.
revoke all on public.usuarios           from anon, authenticated;
revoke all on public.embeddings_faciais from anon, authenticated;
revoke all on public.comandos           from anon, authenticated;
revoke all on public.eventos            from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;

-- =========================================================
-- Nota: o ESP32 já não usa Realtime. Faz polling a
-- GET /api/dispositivo/pendente com o token do dispositivo.
-- =========================================================
