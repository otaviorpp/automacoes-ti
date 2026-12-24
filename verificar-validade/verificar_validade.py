"""Avisa quando o certificado HTTPS ou o domínio de um site está perto de vencer.

    python verificar_validade.py empresa.com.br loja.empresa.com.br:8443
    python verificar_validade.py --arquivo sites.txt

Sai com 0 se está tudo certo, 1 se achou problema e 2 se o comando foi escrito errado.
Só consulta: não renova nem altera nada.
"""
from __future__ import annotations

import argparse
import http.client
import json
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

LISTA_RDAP = "https://data.iana.org/rdap/dns.json"
ESPERA_S = 10
# Finais como com.br e co.uk pertencem ao registro, não a uma empresa.
FINAIS = {"ac", "adv", "blog", "co", "com", "eco", "edu", "gov", "ind", "jus", "leg", "mil", "net", "org"}
ERROS_CERTIFICADO = {
    10: "certificado vencido",
    18: "certificado assinado por ele mesmo",
    19: "emissor do certificado não é confiável",
    20: "emissor desconhecido ou certificado intermediário faltando no servidor",
    62: "certificado é de outro endereço",
    64: "certificado é de outro endereço",
}
SITUACOES_RUINS = {"client hold", "server hold", "redemption period", "pending delete"}


def separar(site: str) -> tuple[str, int]:
    """Aceita empresa.com.br, empresa.com.br:8443 ou https://empresa.com.br/pagina."""
    partes = urlsplit(site if "://" in site else f"//{site}")
    nome = (partes.hostname or "").rstrip(".").encode("idna").decode("ascii")
    if "." not in nome or " " in nome:
        raise ValueError(f"endereço inválido: {site}")
    return nome, partes.port or 443


def ler_certificado(nome: str, porta: int) -> datetime:
    """Conecta como um navegador faria. Certificado que não vale gera SSLCertVerificationError."""
    with socket.create_connection((nome, porta), ESPERA_S) as conexao:
        with ssl.create_default_context().wrap_socket(conexao, server_hostname=nome) as segura:
            fim = ssl.cert_time_to_seconds(segura.getpeercert()["notAfter"])
    return datetime.fromtimestamp(fim, timezone.utc)


def buscar_json(url: str) -> dict | None:
    """Devolve None quando o registro responde que o nome não existe. Tenta de novo uma vez se a rede falhar."""
    pedido = urllib.request.Request(url, headers={"User-Agent": "verificar-validade"})
    for tentativa in (1, 2):
        try:
            with urllib.request.urlopen(pedido, timeout=ESPERA_S) as resposta:
                return json.load(resposta)
        except urllib.error.HTTPError as erro:
            if erro.code == 404:
                return None
            if tentativa == 2:
                raise
        except (OSError, http.client.HTTPException):
            if tentativa == 2:
                raise
        time.sleep(1)


def candidatos(nome: str) -> list[str]:
    """loja.empresa.com.br -> [loja.empresa.com.br, empresa.com.br]"""
    partes = nome.removeprefix("www.").split(".")
    minimo = 3 if len(partes) > 2 and len(partes[-1]) == 2 and partes[-2] in FINAIS else 2
    return [".".join(partes[i:]) for i in range(len(partes) - minimo + 1)]


class Registro:
    """Consulta o vencimento do domínio no registro oficial de cada final, pelo protocolo RDAP."""

    def __init__(self, buscar=buscar_json):
        self.buscar, self.servidores, self.vistos = buscar, None, {}

    def ler(self, nome: str) -> tuple[str, datetime | None, set[str]]:
        """Devolve (domínio, vencimento, situação). Vencimento None: o registro não informa."""
        if self.servidores is None:
            lista = self.buscar(LISTA_RDAP) or {}
            self.servidores = {final: urls[0] for finais, urls in lista.get("services", []) for final in finais}
        opcoes = candidatos(nome)
        servidor = self.servidores.get(nome.rsplit(".", 1)[-1])
        if not servidor:
            return opcoes[-1], None, set()
        for dominio in opcoes:
            if dominio not in self.vistos:
                self.vistos[dominio] = self.buscar(f"{servidor.rstrip('/')}/domain/{dominio}")
            if (dados := self.vistos[dominio]) is None:
                continue
            datas = [e["eventDate"] for e in dados.get("events", []) if e.get("eventAction") == "expiration"]
            fim = datetime.fromisoformat(datas[0]) if datas else None
            if fim and fim.tzinfo is None:
                fim = fim.replace(tzinfo=timezone.utc)
            return (dados.get("ldhName") or dominio).lower(), fim, set(dados.get("status") or [])
        raise LookupError(f"domínio não encontrado no registro: {opcoes[-1]}")


