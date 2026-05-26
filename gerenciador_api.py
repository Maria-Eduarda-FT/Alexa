import importlib
import os
import json
import sys
import urllib.request
import urllib.error


class GerenciadorAPI:
    def __init__(self):
        dir_atual = os.path.dirname(os.path.abspath(__file__))
        caminho_config = os.path.join(dir_atual, "comandos.json")

        if dir_atual not in sys.path:
            sys.path.append(dir_atual)

        # ── Configuração do Gateway 
        # Troque pelo IP do servidor do núcleo quando for para produção
        self.url_gateway = os.getenv("URL_GATEWAY", "http://localhost:3000/perguntar")
        self.chave_api = os.getenv("CHAVE_API_GATEWAY", "")
        self.timeout_gateway = 30

        # ── Carregar comandos fixos 
        try:
            with open(caminho_config, "r", encoding="utf-8") as arq:
                self.comandos = json.load(arq)
            print(f"[OK] {len(self.comandos)} comandos carregados")
        except FileNotFoundError:
            print(f"[AVISO] comandos.json não encontrado em: {caminho_config}")
            self.comandos = {}
        except json.JSONDecodeError as erro:
            print(f"[ERRO] Formato inválido no comandos.json: {erro}")
            self.comandos = {}

    def buscar_funcao(self, cmd): 
       # Se não encontrar comando fixo, retorna o fallback do gateway de IA. 
        cmd_lower = cmd.lower().strip()
        for chave in self.comandos:
            if self._bate_comando(chave, cmd_lower):
                cfg = self.comandos[chave]
                nome_modulo = cfg["api"]
                nome_funcao = cfg["function"]

                try:
                    modulo = importlib.import_module(f"apis.{nome_modulo}")
                    funcao = getattr(modulo, nome_funcao)
                    print(f"[API] '{cmd}' → {nome_modulo}.{nome_funcao}")
                    return funcao, cmd

                except ImportError as erro:
                    print(f"[ERRO] Importando apis.{nome_modulo}: {erro}")
                    continue
                except AttributeError as erro:
                    print(f"[ERRO] Função {nome_funcao} não existe em {nome_modulo}: {erro}")
                    continue
                except Exception as erro:
                    print(f"[ERRO] Carregando {nome_modulo}.{nome_funcao}: {erro}")
                    continue

        # Nenhum comando fixo encontrado — usa gateway de IA
        print(f"[GATEWAY] Enviando ao gateway de IA: '{cmd}'")
        return self._chamar_gateway, cmd

    def _chamar_gateway(self, cmd):
        try:
            corpo = json.dumps({"comando": cmd}).encode("utf-8")
            cabecalhos = {"Content-Type": "application/json"}

            if self.chave_api:
                cabecalhos["x-api-key"] = self.chave_api

            req = urllib.request.Request(
                self.url_gateway,
                data=corpo,
                headers=cabecalhos,
                method="POST"
            )

            with urllib.request.urlopen(req, timeout=self.timeout_gateway) as resp:
                resultado = json.loads(resp.read().decode("utf-8"))
                resposta = resultado.get("resposta", "").strip()

                if resposta:
                    print(f"[GATEWAY] Resposta: {resposta}")
                    return resposta
                else:
                    return "Recebi uma resposta vazia do servidor de IA."

        except urllib.error.URLError:
            print("[GATEWAY] Servidor não encontrado.")
            return "Não consegui conectar ao servidor de inteligência artificial."
        except Exception as erro:
            print(f"[GATEWAY] Erro inesperado: {erro}")
            return "Ocorreu um erro ao consultar a inteligência artificial."

    def _bate_comando(self, chave, cmd):
        """Verifica se todas as palavras da chave estão no comando."""
        palavras = chave.lower().split()
        if len(palavras) == 1:
            return palavras[0] in cmd
        return all(p in cmd for p in palavras)

    def listar_comandos(self):
        print("\n" + "="*60)
        print("COMANDOS CONFIGURADOS")
        print("="*60)
        for chave, cfg in self.comandos.items():
            print(f"  '{chave}' → {cfg['api']}.{cfg['function']}")
        print("="*60 + "\n")

    def testar_gateway(self):
        print("[TESTE] Testando gateway...")
        resposta = self._chamar_gateway("olá, você está funcionando?")
        print(f"[TESTE] Resposta: {resposta}")
        return resposta