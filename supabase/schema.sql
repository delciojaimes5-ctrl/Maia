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
-- Bus de comandos: o painel (via API) escreve, o ESP32 lê.
-- Com Realtime ligado, o ESP32 reage em menos de 1 segundo.
-- ---------------------------------------------------------
create table if not exists comandos (
    id           bigint generated always as identity primary key,
    dispositivo  text        not null default 'lampadas',
    comando      text        not null,
    estado       text        not null default 'pendente'
                 check (estado in ('pendente', 'executado', 'erro')),
    origem       text,                      -- 'painel', 'voz', 'api'
    detalhe      text,
    criado_em    timestamptz not null default now(),
    executado_em timestamptz
);

create index if not exists comandos_pendentes_idx
    on comandos (dispositivo, criado_em desc)
    where estado = 'pendente';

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

-- A API (service_role) passa por cima do RLS; não precisa de política.
-- O painel e o ESP32 usam a chave anon e só podem o que está abaixo.

-- O ESP32 lê os comandos pendentes...
drop policy if exists comandos_leitura_dispositivo on comandos;
create policy comandos_leitura_dispositivo
    on comandos for select
    to anon
    using (true);

-- ...e só pode fechar um comando que estava pendente.
drop policy if exists comandos_fecho_dispositivo on comandos;
create policy comandos_fecho_dispositivo
    on comandos for update
    to anon
    using (estado = 'pendente')
    with check (estado in ('executado', 'erro'));

-- O ESP32 pode registar eventos.
drop policy if exists eventos_escrita_dispositivo on eventos;
create policy eventos_escrita_dispositivo
    on eventos for insert
    to anon
    with check (true);

-- usuarios e embeddings_faciais: sem políticas para anon, ficam inacessíveis
-- pela chave pública. Só a API (service_role) lhes chega.

-- =========================================================
-- Realtime na tabela de comandos
-- =========================================================
do $$
begin
    if not exists (
        select 1 from pg_publication_tables
        where pubname = 'supabase_realtime' and tablename = 'comandos'
    ) then
        alter publication supabase_realtime add table comandos;
    end if;
end $$;
