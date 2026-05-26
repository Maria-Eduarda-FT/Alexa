import os
import re
import time
import tempfile
import threading

import pygame
import yt_dlp

_estado = { #  do player
    "tocando": False,
    "pausado": False,
    "titulo": "",
    "thread": None,
    "arq_temp": None
}

# Caminho do FFmpeg — ajuste se necessário no Windows
# No Linux (Raspberry Pi / servidor) geralmente está no PATH
CAMINHO_FFMPEG = os.getenv("CAMINHO_FFMPEG", "")

def _iniciar_pygame():
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=4096)

def _limpar_temp():
    if _estado["arq_temp"]:
        try:
            if os.path.exists(_estado["arq_temp"]):
                os.remove(_estado["arq_temp"])
        except:
            pass
        _estado["arq_temp"] = None

def _tocar_arquivo(caminho, titulo):
    global _estado
    try:
        _iniciar_pygame()
        pygame.mixer.music.load(caminho)
        pygame.mixer.music.play()
        _estado["tocando"] = True
        _estado["pausado"] = False
        _estado["titulo"] = titulo

        while pygame.mixer.music.get_busy():
            time.sleep(0.5)

        _estado["tocando"] = False

    except Exception as erro:
        print(f"[YOUTUBE] Erro ao tocar: {erro}")
        _estado["tocando"] = False


def _baixar_audio(busca):
    """Busca no YouTube e baixa o áudio como MP3."""
    dir_temp = tempfile.gettempdir()
    caminho_saida = os.path.join(dir_temp, "alexa_musica")

    opts = {
        'format': 'bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'outtmpl': caminho_saida,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
    }

    if CAMINHO_FFMPEG:
        opts['ffmpeg_location'] = CAMINHO_FFMPEG

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch1:{busca}", download=True)
            if not info or 'entries' not in info or not info['entries']:
                return None, None

            video = info['entries'][0]
            titulo = video.get('title', busca)
            arq = caminho_saida + ".mp3"

            if os.path.exists(arq):
                return arq, titulo

    except Exception as erro:
        print(f"[YOUTUBE] Erro no download: {erro}")

    return None, None

def _extrair_busca(cmd):
    """Extrai o nome da música do comando de voz."""
    cmd = cmd.lower().strip()

    padroes = [
        r'tocar?\s+(?:a\s+música\s+)?(?:[ao]\s+)?(.+)',
        r'coloca?\s+(?:a\s+música\s+)?(?:[ao]\s+)?(.+)',
        r'toca?\s+(?:[ao]\s+)?(.+)',
        r'quero\s+(?:ouvir\s+)?(?:[ao]\s+)?(.+)',
        r'escutar?\s+(?:[ao]\s+)?(.+)',
        r'ouvir\s+(?:[ao]\s+)?(.+)',
        r'música\s+(.+)',
    ]

    for padrao in padroes:
        match = re.search(padrao, cmd)
        if match:
            musica = match.group(1).strip()
            musica = re.sub(
                r'\s+(por favor|agora|pra mim|primeiro)$', '', musica
            )
            if len(musica) > 2:
                return musica

    return None

# Funções públicas  

def tocar_musica(cmd):
    global _estado
    _iniciar_pygame()

    if _estado["tocando"] or _estado["pausado"]:
        pygame.mixer.music.stop()
        _estado["tocando"] = False
        _estado["pausado"] = False
        time.sleep(0.3)

    _limpar_temp()

    busca = _extrair_busca(cmd) or "músicas populares brasil"
    print(f"[YOUTUBE] Baixando: '{busca}'")
    resultado = {"arq": None, "titulo": None, "pronto": False}
    def _baixar():
        arq, titulo = _baixar_audio(busca)
        resultado["arq"] = arq
        resultado["titulo"] = titulo
        resultado["pronto"] = True

    t = threading.Thread(target=_baixar, daemon=True)
    t.start()
    for _ in range(60):  # aguarda até 30s
        if resultado["pronto"]:
            break
        time.sleep(0.5)

    if not resultado["arq"]:
        return "Não consegui encontrar essa música. Tente novamente."

    _estado["arq_temp"] = resultado["arq"]
    _estado["thread"] = threading.Thread(
        target=_tocar_arquivo,
        args=(resultado["arq"], resultado["titulo"]),
        daemon=True
    )
    _estado["thread"].start()

    titulo = resultado["titulo"]
    titulo_curto = titulo[:50] + "..." if len(titulo) > 50 else titulo
    return f"Tocando {titulo_curto}"


def pausar_musica(cmd):
    _iniciar_pygame()
    if _estado["tocando"] and not _estado["pausado"]:
        pygame.mixer.music.pause()
        _estado["pausado"] = True
        _estado["tocando"] = False
        return "Música pausada."
    elif _estado["pausado"]:
        pygame.mixer.music.unpause()
        _estado["pausado"] = False
        _estado["tocando"] = True
        return "Música retomada."
    return "Nenhuma música está tocando."


def parar_musica(cmd):
    _iniciar_pygame()
    pygame.mixer.music.stop()
    _estado["tocando"] = False
    _estado["pausado"] = False
    _limpar_temp()
    return "Música parada."

def aumentar_volume(cmd):
    _iniciar_pygame()
    vol = min(1.0, pygame.mixer.music.get_volume() + 0.2)
    pygame.mixer.music.set_volume(vol)
    return f"Volume aumentado para {int(vol * 100)} por cento."

def diminuir_volume(cmd):
    _iniciar_pygame()
    vol = max(0.0, pygame.mixer.music.get_volume() - 0.2)
    pygame.mixer.music.set_volume(vol)
    return f"Volume diminuído para {int(vol * 100)} por cento."

def que_musica_toca(cmd):
    if (_estado["tocando"] or _estado["pausado"]) and _estado["titulo"]:
        status = "pausada" if _estado["pausado"] else "tocando"
        return f"Está {status}: {_estado['titulo']}"
    return "Nenhuma música está tocando no momento."