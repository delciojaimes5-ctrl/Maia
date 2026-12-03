"""
Ponte local: leva os comandos do site até ao Arduino ligado por USB.

O site escreve os comandos na tabela `comandos` do Supabase. Nada no servidor
do Fly consegue tocar na tua porta USB, por isso é preciso um pequeno programa
a correr no computador onde o Arduino está ligado — é este.

Uso
---
    python ponte_local.py                    # deteta /dev/ttyACM0
    python ponte_local.py --porta COM3       # Windows
    python ponte_local.py --porta /dev/ttyACM0 --intervalo 0.5

Precisa, no `.env` deste computador, da mesma `DB_URL` que está no Fly
(Supabase → Settings → Database → Connection string → URI, porta 5432).

Enquanto isto estiver a correr, os botões do site e os comandos por voz
chegam ao Arduino em menos de um segundo. Quando o ESP32 entrar, ele faz
este mesmo trabalho e este programa deixa de ser necessário.
"""

import argparse
import time

from banco.conexao import obter_conexao
from dispositivos.arduino import Arduino


def listar_portas():
    """Devolve as portas serie que o sistema ve, para ajudar a escolher."""

    try:
        from serial.tools import list_ports

        return [f"{p.device} ({p.description})" for p in list_ports.comports()]

    except Exception:
        return []


def mostrar_portas():
    portas = listar_portas()

    if portas:
        print("[ponte] portas que o sistema ve:")
        for porta in portas:
            print(f"[ponte]   {porta}")
    else:
        print("[ponte] nenhuma porta serie encontrada — o Arduino esta ligado?")


def pegar_comando(cursor):
    """Reserva o comando pendente mais antigo e marca-o `enviado`."""

    cursor.execute(
        """
        SELECT id, comando
        FROM comandos
        WHERE dispositivo = 'esp32-1' AND estado = 'pendente'
        ORDER BY id
        LIMIT 1
        FOR UPDATE SKIP LOCKED
        """
    )

    registo = cursor.fetchone()

    if registo is not None:
        cursor.execute(
            """
            UPDATE comandos
               SET estado = 'enviado', enviado_em = now()
             WHERE id = %s
            """,
            (registo["id"],)
        )

    return registo


def fechar_comando(conexao, cursor, comando_id, estado, detalhe=None):
    cursor.execute(
        """
        UPDATE comandos
        SET estado = %s, executado_em = now(), detalhe = %s
        WHERE id = %s
        """,
        (estado, detalhe, comando_id),
    )
    conexao.commit()


def main():
    parser = argparse.ArgumentParser(description="Ponte entre o Supabase e o Arduino.")
    parser.add_argument("--porta", default="/dev/ttyACM0", help="porta série do Arduino")
    parser.add_argument("--intervalo", type=float, default=1.0, help="segundos entre consultas")
    argumentos = parser.parse_args()

    arduino = Arduino(porta=argumentos.porta)

    print(f"[ponte] Arduino em {argumentos.porta}. A espera de comandos do site...")
    print("[ponte] Ctrl+C para parar.")
    mostrar_portas()

    conexao = None
    cursor = None

    while True:

        try:
            if conexao is None:
                conexao = obter_conexao()
                cursor = conexao.cursor(dictionary=True)

            registo = pegar_comando(cursor)

            if registo is None:
                # Sem nada pendente: fecha a transacao e espera.
                conexao.commit()
                time.sleep(argumentos.intervalo)
                continue

            comando_id = registo["id"]
            comando = registo["comando"]

            print(f"[ponte] comando #{comando_id}: {comando}")

            try:
                resposta = arduino.enviar_serial(comando)
                fechar_comando(conexao, cursor, comando_id, "executado", str(resposta))
                print(f"[ponte] ok: {resposta}")

            except Exception as erro:
                fechar_comando(conexao, cursor, comando_id, "falhou", str(erro)[:300])
                print(f"[ponte] falhou: {erro}")
                mostrar_portas()

        except KeyboardInterrupt:
            break

        except Exception as erro:
            print(f"[ponte] sem ligacao: {erro}")
            print("[ponte] confirma a linha DB_URL no .env (a mesma connection string do Supabase).")
            try:
                if cursor is not None:
                    cursor.close()
                if conexao is not None:
                    conexao.close()
            except Exception:
                pass
            conexao = None
            cursor = None
            time.sleep(3)

    print("\n[ponte] a fechar.")
    arduino.fechar()
