import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from espaco_em_disco import DIA, GB, conferir, dias_ate_encher, ler_historico, main  # noqa: E402

AGORA = 1_800_000_000


def leitura(dias_atras, usado_gb, disco="D"):
    return {"disco": disco, "quando": AGORA - dias_atras * DIA, "usado": usado_gb * GB}


def disco(total, livre):
    return lambda _: (total * GB, (total - livre) * GB, livre * GB)


class Limites(unittest.TestCase):
    def problemas(self, total, livre, leituras=(), min_livre=15, min_gb=0, min_dias=7):
        return conferir("D", min_livre, min_gb, min_dias, list(leituras), AGORA, disco(total, livre))[1]

    def test_com_folga(self):
        self.assertEqual(self.problemas(100, 40), [])

    def test_pouca_porcentagem(self):
        self.assertIn("10.0% livre", self.problemas(100, 10)[0])

    def test_no_limite_nao_acusa(self):
        self.assertEqual(self.problemas(100, 15), [])

    def test_poucos_gb_em_disco_pequeno(self):
        self.assertIn("8.0 GB livres", self.problemas(20, 8, min_gb=10)[0])

    def test_vai_encher_logo_mesmo_com_folga(self):
        antes = [leitura(2, 40), leitura(1, 50)]
        self.assertIn("enche em cerca de 4.0 dias", self.problemas(100, 40, antes)[0])

    def test_historico_de_outro_disco_nao_entra(self):
        antes = [leitura(2, 40, "E"), leitura(1, 50, "E")]
        self.assertEqual(self.problemas(100, 40, antes), [])

    def test_disco_que_nao_abre(self):
        def falha(_):
            raise FileNotFoundError(2, "não existe")
        _, problemas, usado = conferir("Z", 15, 0, 7, [], AGORA, falha)
        self.assertIsNone(usado)
        self.assertIn("não consegui ler", problemas[0])


class Estimativa(unittest.TestCase):
    def dias(self, leituras, usado=60, livre=40):
        return dias_ate_encher(leituras, usado * GB, livre * GB, AGORA)

    def test_crescimento_constante(self):
        self.assertAlmostEqual(self.dias([leitura(4, 40), leitura(2, 50)]), 8)

    def test_sem_leituras_suficientes(self):
        self.assertIsNone(self.dias([leitura(4, 40)]))

    def test_menos_de_um_dia_de_dados(self):
        self.assertIsNone(self.dias([leitura(.5, 40), leitura(.2, 50)]))

    def test_uso_caindo(self):
        self.assertIsNone(self.dias([leitura(4, 90), leitura(2, 80)]))

    def test_leitura_velha_fica_de_fora(self):
        self.assertIsNone(self.dias([leitura(40, 1), leitura(30, 2)]))


class Comando(unittest.TestCase):
    def roda(self, *args):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            return main(list(args)), saida.getvalue()

    def test_grava_historico_e_ignora_linha_estragada(self):
        with tempfile.TemporaryDirectory() as t:
            arquivo = Path(t) / "novo" / "leituras.jsonl"
            self.assertEqual(self.roda(t, "--min-livre", "0", "--historico", str(arquivo))[0], 0)
            with arquivo.open("a", encoding="utf-8") as f:
                f.write("estragada\n[]\n")
            self.assertEqual([r["disco"] for r in ler_historico(arquivo)], [t])

    def test_saida_1_quando_falta_espaco(self):
        with tempfile.TemporaryDirectory() as t:
            codigo, texto = self.roda(t, "--min-livre", "100")
        self.assertEqual(codigo, 1)
        self.assertIn("RESULTADO: com problema", texto)
