from datetime import date

import fitz
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from .models import Curso, Inscricao, StatusCurso, StatusInscricao, Turma, User


class GerarAtaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = cls.criar_usuario(1, "Coordenação", role="ADMIN")
        cls.aprovado = cls.criar_usuario(2, "Alice Aprovada")
        cls.pendente = cls.criar_usuario(3, "Bruno Pendente")
        cls.docente = cls.criar_usuario(4, "Carlos Docente")
        status_curso = StatusCurso.objects.create(nome="A INICIAR")
        turma, _ = Turma.objects.get_or_create(codigo="TURMA1", defaults={"nome": "Turma 1"})
        cls.curso = Curso.objects.create(
            nome_curso="Curso Recente",
            data_inicio=date(2026, 2, 10),
            status=status_curso,
            turma=turma,
            ch_curso=8,
            vagas=20,
            coordenador=cls.admin,
        )
        cls.outro_curso = Curso.objects.create(
            nome_curso="Curso Anterior",
            data_inicio=date(2025, 2, 10),
            status=status_curso,
            turma=turma,
            ch_curso=8,
            vagas=20,
        )
        aprovada = StatusInscricao.objects.create(nome="APROVADA")
        pendente = StatusInscricao.objects.create(nome="PENDENTE")
        Inscricao.objects.create(curso=cls.curso, participante=cls.aprovado, status=aprovada)
        Inscricao.objects.create(curso=cls.curso, participante=cls.pendente, status=pendente)
        Inscricao.objects.create(curso=cls.outro_curso, participante=cls.pendente, status=aprovada)
        Inscricao.objects.create(
            curso=cls.curso, participante=cls.docente, status=aprovada, condicao_na_acao="DOCENTE"
        )

    @staticmethod
    def criar_usuario(numero, nome, **kwargs):
        return User.objects.create_user(
            username=f"usuario{numero}", cpf=f"{numero:011d}", nome=nome,
            email=f"usuario{numero}@example.com", **kwargs,
        )

    def setUp(self):
        self.url = reverse("configurar_ata")

    def gerar_pdf(self, dados):
        self.client.force_login(self.admin)
        resposta = self.client.post(self.url, dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/pdf")
        self.assertEqual(resposta["Content-Disposition"], 'attachment; filename="Ata.pdf"')
        return fitz.open(stream=resposta.content, filetype="pdf")

    def test_menu_e_acesso_restritos_ao_perfil_admin(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.aprovado)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        menu = render_to_string("parciais/_nav.html", {"user": self.aprovado})
        self.assertNotIn(f'href="{self.url}"', menu)

        self.client.force_login(self.admin)
        resposta = self.client.get(self.url)
        self.assertContains(resposta, f'href="{self.url}"')
        pagina = resposta.content.decode()
        self.assertLess(pagina.index("2026 - Curso Recente"), pagina.index("2025 - Curso Anterior"))

    def test_ata_em_branco_tem_a_quantidade_exata_de_paginas(self):
        for paginas in (1, 2, 3):
            with self.subTest(paginas=paginas), self.gerar_pdf({
                "curso": self.curso.pk, "modo": "sem_nomes", "paginas": paginas,
            }) as pdf:
                self.assertEqual(len(pdf), paginas)
                self.assertIn("Curso: Curso Recente", pdf[0].get_text())
                inicio = 1
                for pagina in pdf:
                    texto = pagina.get_text()
                    self.assertIn("ASSINATURA", texto)
                    self.assertNotIn(self.aprovado.nome, texto)
                    self.assertNotIn(self.pendente.nome, texto)
                    linhas = [int(linha) for linha in texto.splitlines() if linha.isdecimal()]
                    capacidade = 34 if pagina.number == 0 else 36
                    ultima = pagina.number == paginas - 1
                    self.assertEqual("Assinatura da Coordenação" in texto, ultima)
                    if ultima:
                        self.assertGreater(len(linhas), 0)
                        self.assertLess(len(linhas), capacidade)
                    else:
                        self.assertEqual(len(linhas), capacidade)
                    self.assertEqual(linhas, list(range(inicio, inicio + len(linhas))))
                    inicio += len(linhas)

    def test_ata_com_nomes_filtra_discentes_pelo_status_no_curso(self):
        for filtro in ("aprovadas", "todas"):
            with self.subTest(filtro=filtro), self.gerar_pdf({
                "curso": self.curso.pk, "modo": "com_nomes", "inscricoes": filtro,
            }) as pdf:
                texto = pdf[0].get_text()
                self.assertIn(self.aprovado.nome, texto)
                self.assertEqual(self.pendente.nome in texto, filtro == "todas")
                self.assertLess(texto.index(self.docente.nome), texto.index("Assinatura Instrutoria"))
                self.assertEqual(texto.count(self.docente.nome), 1)

    def test_ata_sem_coordenador_mantem_a_linha_de_assinatura(self):
        with self.gerar_pdf({
            "curso": self.outro_curso.pk, "modo": "sem_nomes", "paginas": 1,
        }) as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertIn("Assinatura da Coordenação", pdf[0].get_text())

    def test_ata_em_branco_reserva_espaco_para_assinaturas_com_nomes_longos(self):
        for numero in (5, 6):
            docente = self.criar_usuario(numero, "Nome da Instrutoria " * 19)
            Inscricao.objects.create(
                curso=self.curso,
                participante=docente,
                status=self.curso.inscricao_set.get(participante=self.docente).status,
                condicao_na_acao="DOCENTE",
            )
        with self.gerar_pdf({
            "curso": self.curso.pk, "modo": "sem_nomes", "paginas": 1,
        }) as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertIn("Assinatura da Coordenação", pdf[0].get_text())

    def test_opcoes_invalidas_retornam_erros_no_formulario(self):
        self.client.force_login(self.admin)
        for dados, campo in (
            ({"modo": "sem_nomes"}, "paginas"),
            ({"modo": "sem_nomes", "paginas": 0}, "paginas"),
            ({"modo": "sem_nomes", "paginas": 101}, "paginas"),
            ({"modo": "com_nomes"}, "inscricoes"),
            ({"modo": "com_nomes", "inscricoes": "invalida"}, "inscricoes"),
            ({"modo": "sem_nomes", "paginas": 1, "curso": 0}, "curso"),
        ):
            with self.subTest(dados=dados):
                resposta = self.client.post(self.url, {"curso": self.curso.pk, **dados})
                self.assertEqual(resposta.status_code, 200)
                self.assertIn(campo, resposta.context["form"].errors)
