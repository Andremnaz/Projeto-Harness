"""Ligação ao modelo de IA local (Ollama), por HTTP, só com a biblioteca standard.

O modelo corre no PC (Ollama), não na cloud: não há contas, chaves nem custos, e o código
nunca sai da máquina (ADR 0006). O modelo só recebe texto e devolve texto: nunca corre
comandos nem mexe em ficheiros. Quem decide o que fazer com a resposta é a harness.

Qualquer objeto com o método perguntar(prompt) -> str serve de modelo. Isso permite usar
um ModeloFalso (stub, t5) nos testes, sem precisar do Ollama.
"""

import json
import os
import urllib.error
import urllib.request

# Onde o Ollama está a ouvir. Pode mudar-se com a variável de ambiente OLLAMA_HOST.
OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")


class ErroModelo(Exception):
    """O modelo não está disponível ou deu uma resposta inválida."""


class ModeloOllama:

    def __init__(self, nome, url=OLLAMA_URL, timeout=600):
        self.nome = nome
        self.url = url if url.startswith("http") else f"http://{url}"
        self.timeout = timeout       # em CPU, uma resposta pode demorar minutos

    def _modelos(self):
        """Nomes dos modelos descarregados, ou None se o Ollama não responde."""
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=5) as resposta:
                return {m.get("name") for m in json.load(resposta).get("models", [])}
        except (urllib.error.URLError, OSError, ValueError):
            return None

    def disponivel_servidor(self):
        """True se o Ollama está a correr (com ou sem este modelo)."""
        return self._modelos() is not None

    def disponivel(self):
        """True se o Ollama responde e tem o modelo descarregado."""
        nomes = self._modelos() or set()
        return self.nome in nomes or f"{self.nome}:latest" in nomes

    def perguntar(self, prompt):
        """Envia o prompt e devolve a resposta completa do modelo."""
        pedido = json.dumps({
            "model": self.nome,
            "prompt": prompt,
            "stream": False,                    # resposta inteira de uma vez
            "options": {"temperature": 0},      # menos aleatório: mais reprodutível
        }).encode()
        req = urllib.request.Request(f"{self.url}/api/generate", data=pedido,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resposta:
                return json.load(resposta)["response"]
        except (urllib.error.URLError, OSError, KeyError, ValueError) as erro:
            raise ErroModelo(f"o Ollama não respondeu ({erro}). Está a correr? "
                             f"Experimente: ollama run {self.nome}") from erro


class ModeloFalso:
    """Stub para testes: devolve respostas pré-definidas e guarda os prompts recebidos."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.prompts = []
        self.nome = "falso"

    def disponivel(self):
        return True

    def perguntar(self, prompt):
        self.prompts.append(prompt)
        if not self.respostas:
            return ""
        resposta = self.respostas.pop(0)
        return resposta(prompt) if callable(resposta) else resposta
