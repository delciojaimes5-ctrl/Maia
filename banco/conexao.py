"""
Ligação à base de dados.

Antes era MySQL local; agora é o Postgres do Supabase.
Aceita `DB_URL` (connection string do Supabase) ou as variáveis DB_HOST /
DB_PORT / DB_NAME / DB_USER / DB_PASSWORD, para não obrigar a mudar o .env
de quem já corria localmente.

A classe Ligacao existe para o resto do código continuar a escrever
`conexao.cursor(dictionary=True)` e `conexao.commit()` como antes.
"""

import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()


def _construir_dsn():

    url = os.getenv("DB_URL") or os.getenv("DATABASE_URL")

    if url:
        return url

    return (
        f"host={os.getenv('DB_HOST')} "
        f"port={os.getenv('DB_PORT', '5432')} "
        f"dbname={os.getenv('DB_NAME')} "
        f"user={os.getenv('DB_USER')} "
        f"password={os.getenv('DB_PASSWORD')} "
        f"sslmode={os.getenv('DB_SSLMODE', 'require')}"
    )


class Ligacao:
    """Embrulho fino sobre a ligação psycopg para manter a API antiga."""

    def __init__(self, conexao):
        self._conexao = conexao

    def cursor(self, dictionary=False):
        # A base é sempre dicionário: é o que o código já esperava.
        return self._conexao.cursor(row_factory=dict_row)

    def commit(self):
        self._conexao.commit()

    def rollback(self):
        self._conexao.rollback()

    def close(self):
        self._conexao.close()

    def __getattr__(self, nome):
        return getattr(self._conexao, nome)


def obter_conexao():

    return Ligacao(psycopg.connect(_construir_dsn()))