def explicar(erro: Exception) -> str:
    causa = getattr(erro, "reason", erro)
    if isinstance(causa, socket.gaierror):
        return "endereço não encontrado no DNS"
    if isinstance(causa, TimeoutError):
        return f"sem resposta em {ESPERA_S} s"
    if isinstance(causa, ConnectionRefusedError):
        return "conexão recusada"
    return str(erro)


def avaliar(rotulo: str, fim: datetime, limite: int, agora: datetime) -> tuple[str, str | None]:
    dias = (fim - agora).days
    visto = f"{rotulo}: vence em {fim:%d/%m/%Y} ({dias} dias)"
    if fim <= agora:
        return visto, f"{rotulo} venceu em {fim:%d/%m/%Y}"
    return visto, f"{rotulo} vence em {dias} dias, o limite é {limite}" if dias < limite else None


def conferir_certificado(nome: str, porta: int, limite: int, agora: datetime,
                         ler=ler_certificado) -> tuple[str, str | None]:
    try:
        return avaliar("certificado", ler(nome, porta), limite, agora)
    except ssl.SSLCertVerificationError as erro:
        motivo = ERROS_CERTIFICADO.get(erro.verify_code, erro.verify_message)
    except OSError as erro:
        motivo = f"não consegui conferir o certificado: {explicar(erro)}"
    return f"certificado: {motivo}", motivo


def conferir_dominio(nome: str, limite: int, agora: datetime, registro: Registro) -> tuple[str, str | None]:
    try:
        dominio, fim, situacao = registro.ler(nome)
    except LookupError as erro:
        return f"domínio: {erro}", str(erro)
    except (OSError, http.client.HTTPException, ValueError) as erro:
        motivo = f"não consegui consultar o domínio: {explicar(erro)}"
        return f"domínio: {motivo}", motivo
    if ruins := situacao & SITUACOES_RUINS:
        motivo = f"domínio {dominio} suspenso ou em exclusão: {', '.join(sorted(ruins))}"
        return f"domínio: {motivo}", motivo
    if fim is None:
        return f"domínio {dominio}: AVISO, o registro não informa o vencimento, confira no painel de quem vendeu", None
    return avaliar(f"domínio {dominio}", fim, limite, agora)


def ler_lista(arquivo: Path) -> list[str]:
    linhas = (linha.split("#", 1)[0].strip() for linha in arquivo.read_text(encoding="utf-8-sig").splitlines())
    return [linha for linha in linhas if linha]


def main(args: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Avisa quando certificado ou domínio está perto de vencer.")
    ap.add_argument("sites", nargs="*", help="empresa.com.br, empresa.com.br:8443 ou o endereço completo")
    ap.add_argument("--arquivo", type=Path, help="lista com um site por linha; # começa um comentário")
    ap.add_argument("--dias-certificado", type=int, default=14, help="avisar com menos de X dias (padrão 14)")
    ap.add_argument("--dias-dominio", type=int, default=30, help="avisar com menos de X dias (padrão 30)")
    ap.add_argument("--sem-dominio", action="store_true", help="conferir só o certificado")
    a = ap.parse_args(args)
    try:
        sites = a.sites + (ler_lista(a.arquivo) if a.arquivo else [])
        alvos = list(dict.fromkeys(separar(s) for s in sites))
    except (OSError, ValueError) as erro:
        ap.error(str(erro))
    if not alvos:
        ap.error("informe pelo menos um site")

    agora, registro, total = datetime.now(timezone.utc), Registro(), 0
    with ThreadPoolExecutor(8) as grupo:
        certificados = list(grupo.map(lambda x: conferir_certificado(*x, a.dias_certificado, agora), alvos))
    for (nome, porta), certificado in zip(alvos, certificados):
        achados = [certificado]
        if not a.sem_dominio:
            achados.append(conferir_dominio(nome, a.dias_dominio, agora, registro))
        print(nome if porta == 443 else f"{nome}:{porta}")
        for visto, problema in achados:
            if not problema or problema not in visto:
                print(f"  {visto}")
        for _, problema in achados:
            if problema:
                total += 1
                print(f"  PROBLEMA: {problema}")
    print("RESULTADO: " + (f"{total} problema(s)" if total else "tudo certo"))
    return 1 if total else 0


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(errors="replace")
    sys.exit(main())
