import sys
import os
import re
import time
import queue
import threading
import tempfile

import speech_recognition as sr
import pygame
from gtts import gTTS

from gerenciador_api import GerenciadorAPI

# ── Encoding para Windows (ignorado no Linux) 
if sys.platform.startswith('win'):
    try:
        os.system('chcp 65001 > nul')
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except: pass


class Assistente:
    def __init__(self):
        self.reconhecedor = sr.Recognizer()
        self.reconhecedor.pause_threshold = 1.5
        self.reconhecedor.phrase_threshold = 0.3

        self.gerenciador = GerenciadorAPI()
        self.ativa = False
        self.nome = "alexa"

        self.fila_fala = queue.Queue()
        self.tts_ativa = False
        self.thread_tts = None

        self.palavras_ativadoras = [
            'alexa', 'alexia', 'alexis', 'alex',
            'aleksa', 'ale', 'alequisia', 'alequisa'
        ]

        self.palavras_transicao = [
            'por favor', 'pode', 'você pode', 'me', 'ajuda',
            'a', 'o que', 'quando', 'onde', 'porque', 'qual',
            'quem', 'me diga', 'diga para mim', 'quero que', 'preciso que'
        ]

        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=4096)
        self._iniciar_thread_tts()

    def _iniciar_thread_tts(self):
        self.tts_ativa = True
        self.thread_tts = threading.Thread(
            target=self._loop_tts, daemon=True
        )
        self.thread_tts.start()

    def _loop_tts(self):
        while self.tts_ativa:
            try:
                texto = self.fila_fala.get(timeout=1)
                if texto is None:
                    break
                print(f"[TTS] Falando: {texto}")
                self._sintetizar_voz(texto)
                time.sleep(0.2)
            except queue.Empty:
                continue
            except Exception as erro:
                print(f"[ERRO TTS] {erro}")
                time.sleep(1)

    def _sintetizar_voz(self, texto):
        """Gera áudio com gTTS e toca via pygame."""
        try:
            tts = gTTS(text=texto, lang='pt-br', slow=False)
            arq = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
            caminho = arq.name
            arq.close()

            tts.save(caminho)
            pygame.mixer.music.load(caminho)
            pygame.mixer.music.play()

            while pygame.mixer.music.get_busy():
                time.sleep(0.1)

            pygame.mixer.music.unload()
            try:
                os.remove(caminho)
            except: pass

        except Exception as erro:
            print(f"[ERRO TTS] {erro}")

    def falar(self, texto):
        """Adiciona texto à fila de fala."""
        if not texto:
            return
        print(f"[ASSISTENTE] {texto}")
        self.fila_fala.put(texto)

    def falar_imediato(self, texto):
        """Fala imediatamente sem fila (para mensagens de inicialização)."""
        print(f"[ASSISTENTE] {texto}")
        self._sintetizar_voz(texto)

    def _perguntar_ia(self, comando): 
        try:
            import requests
            resposta = requests.post(
                "http://10.64.49.85/alexa/perguntar",
                headers={"x-api-key": "SUA_CHAVE_AQUI"},
                json={"comando": comando},
                timeout=30
            )
            return resposta.json().get("resposta", "Não obtive resposta da IA.")
        except Exception as erro:
            print(f"[ERRO IA] {erro}")
            return "Não consegui conectar com a inteligência artificial."
    
    # ── Microfone 

    def ouvir(self): 
        try:
            with sr.Microphone() as fonte:
                print("[STATUS] Ouvindo...")
                self.reconhecedor.adjust_for_ambient_noise(fonte, duration=0.3)
                audio = self.reconhecedor.listen(
                    fonte, timeout=7, phrase_time_limit=15
                )
                print("[STATUS] Processando...")
                texto = self.reconhecedor.recognize_google(
                    audio, language="pt-BR"
                ).lower()
                print(f"[VOZ] Você disse: {texto}")
                return texto

        except sr.WaitTimeoutError:
            print("[INFO] Nenhum comando detectado")
        except sr.UnknownValueError:
            print("[INFO] Não entendi o que foi dito")
        except sr.RequestError as erro:
            print(f"[ERRO] Reconhecimento de voz: {erro}")
        except Exception as erro:
            print(f"[ERRO] Microfone: {erro}")

        return None

    # ── Processamento de Comandos 

    def extrair_comando(self, frase):
        """Remove o nome da assistente e palavras de transição da frase."""
        if not frase: return None

        frase = frase.lower().strip()
        padrao = r'\b(' + '|'.join(self.palavras_ativadoras) + r')\b'
        match = re.search(padrao, frase)

        if not match:
            print(f"[IGNORADO] Sem nome da assistente: '{frase}'")
            return None

        cmd = frase[match.end():].strip()
        cmd = re.sub(r'^[,.:;!?\-]+', '', cmd).strip()

        for palavra in self.palavras_transicao:
            if cmd.startswith(palavra + ' '):
                cmd = cmd[len(palavra):].strip()
                break
            elif cmd == palavra:
                cmd = ''; break

        if not cmd:
            cmd = "como posso ajudar"

        print(f"[COMANDO] '{frase}' → '{cmd}'")
        return cmd

    def processar(self, cmd):
        """Executa o comando e fala a resposta."""
        if not cmd:
            return

        print(f"[PROCESSANDO] {cmd}")

        # Comandos internos
        if any(p in cmd for p in ["desligar", "tchau", "encerrar"]):
            self.falar("Desligando. Até logo!")
            return "desligar"

        if any(p in cmd for p in ["obrigado", "obrigada"]):
            self.falar("De nada! Estou aqui para ajudar.")
            return

        if "como você está" in cmd:
            self.falar("Estou funcionando perfeitamente!")
            return

        if "seu nome" in cmd:
            self.falar("Eu sou a Alexa, sua assistente pessoal!")
            return

        if cmd == "como posso ajudar" or "ajuda" in cmd:
            self._mostrar_ajuda()
            self.falar("Mostrei os comandos disponíveis no terminal.")
            return

        # Delega ao gerenciador de APIs
        funcao, _ = self.gerenciador.buscar_funcao(cmd)
        if funcao:
            try:
                resposta = funcao(cmd)
                if resposta:
                    self.falar(resposta)
                else:
                    self.falar("Comando executado.")
            except Exception as erro:
                print(f"[ERRO] Executando função: {erro}")
                self.falar("Ocorreu um erro ao processar o comando.")
        else:
            print(f"[IA] Enviando para Ollama: {cmd}")
            resposta = self._perguntar_ia(cmd)
            self.falar(resposta)

    def _mostrar_ajuda(self):
        print("\n" + "="*50)
        print("COMANDOS DISPONÍVEIS — ALEXA")
        print("="*50)
        print("  Música:  'Alexa, toca [nome da música]'")
        print("  Clima:   'Alexa, como está o tempo?'")
        print("  Horas:   'Alexa, que horas são?'")
        print("  Data:    'Alexa, que dia é hoje?'")
        print("  Volume:  'Alexa, aumentar/diminuir volume'")
        print("  Pausa:   'Alexa, pausar música'")
        print("  Parar:   'Alexa, parar música'")
        print("-"*50)
        print("  Especiais: ajuda, desligar, tchau")
        print("="*50 + "\n")

    # ── Loop Principal 

    def iniciar(self):
        self.ativa = True
        self.falar_imediato(
            f"Assistente {self.nome.title()} ativada! "
            f"Diga '{self.nome.title()}' seguido do seu comando."
        )

        contador = 0
        while self.ativa:
            try:
                frase = self.ouvir()
                if frase:
                    cmd = self.extrair_comando(frase)
                    if cmd:
                        contador += 1
                        print(f"[COMANDO #{contador}]")
                        resultado = self.processar(cmd)
                        if resultado == "desligar":
                            self.ativa = False
                            break

                time.sleep(0.1)

            except KeyboardInterrupt:
                print("\n[INFO] Interrompido pelo usuário")
                break
            except Exception as erro:
                print(f"[ERRO] Loop principal: {erro}")
                time.sleep(1)

        self.parar()

    def parar(self):
        print("[INFO] Parando assistente...")
        self.ativa = False
        self.tts_ativa = False
        self.fila_fala.put(None)

        if self.thread_tts and self.thread_tts.is_alive():
            self.thread_tts.join(timeout=2)

        try:
            pygame.mixer.quit()
        except:
            pass

        print("[INFO] Assistente encerrada.")


# ── Entrada 

def main():
    assistente = None
    try:
        print("[INICIANDO] Assistente de Voz Alexa...")
        assistente = Assistente()

        print("\n" + "="*50)
        print("  ASSISTENTE ALEXA ATIVADA")
        print("="*50)
        print("  Ctrl+C          → parar")
        print("  'Alexa, ajuda'  → ver comandos")
        print("  'Alexa, tchau'  → encerrar")
        print("="*50 + "\n")

        assistente.iniciar()

    except KeyboardInterrupt:
        print("\n[INFO] Interrompido pelo usuário")
    except Exception as erro:
        print(f"[ERRO FATAL] {erro}")
        import traceback
        traceback.print_exc()
    finally:
        if assistente:
            assistente.parar()
        print("[INFO] Até logo!")


if __name__ == "__main__":
    main()