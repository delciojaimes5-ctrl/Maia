"""
Lâmpadas: o servidor só deixa o comando na fila (tabela `comandos`).
Quem liga/desliga os relés é o ESP32, que vem buscar os comandos por WiFi.
"""

from banco.comandos import COMANDOS_PERMITIDOS, criar_comando


class Lampadas:
    def __init__(self):
        self.comandos_permitidos = set(COMANDOS_PERMITIDOS)

    def enviar_comando(self, comando, origem="painel", usuario_id=None):
        """Deixa o comando na fila e devolve {id, estado, criado_em}."""

        if comando not in self.comandos_permitidos:
            raise ValueError("Comando inválido.")

        return criar_comando(comando, origem=origem, usuario_id=usuario_id)