import contextlib
import gzip
import io
import os
import random
import tarfile
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

from conferir_backup import conferir, main

AGORA = time.time()
DADOS = random.Random(1).randbytes(200_000)


class Conferencia(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pasta = Path(t.name)

    def criar(self, nome, horas=1.0, dados=DADOS):
        arq = self.pasta / nome
        if nome.endswith(".zip"):
            with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("banco.sql", dados)
        elif nome.endswith((".tar.gz", ".tgz", ".tar")):
            with tarfile.open(arq, "w" if nome.endswith(".tar") else "w:gz") as t:
                item = tarfile.TarInfo("banco.sql")
                item.size = len(dados)
                t.addfile(item, io.BytesIO(dados))
        elif nome.endswith(".gz"):
            arq.write_bytes(gzip.compress(dados))
        else:
            arq.write_bytes(dados)
        self.datar(arq, horas)
        return arq

    def datar(self, arq, horas):
        os.utime(arq, (AGORA - horas * 3600,) * 2)

    def problemas(self, padrao="*", max_horas=26, min_bytes=0, queda=50):
        return conferir(self.pasta, padrao, max_horas, min_bytes, queda, AGORA)[1]

    def test_formatos_bons(self):
        for nome in ("a.zip", "a.tar.gz", "a.tgz", "a.tar", "a.sql.gz", "a.bak"):
            with self.subTest(nome):
                self.criar(nome)
                self.assertEqual(self.problemas(padrao=nome), [])

    def test_arquivo_cortado(self):
        for nome in ("b.zip", "b.tar.gz", "b.tgz", "b.tar", "b.sql.gz"):
            with self.subTest(nome):
                arq = self.criar(nome)
                arq.write_bytes(arq.read_bytes()[: arq.stat().st_size // 2])
                self.datar(arq, 1)
                self.assertTrue(self.problemas(padrao=nome))

    def test_conteudo_trocado_no_meio(self):
        for nome in ("c.zip", "c.tar.gz", "c.sql.gz"):
            with self.subTest(nome):
                arq = self.criar(nome)
                b = bytearray(arq.read_bytes())
                meio = len(b) // 2
                b[meio:meio + 20] = bytes(x ^ 255 for x in b[meio:meio + 20])
                arq.write_bytes(b)
                self.datar(arq, 1)
                self.assertTrue(self.problemas(padrao=nome))

    def test_copia_velha(self):
        self.criar("a.zip", horas=30)
        self.assertIn("velha", self.problemas()[0])

    def test_data_no_futuro(self):
        self.criar("a.zip", horas=-2)
        self.assertIn("futuro", self.problemas()[0])

    def test_encolheu(self):
        self.criar("ontem.bak", horas=25)
        self.criar("hoje.bak", dados=DADOS[:20_000])
        self.assertIn("encolheu 90%", self.problemas()[0])
        self.assertEqual(self.problemas(queda=95), [])

    def test_vazia_e_minimo(self):
        self.criar("a.bak", dados=b"")
        self.assertIn("menor", self.problemas()[0])
        self.criar("a.bak")
        self.assertIn("menor", self.problemas(min_bytes=1_000_000)[0])

    def test_sem_copia_ou_sem_pasta(self):
        self.assertIn("nenhuma", self.problemas(padrao="*.zip")[0])
        self.assertIn("fora do ar", conferir(self.pasta / "nada", "*", 26, 0, 50)[1][0])

    def test_codigo_de_saida_e_nada_alterado(self):
        arq = self.criar("a.zip")
        antes = (arq.read_bytes(), arq.stat().st_mtime)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.pasta)]), 0)
            self.assertEqual(main([str(self.pasta), "--max-horas", "0.1"]), 1)
        self.assertEqual((arq.read_bytes(), arq.stat().st_mtime), antes)


if __name__ == "__main__":
    unittest.main()
