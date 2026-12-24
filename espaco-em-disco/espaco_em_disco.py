"""Avisa quando um disco está perto de encher e estima em quantos dias isso acontece.

    python espaco_em_disco.py C:\\ D:\\ --min-livre 15 --historico leituras.jsonl

Sai com 0 se está tudo certo, 1 se achou problema e 2 se o comando foi escrito errado.
Não apaga nada. Só grava o arquivo de histórico, se ele for pedido.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

GB = 1024 ** 3
DIA = 86400
JANELA_DIAS = 14     # leituras mais antigas não entram na estimativa
MINIMO_DIAS = 1      # com menos que isso, a estimativa seria chute


def ler_historico(arquivo: Path) -> list[dict]:
    """Leituras anteriores. Linha estragada é ignorada."""
    if not arquivo.exists():
        return []
    leituras = []
    for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(linha)
            leituras.append({"disco": str(r["disco"]), "quando": float(r["quando"]), "usado": int(r["usado"])})
        except (ValueError, KeyError, TypeError):
            continue
    return leituras


def dias_ate_encher(leituras: list[dict], usado: int, livre: int, agora: float) -> float | None:
    """Reta que melhor passa pelas leituras recentes. None se faltam dados ou se o uso não cresce."""
    pontos = [((r["quando"] - agora) / DIA, r["usado"]) for r in leituras
              if 0 < agora - r["quando"] <= JANELA_DIAS * DIA] + [(0.0, usado)]
    if len(pontos) < 3 or -min(x for x, _ in pontos) < MINIMO_DIAS:
        return None
    mx, my = sum(x for x, _ in pontos) / len(pontos), sum(y for _, y in pontos) / len(pontos)
    por_dia = sum((x - mx) * (y - my) for x, y in pontos) / sum((x - mx) ** 2 for x, _ in pontos)
    return livre / por_dia if por_dia > 0 else None


def conferir(disco: str, min_livre: float, min_gb: float, min_dias: float, leituras: list[dict],
             agora: float, medir=shutil.disk_usage) -> tuple[str, list[str], int | None]:
    """Devolve (o que foi visto, problemas, bytes usados)."""
    try:
        total, usado, livre = medir(disco)
    except OSError as erro:
        return f"{disco}: não consegui ler", [f"{disco}: não consegui ler: {erro.strerror or erro}"], None
    if not total:
        return f"{disco}: tamanho zero", [f"{disco}: o sistema informou tamanho zero"], None
    pct, gb = 100 * livre / total, livre / GB
    dias = dias_ate_encher([r for r in leituras if r["disco"] == disco], usado, livre, agora)
    visto = f"{disco}: {gb:.1f} GB livres de {total / GB:.1f} GB ({pct:.0f}%)"
    problemas = []
    if pct < min_livre:
        problemas.append(f"{disco}: {pct:.1f}% livre, o mínimo é {min_livre:g}%")
    if gb < min_gb:
        problemas.append(f"{disco}: {gb:.1f} GB livres, o mínimo é {min_gb:g} GB")
    if dias is not None:
        visto += f", enche em cerca de {dias:.0f} dias no ritmo atual"
        if dias < min_dias:
            problemas.append(f"{disco}: enche em cerca de {dias:.1f} dias, o mínimo é {min_dias:g}")
    return visto, problemas, usado


def main(args: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Confere o espaço livre dos discos.")
    ap.add_argument("discos", nargs="+", help="unidades ou pastas, por exemplo C:\\ ou /var")
    ap.add_argument("--min-livre", type=float, default=15, help="mínimo livre em %% (padrão 15)")
    ap.add_argument("--min-gb", type=float, default=0, help="mínimo livre em GB (padrão 0)")
    ap.add_argument("--min-dias", type=float, default=7, help="avisa se for encher antes disso (padrão 7)")
    ap.add_argument("--historico", type=Path, help="arquivo onde guardar as leituras; liga a estimativa")
    a = ap.parse_args(args)
    agora, problemas, novas = time.time(), [], []
    leituras = ler_historico(a.historico) if a.historico else []
    for disco in dict.fromkeys(a.discos):
        visto, achados, usado = conferir(disco, a.min_livre, a.min_gb, a.min_dias, leituras, agora)
        print(visto)
        problemas += achados
        if usado is not None:
            novas.append({"disco": disco, "quando": round(agora), "usado": usado})
    if a.historico and novas:
        try:
            a.historico.parent.mkdir(parents=True, exist_ok=True)
            with a.historico.open("a", encoding="utf-8") as f:
                f.writelines(json.dumps(n, ensure_ascii=False) + "\n" for n in novas)
        except OSError as erro:
            problemas.append(f"não consegui gravar o histórico: {erro.strerror or erro}")
    for linha in problemas:
        print(f"PROBLEMA: {linha}")
    print("RESULTADO: " + ("com problema" if problemas else "tudo certo"))
    return 1 if problemas else 0


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(errors="replace")
    sys.exit(main())
