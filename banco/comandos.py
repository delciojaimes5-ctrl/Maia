"""
Bus de comandos entre o site, a voz e o hardware.

A API deixa o comando na tabela `comandos` com o estado `pendente`.
O ESP32 (ou a ponte local) vem buscá-lo, passa a `enviado`, executa e
confirma com `executado` ou `falhou`.
"""

import os

from banco.conexao import obter_conexao


COMANDOS_PERMITIDOS = {
    "LAMP1_ON", "LAMP1_OFF",
    "LAMP2_ON", "LAMP2_OFF",
    "LAMP3_ON", "LAMP3_OFF",
    "ALL_ON", "ALL_OFF"
}

DISPOSITIVO_PADRAO = os.getenv("DISPOSITIVO_PADRAO", "esp32-1")
SEGUNDOS_EXPIRACAO = int(os.getenv("COMANDO_EXPIRA_SEGUNDOS", "60"))


def _abrir():
    conexao = obter_conexao()
    return conexao, conexao.cursor(dictionary=True)


def criar_comando(comando, dispositivo=None, origem="api", usuario_id=None):
    """Deixa um comando na fila e devolve {id, estado, criado_em}."""

    if comando not in COMANDOS_PERMITIDOS:
        raise ValueError("Comando inválido.")

    conexao, cursor = _abrir()

    try:
        cursor.execute(
            """
            INSERT INTO comandos (dispositivo, comando, origem, usuario_id)
            VALUES (%s, %s, %s, %s)
            RETURNING id, estado, criado_em::text AS criado_em
            """,
            (dispositivo or DISPOSITIVO_PADRAO, comando, origem, usuario_id)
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


def expirar_pendentes(segundos=None):
    """Comandos `pendente` há demasiado tempo passam a `falhou`.

    Sem isto, uma lâmpada podia acender minutos depois do botão.
    """

    limite = SEGUNDOS_EXPIRACAO if segundos is None else int(segundos)
    conexao, cursor = _abrir()

    try:
        cursor.execute(
            """
            UPDATE comandos
               SET estado = 'falhou', executado_em = now()
             WHERE estado = 'pendente'
               AND criado_em < now() - make_interval(secs => %s)
            RETURNING id
            """,
            (limite,)
        )

        expirados = [linha["id"] for linha in cursor.fetchall()]
        conexao.commit()

        return expirados

    except Exception:
        conexao.rollback()
        raise

    finally:
        cursor.close()
        conexao.close()


def pegar_pendente(dispositivo=None):
    """Reserva o comando `pendente` mais antigo e marca-o `enviado`.

    A escolha e a marcação acontecem na mesma instrução, com
    FOR UPDATE SKIP LOCKED, para dois processos nunca levarem o mesmo.
    """

    alvo = dispositivo or DISPOSITIVO_PADRAO

    expirar_pendentes()

    conexao, cursor = _abrir()

    try:
        cursor.execute(
            """
            WITH proximo AS (
                SELECT id
                  FROM comandos
                 WHERE dispositivo = %s
                   AND estado = 'pendente'
                 ORDER BY id
                 LIMIT 1
                 FOR UPDATE SKIP LOCKED
            )
            UPDATE comandos c
               SET estado = 'enviado', enviado_em = now()
              FROM proximo
             WHERE c.id = proximo.id
            RETURNING c.id, c.comando, c.dispositivo,
                      c.criado_em::text AS criado_em
            """,
            (alvo,)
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


def confirmar_comando(comando_id, ok):
    """Marca `executado` (ok) ou `falhou`. Só aceita comandos `enviado`."""

    estado = "executado" if ok else "falhou"

    conexao, cursor = _abrir()

    try:
        cursor.execute(
            """
            UPDATE comandos
               SET estado = %s, executado_em = now()
             WHERE id = %s
               AND estado = 'enviado'
            RETURNING id, estado, executado_em::text AS executado_em
            """,
            (estado, comando_id)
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


def ultimos_comandos(limite=10, dispositivo=None):
    """Últimos comandos, do mais recente para o mais antigo."""

    conexao, cursor = _abrir()

    try:
        if dispositivo:
            cursor.execute(
                """
                SELECT id, comando, estado, origem, usuario_id,
                       criado_em::text AS criado_em,
                       enviado_em::text AS enviado_em,
                       executado_em::text AS executado_em
                  FROM comandos
                 WHERE dispositivo = %s
                 ORDER BY id DESC
                 LIMIT %s
                """,
                (dispositivo, limite)
            )
        else:
            cursor.execute(
                """
                SELECT id, comando, estado, origem, usuario_id,
                       criado_em::text AS criado_em,
                       enviado_em::text AS enviado_em,
                       executado_em::text AS executado_em
                  FROM comandos
                 ORDER BY id DESC
                 LIMIT %s
                """,
                (limite,)
            )

        return cursor.fetchall()

    finally:
        cursor.close()
        conexao.close()


def estado_lampadas(limite=50):
    """Último estado real de cada lâmpada, mais o que está a caminho.

    `estado` só muda com comandos `executado` — um comando que falhou ou
    que ainda vai na fila não acendeu nada. `a_caminho` mostra o comando
    pendente/enviado mais recente para essa lâmpada.
    """

    comandos = ultimos_comandos(limite=limite)
    lampadas = {}

    for registo in comandos:
        nome = registo["comando"]

        if nome.startswith("ALL_"):
            alvos = ["LAMP1", "LAMP2", "LAMP3"]
        else:
            alvos = [nome.split("_")[0]]

        acao = "ON" if nome.endswith("ON") else "OFF"
        entrada = None

        for alvo in alvos:
            entrada = lampadas.setdefault(
                alvo,
                {"estado": None, "a_caminho": None}
            )

            if registo["estado"] == "executado" and entrada["estado"] is None:
                entrada["estado"] = acao
                entrada["ultimo_comando"] = nome
                entrada["id"] = registo["id"]

            elif (
                registo["estado"] in ("pendente", "enviado")
                and entrada["a_caminho"] is None
            ):
                entrada["a_caminho"] = {
                    "comando": nome,
                    "estado": registo["estado"],
                    "id": registo["id"]
                }

    return {"lampadas": lampadas, "comandos": comandos}
