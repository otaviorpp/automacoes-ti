import contextlib
import io
import socket
import ssl
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import verificar_validade as v

AGORA = datetime(2027, 1, 10, 12, tzinfo=timezone.utc)
LISTA = {"services": [[["br"], ["https://rdap.exemplo/"]], [["com"], ["https://com.exemplo/"]]]}


def daqui(dias):
    return AGORA + timedelta(days=dias, hours=1)


def resposta(dominio, dias=None, status=("active",)):
    eventos = [{"eventAction": "registration", "eventDate": "2001-01-01T00:00:00Z"}]
    if dias is not None:
        eventos.append({"eventAction": "expiration", "eventDate": daqui(dias).strftime("%Y-%m-%dT%H:%M:%S.5Z")})
    return {"ldhName": dominio.upper(), "events": eventos, "status": list(status)}


class Falso:
    """Faz o papel do registro, sem usar a rede."""

    def __init__(self, **dominios):
        self.dominios = {k.replace("_", "."): r for k, r in dominios.items()}
        self.pedidos = []

    def __call__(self, url):
        self.pedidos.append(url)
        return LISTA if url == v.LISTA_RDAP else self.dominios.get(url.rsplit("/", 1)[-1])


class Endereco(unittest.TestCase):
    def test_formas_aceitas(self):
        for texto, certo in {"empresa.com.br": ("empresa.com.br", 443), "Empresa.com.br:8443": ("empresa.com.br", 8443),
                             "https://empresa.com.br/a?b=1": ("empresa.com.br", 443),
                             "bücher.com": ("xn--bcher-kva.com", 443)}.items():
            with self.subTest(texto):
                self.assertEqual(v.separar(texto), certo)

    def test_formas_recusadas(self):
        for texto in ("", "servidor", "https://", "empresa.com.br:porta"):
            with self.subTest(texto), self.assertRaises(ValueError):
                v.separar(texto)

    def test_candidatos_nao_chegam_ao_final_publico(self):
        self.assertEqual(v.candidatos("loja.empresa.com.br"), ["loja.empresa.com.br", "empresa.com.br"])
        self.assertEqual(v.candidatos("www.empresa.com"), ["empresa.com"])
        self.assertEqual(v.candidatos("empresa.br"), ["empresa.br"])
        self.assertEqual(v.candidatos("net.br"), ["net.br"])


class Certificado(unittest.TestCase):
    def conferir(self, resultado):
        ler = mock.Mock(side_effect=[resultado])
        return v.conferir_certificado("a.com", 443, 14, AGORA, ler)[1]

    def test_prazo(self):
        self.assertIsNone(self.conferir(daqui(14)))
        self.assertIn("vence em 13 dias", self.conferir(daqui(13)))
        self.assertIn("venceu", self.conferir(AGORA - timedelta(hours=1)))

    def test_recusado_ou_fora_do_ar(self):
        erro = ssl.SSLCertVerificationError()
        erro.verify_code, erro.verify_message = 62, "Hostname mismatch"
        self.assertEqual(self.conferir(erro), "certificado é de outro endereço")
        erro.verify_code, erro.verify_message = 999, "outro motivo"
        self.assertEqual(self.conferir(erro), "outro motivo")
        self.assertIn("sem resposta", self.conferir(TimeoutError()))
        self.assertIn("recusada", self.conferir(ConnectionRefusedError()))
        self.assertIn("DNS", self.conferir(socket.gaierror(11001, "getaddrinfo failed")))


class Dominio(unittest.TestCase):
    def conferir(self, nome, falso):
        return v.conferir_dominio(nome, 30, AGORA, v.Registro(falso))

    def test_prazo_e_subdominio(self):
        visto, problema = self.conferir("loja.empresa.com", Falso(empresa_com=resposta("empresa.com", 40)))
        self.assertIn("domínio empresa.com: vence em", visto)
        self.assertIsNone(problema)
        self.assertIn("vence em 29 dias", self.conferir("empresa.com", Falso(empresa_com=resposta("empresa.com", 29)))[1])

    def test_nao_encontrado(self):
        self.assertIn("não encontrado", self.conferir("nada.com.br", Falso())[1])

    def test_sem_data_avisa_sem_acusar(self):
        for nome, falso in (("a.com", Falso(a_com=resposta("a.com"))), ("a.io", Falso())):
            with self.subTest(nome):
                visto, problema = self.conferir(nome, falso)
                self.assertIn("AVISO", visto)
                self.assertIsNone(problema)

    def test_suspenso(self):
        self.assertIn("suspenso", self.conferir("a.com", Falso(a_com=resposta("a.com", 300, ["client hold"])))[1])

    def test_registro_fora_do_ar_nao_passa_como_certo(self):
        for erro in (TimeoutError(), urllib.error.URLError(TimeoutError())):
            self.assertIn("sem resposta", self.conferir("a.com", mock.Mock(side_effect=erro))[1])

    def test_mesmo_dominio_consultado_uma_vez(self):
        falso = Falso(a_com=resposta("a.com", 300))
        registro = v.Registro(falso)
        registro.ler("a.com")
        registro.ler("www.a.com")
        self.assertEqual(len(falso.pedidos), 2)


class Rede(unittest.TestCase):
    def buscar(self, *respostas):
        with mock.patch("urllib.request.urlopen", side_effect=respostas) as abrir, mock.patch("time.sleep"):
            try:
                return v.buscar_json("https://x"), abrir.call_count
            except OSError as erro:
                return erro, abrir.call_count

    def test_repete_uma_vez(self):
        def http(codigo):
            return urllib.error.HTTPError("https://x", codigo, "", {}, None)
        self.assertEqual(self.buscar(TimeoutError(), io.BytesIO(b'{"a": 1}')), ({"a": 1}, 2))
        self.assertEqual(self.buscar(http(404)), (None, 1))
        self.assertEqual(self.buscar(http(429), http(429))[1], 2)


class Comando(unittest.TestCase):
    def rodar(self, *args, dias=100):
        fim = datetime.now(timezone.utc) + timedelta(days=dias)
        saida = io.StringIO()
        with mock.patch.object(v, "conferir_certificado",
                               lambda n, p, limite, agora: v.avaliar("certificado", fim, limite, agora)), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            try:
                return v.main(list(args)), saida.getvalue()
            except SystemExit as fim_do_programa:
                return fim_do_programa.code, saida.getvalue()

    def test_codigos_de_saida(self):
        self.assertEqual(self.rodar("a.com", "--sem-dominio")[0], 0)
        self.assertEqual(self.rodar("a.com", "--sem-dominio", dias=3)[0], 1)
        self.assertEqual(self.rodar()[0], 2)
        self.assertEqual(self.rodar("servidor")[0], 2)
        self.assertEqual(self.rodar("--arquivo", "nao-existe.txt")[0], 2)

    def test_lista_em_arquivo(self):
        with tempfile.TemporaryDirectory() as pasta:
            lista = Path(pasta, "sites.txt")
            lista.write_text("# clientes\na.com\n\nb.com:8443  # painel\na.com\n", encoding="utf-8-sig")
            codigo, texto = self.rodar("--arquivo", str(lista), "--sem-dominio")
        self.assertEqual(codigo, 0)
        self.assertEqual(texto.count("a.com"), 1)
        self.assertIn("b.com:8443", texto)


if __name__ == "__main__":
    unittest.main()
