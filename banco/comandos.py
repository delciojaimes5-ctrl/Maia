"""
Bus de comandos entre o site e o hardware.

O painel chama a API, a API escreve aqui um comando pendente, e o ESP32
(ou a Maiia local) está subscrito à tabela por Realtime e executa-o.
"""

from banco.conexao import obter_conexao


COMANDOS_PERMITIDOS = {
    "LAMP1_ON", "LAMP1_OFF",
    "LAMP2_ON", "LAMP2_OFF",
    "LAMP3_ON", "LAMP3_OFF",
    "ALL_ON", "ALL_OFF"
}


def criar_comando(comando, dispositivo="lampadas", origem="api"):
    """Regista um comando pendente e devolve o id."""

    if comando not in COMANDOS_PERMITIDOS:
        raise ValueError("Comando inválido.")

    conexao = obter_conexao()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            INSERT INTO comandos (dispositivo, comando, origem)
            VALUES (%s, %s, %s)
            RETURNING id, estado, criado_em
            """,
            (dispositivo, comando, origem)
        )

        registo = cursor.fetchone()
        conexao.commit()

        return registo

    except Exception:
        conexao.rollback()
        raise

    finally:
        cursor.close()
        conexao.close()


def ultimos_comandos(limite=10, dispositivo="lampadas"):
    """Últimos comandos, para o painel mostrar o estado."""

    conexao = obter_conexao()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, comando, estado, origem, criado_em, executado_em
            FROM comandos
            WHERE dispositivo = %s
            ORDER BY id DESC
            LIMIT %s
            """,
            (dispositivo, limite)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        conexao.close()
