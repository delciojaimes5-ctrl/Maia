
import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")

_cliente = None


def obter_cliente():
    """Cliente Groq criado à primeira utilização (ver conversar.py)."""

    global _cliente

    if _cliente is None:

        if not API_KEY:
            raise RuntimeError("GROQ_API_KEY não encontrada.")

        _cliente = Groq(api_key=API_KEY)

    return _cliente

MODELO = "whisper-large-v3-turbo"


def transcrever_audio(arquivo):

    if arquivo is None:
        raise ValueError("Nenhum ficheiro de áudio foi recebido.")

    nome = arquivo.filename or "audio.webm"

    extensao = os.path.splitext(nome)[1].lower()

    extensoes_validas = {
        ".webm", ".ogg", ".wav", ".mp3",
        ".m4a", ".mp4", ".mpeg", ".mpga", ".flac"
    }

    if extensao not in extensoes_validas:
        raise ValueError(
            f"Formato de áudio não suportado: {extensao}"
        )

    audio = arquivo.read()

    if not audio:
        raise ValueError("O ficheiro de áudio está vazio.")

    try:
        transcricao = obter_cliente().audio.transcriptions.create(
            file=(nome, audio),
            model=MODELO,
            language="pt",
            response_format="json"
        )

        return transcricao.text.strip()

    except Exception as erro:
        raise RuntimeError(
            f"Erro ao transcrever o áudio: {erro}"
        ) from erro
