"""Confere se a cópia mais nova de uma pasta é recente, tem tamanho normal e abre sem erro.

    python conferir_backup.py E:\\backup --padrao "*.zip" --max-horas 26

Sai com 0 se está tudo certo, 1 se achou problema e 2 se o comando foi escrito errado.
Só lê: não apaga, não move e não altera nenhuma cópia.
"""
from __future__ import annotations

import argparse
import gzip
import sys
import tarfile
import time
import zipfile
import zlib
from pathlib import Path

BLOCO = 1024 * 1024
FUTURO_ACEITO_S = 300


def testar_abertura(arquivo: Path) -> tuple[bool | None, str]:
    """Lê o arquivo inteiro. True abre, False está quebrado, None quando não dá para conferir."""
    nome = arquivo.name.lower()
    try:
        if nome.endswith(".zip"):
            with zipfile.ZipFile(arquivo) as z:
                if any(i.flag_bits & 0x1 for i in z.infolist()):
                    return None, "arquivo com senha, conteúdo não conferido"
                ruim = z.testzip()
                return (False, f"item danificado: {ruim}") if ruim else (True, "abre sem erro")
        if nome.endswith((".tar", ".tar.gz", ".tgz")):
            with tarfile.open(arquivo) as t:
                for item in t:
                    if item.isfile():
                        dados = t.extractfile(item)
                        while dados.read(BLOCO):
                            pass
            if nome.endswith(".tar"):
                return True, "abre sem erro"
        if nome.endswith((".gz", ".tgz")):  # o gzip confere a soma no fim do arquivo
            with gzip.open(arquivo) as g:
                while g.read(BLOCO):
                    pass
            return True, "abre sem erro"
    except (zipfile.BadZipFile, tarfile.TarError, zlib.error, EOFError, OSError) as erro:
        return False, f"não abre: {erro}"
    except (NotImplementedError, RuntimeError) as erro:
        return None, f"compactação não reconhecida: {erro}"
    return None, "formato sem conferência de conteúdo"


def conferir(pasta: Path, padrao: str, max_horas: float, min_bytes: int, queda_max: float,
             agora: float | None = None) -> tuple[list[str], list[str]]:
    """Devolve (o que foi visto, problemas)."""
    agora = time.time() if agora is None else agora
    if not pasta.is_dir():
        return [], [f"pasta não encontrada ou fora do ar: {pasta}"]
    copias = sorted((a for a in pasta.glob(padrao) if a.is_file()), key=lambda a: a.stat().st_mtime)
    if not copias:
        return [], [f"nenhuma cópia {padrao} em {pasta}"]

    nova, problemas = copias[-1], []
    info = nova.stat()
    horas = (agora - info.st_mtime) / 3600
    visto = [f"cópia mais nova: {nova.name}", f"idade: {horas:.1f} h", f"tamanho: {info.st_size / BLOCO:.2f} MB"]

    if info.st_mtime - agora > FUTURO_ACEITO_S:
        problemas.append("a data da cópia está no futuro, confira o relógio")
    elif horas > max_horas:
        problemas.append(f"cópia velha: {horas:.1f} h, o limite é {max_horas:g} h")
    if info.st_size < min_bytes or info.st_size == 0:
        problemas.append(f"cópia menor que o mínimo: {info.st_size} bytes")
    if len(copias) > 1 and (antes := copias[-2].stat().st_size):
        queda = 100 * (antes - info.st_size) / antes
        if queda > queda_max:
            problemas.append(f"encolheu {queda:.0f}% em relação a {copias[-2].name}")

    abre, detalhe = testar_abertura(nova)
    visto.append(f"conteúdo: {detalhe}")
    if abre is False:
        problemas.append(detalhe)
    return visto, problemas


def main(args: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Confere a cópia de segurança mais nova de uma pasta.")
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--padrao", default="*", help='nomes a conferir, por exemplo "*.zip" (padrão: todos)')
    ap.add_argument("--max-horas", type=float, default=26, help="idade máxima em horas (padrão 26)")
    ap.add_argument("--min-mb", type=float, default=0, help="tamanho mínimo em MB")
    ap.add_argument("--queda-max", type=float, default=50, help="queda aceita em %% sobre a cópia anterior (padrão 50)")
    a = ap.parse_args(args)
    visto, problemas = conferir(a.pasta, a.padrao, a.max_horas, int(a.min_mb * BLOCO), a.queda_max)
    for linha in visto:
        print(linha)
    for linha in problemas:
        print(f"PROBLEMA: {linha}")
    print("RESULTADO: " + ("com problema" if problemas else "tudo certo"))
    return 1 if problemas else 0


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(errors="replace")
    sys.exit(main())
