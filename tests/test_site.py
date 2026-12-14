import shutil
from contextlib import contextmanager
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4


@contextmanager
def upload_directory():
    root = Path(gettempdir()) / ("farmarela-upload-" + uuid4().hex)
    root.mkdir()
    try:
        yield root
    finally:
        shutil.rmtree(root)


import os
import re
from unittest.mock import patch

import bcrypt
import psycopg
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image
from psycopg import sql
from psycopg.conninfo import make_conninfo

from catalogo.catalog import active
from catalogo.management.commands.importar_legado import PUBLIC_HASH, password
from catalogo.models import Oferta, Produto
from contas.models import Favorito, Item, Pessoa
from painel.models import Atividade


class StoreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("carregar_exemplo")
        cls.p = Produto.objects.get(nome="Shampoo Seda Ceramidas")
        cls.u = Pessoa.objects.create_user(
            "cliente", "ana@example.org", "UmaSenha!48", first_name="Ana"
        )
        cls.staff = Pessoa.objects.create_user("operador", is_staff=True)
        cls.owner = Pessoa.objects.create_superuser(
            "principal", "dono@example.org", "OutraSenha!48"
        )

    def test_public_routes_and_catalog(self):
        for path in (
            "/",
            "/produtos.php",
            "/produto.php?id=" + str(self.p.pk),
            "/categorias.php",
            "/servicos.php",
            "/sobre.php",
            "/contato.php",
            "/ofertas.php",
            "/privacidade.php",
            "/termos.php",
            "/health/",
            "/cadastro.php",
            "/entrar.php",
            "/admin/login.php",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertContains(
            self.client.get("/produtos.php?categoria=higiene"), self.p.nome
        )
        self.assertEqual(self.client.get("/produto.php?id=invalid").status_code, 404)
        self.assertContains(self.client.get("/"), "sidebar-backdrop")

    def test_search_and_expiration(self):
        self.assertEqual(
            self.client.get("/api/busca.php?q=sHaMpOo").json()[0]["id"], self.p.pk
        )
        old = Oferta.objects.get(produto=self.p)
        old.data_inicio = timezone.localdate() - timedelta(days=5)
        old.data_fim = timezone.localdate() - timedelta(days=1)
        old.save()
        self.assertIsNone(active().get(pk=self.p.pk).promo)
        Produto.objects.filter(pk=self.p.pk).update(ativo=False)
        self.assertEqual(self.client.get("/api/busca.php?q=shampoo").json(), [])

    def test_signup_consent_and_login(self):
        data = dict(
            first_name="Maria",
            email="MARIA@example.org",
            senha="Longa-Chuva#872",
            confirmar="Longa-Chuva#872",
            termos="on",
        )
        self.client.post("/cadastro.php", data)
        self.assertFalse(Pessoa.objects.filter(email__iexact=data["email"]).exists())
        data["consentimento"] = "on"
        # Cadastro novo já entra direto na conta.
        self.assertRedirects(
            self.client.post("/cadastro.php", data), "/minha-conta.php"
        )
        u = Pessoa.objects.get(email="maria@example.org")
        self.assertEqual(int(self.client.session["_auth_user_id"]), u.pk)
        # E-mail repetido não cria outra conta nem conecta: vai para o login.
        self.client.post("/sair.php")
        self.assertRedirects(self.client.post("/cadastro.php", data), "/entrar.php")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(Pessoa.objects.filter(email__iexact=data["email"]).count(), 1)
        self.assertTrue(u.check_password(data["senha"]))
        self.client.post("/sair.php")
        res = self.client.post(
            "/entrar.php?voltar=https://example.net/",
            {"identificador": u.email, "senha": data["senha"]},
        )
        self.assertRedirects(res, "/minha-conta.php")

    def test_profile_password_deletion(self):
        self.client.force_login(self.u)
        self.client.post(
            "/minha-conta.php",
            {
                "first_name": "Ana Maria",
                "email": self.u.email,
                "telefone": "(66) 99999-8888",
                "senha": "UmaSenha!48",
            },
        )
        self.u.refresh_from_db()
        self.assertEqual(self.u.telefone, "66999998888")
        self.client.post(
            "/senha/",
            {
                "old_password": "UmaSenha!48",
                "new_password1": "Nova!Senha561A",
                "new_password2": "Nova!Senha561A",
            },
        )
        self.u.refresh_from_db()
        self.assertTrue(self.u.check_password("Nova!Senha561A"))
        self.assertEqual(
            self.client.post("/excluir/", {"senha": "incorreta"}).status_code, 403
        )
        self.assertEqual(
            self.client.post("/excluir/", {"senha": "Nova!Senha561A"}).status_code, 302
        )
        self.assertFalse(Pessoa.objects.filter(pk=self.u.pk).exists())

    @override_settings(PUBLIC_BASE_URL="https://farmarela.example")
    def test_reset_email_and_token(self):
        self.client.post("/recuperar/", {"email": self.u.email})
        self.assertEqual(len(mail.outbox), 1)
        path = re.search(r"https://farmarela\.example(/\S+)", mail.outbox[0].body)[1]
        target = self.client.get(path).url
        self.client.post(
            target,
            {"new_password1": "Outra!976Senha", "new_password2": "Outra!976Senha"},
        )
        self.u.refresh_from_db()
        self.assertTrue(self.u.check_password("Outra!976Senha"))
        self.assertNotEqual(self.client.get(path).status_code, 302)

    def test_api_validation_and_ownership(self):
        url = "/api/lista.php"
        self.assertEqual(self.client.post(url).status_code, 401)
        self.client.force_login(self.u)

        def send(q):
            return self.client.post(
                url,
                {"itens": [{"produtoId": self.p.pk, "quantidade": q}]},
                content_type="application/json",
            )

        self.assertEqual(send(3).status_code, 200)
        self.assertEqual(send(100).status_code, 422)
        self.assertEqual(Item.objects.get().quantidade, 3)
        other = Pessoa.objects.create_user("outro")
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).json()["itens"], [])
        fav = "/api/favoritos.php"
        for state in (True, False):
            self.assertEqual(
                self.client.post(
                    fav, {"produtoId": self.p.pk}, content_type="application/json"
                ).json()["favorito"],
                state,
            )
        self.client.force_login(self.u)
        self.client.post(url, {"itens": []}, content_type="application/json")
        self.assertFalse(Item.objects.exists())

    def test_integrity(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Item.objects.create(cliente=self.u, produto=self.p, quantidade=0)
        Favorito.objects.create(cliente=self.u, produto=self.p)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Favorito.objects.create(cliente=self.u, produto=self.p)

    def test_access_csrf_and_limiter(self):
        self.assertEqual(self.client.get("/admin/dashboard.php").status_code, 302)
        self.client.force_login(self.u)
        self.assertEqual(self.client.get("/admin/produtos.php").status_code, 403)
        guarded = Client(enforce_csrf_checks=True)
        guarded.force_login(self.u)
        self.assertEqual(
            guarded.post(
                "/api/lista.php", {"itens": []}, content_type="application/json"
            ).status_code,
            403,
        )
        self.client.logout()
        for _ in range(5):
            response = self.client.post(
                "/entrar.php", {"identificador": self.u.email, "senha": "incorreta"}
            )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            "/entrar.php", {"identificador": self.u.email, "senha": "incorreta"}
        )
        self.assertEqual(response.status_code, 429)

    def test_limiter_separa_visitantes_atras_do_proxy(self):
        # No Render todos chegam com o mesmo REMOTE_ADDR (o proxy). Um visitante
        # que esgota as tentativas não pode bloquear o login dos outros.
        from django.test import override_settings

        with override_settings(TRUST_PROXY=True):
            for i in range(41):
                self.client.post(
                    "/entrar.php",
                    {"identificador": f"ninguem{i}@example.org", "senha": "x"},
                    REMOTE_ADDR="10.0.0.5",
                    HTTP_X_FORWARDED_FOR="1.1.1.1, 203.0.113.7",
                )
            bloqueado = self.client.post(
                "/entrar.php",
                {"identificador": "outro@example.org", "senha": "x"},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="203.0.113.7",
            )
            self.assertEqual(bloqueado.status_code, 429)
            # Trocar a primeira entrada do X-Forwarded-For não engana o limite.
            forjado = self.client.post(
                "/entrar.php",
                {"identificador": "outro@example.org", "senha": "x"},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="9.9.9.9, 203.0.113.7",
            )
            self.assertEqual(forjado.status_code, 429)
            outro_visitante = self.client.post(
                "/entrar.php",
                {"identificador": "outro@example.org", "senha": "x"},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="198.51.100.20",
            )
            self.assertEqual(outro_visitante.status_code, 200)

    def test_painel_aceita_preco_com_virgula(self):
        # "12,90" chegava como 1290 com <input type="number">. Agora o campo é texto
        # e a conversão é feita no servidor, no formato brasileiro.
        from decimal import Decimal

        self.client.force_login(self.staff)
        r = self.client.get(f"/admin/produtos.php?id={self.p.pk}")
        self.assertContains(r, 'inputmode="decimal"')
        self.assertNotContains(r, 'name="preco_normal" step')
        data = {
            "nome": self.p.nome,
            "categoria": self.p.categoria_id,
            "descricao": "",
            "preco_normal": "12,90",
            "ativo": "on",
        }
        self.client.post(f"/admin/produtos.php?id={self.p.pk}", data)
        self.p.refresh_from_db()
        self.assertEqual(self.p.preco_normal, Decimal("12.90"))
        self.assertContains(
            self.client.post(f"/admin/produtos.php?id={self.p.pk}", dict(data, preco_normal="abc")),
            "Digite um valor como 19,90.",
        )
        hoje = timezone.localdate()
        oferta = {
            "produto": self.p.pk,
            "preco_promocional": "9,90",
            "data_inicio": hoje + timedelta(days=40),
            "data_fim": hoje + timedelta(days=30),
            "status": "ativo",
        }
        r = self.client.post("/admin/ofertas.php?novo=1", oferta)
        self.assertContains(r, "O último dia da oferta não pode ser antes do primeiro.")
        self.assertNotContains(r, "oferta_datas_preco")
        oferta["data_fim"] = hoje + timedelta(days=45)
        self.client.post("/admin/ofertas.php?novo=1", oferta)
        self.assertTrue(
            Oferta.objects.filter(produto=self.p, preco_promocional=Decimal("9.90")).exists()
        )
        r = self.client.get("/admin/banners.php?novo=1")
        self.assertContains(r, "assets/img/banners/ofertas-do-dia-azul.webp")

    def test_staff_permissions_and_dashboard(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/admin/usuarios.php").status_code, 403)
        self.client.force_login(self.owner)
        for section in (
            "dashboard",
            "categorias",
            "produtos",
            "ofertas",
            "banners",
            "clientes",
            "usuarios",
            "configuracoes",
            "historico",
        ):
            self.assertEqual(
                self.client.get("/admin/" + section + ".php").status_code, 200
            )
        self.client.post(
            "/admin/usuarios.php?novo=1",
            dict(
                username="novo",
                first_name="João",
                senha="Longa!Senha475",
                is_active="on",
                is_superuser="on",
            ),
        )
        operator = Pessoa.objects.get(username="novo")
        self.assertTrue(operator.is_staff)
        self.assertFalse(operator.is_superuser)
        self.client.force_login(operator)
        self.assertRedirects(self.client.get("/admin/dashboard.php"), "/senha/")

    def test_product_category_offer_upload(self):
        self.client.force_login(self.staff)
        self.client.post(
            "/admin/categorias.php?novo=1",
            dict(id="teste", nome="Teste", emoji="💊", ordem=9),
        )
        data = dict(
            nome="Produto novo", preco_normal="25.50", categoria="teste", ativo="on"
        )
        url = "/admin/produtos.php?novo=1"
        with upload_directory() as root, override_settings(MEDIA_ROOT=root):
            self.client.post(
                url, {**data, "foto": SimpleUploadedFile("x.png", b"texto")}
            )
            self.assertFalse(Produto.objects.filter(nome=data["nome"]).exists())
            stream = BytesIO()
            Image.new("RGB", (12, 12)).save(stream, "PNG")
            self.client.post(
                url, {**data, "foto": SimpleUploadedFile("boa.png", stream.getvalue())}
            )
            p = Produto.objects.get(nome=data["nome"])
            self.assertTrue(p.imagem.endswith(".webp"))
            image_response = self.client.get("/" + p.imagem)
            self.assertEqual(image_response.status_code, 200)
            self.assertTrue(
                b"".join(image_response.streaming_content).startswith(b"RIFF")
            )
            self.client.post(
                "/admin/produtos.php?id=" + str(p.pk), {**data, "nome": "Atualizado"}
            )
            p.refresh_from_db()
            self.assertEqual(p.nome, "Atualizado")
            offer = dict(
                produto=p.pk,
                preco_promocional="9.50",
                status="ativo",
                data_inicio="2026-01-01",
                data_fim="2026-12-31",
            )
            for _ in range(2):
                self.client.post("/admin/ofertas.php?novo=1", offer)
            self.assertEqual(Oferta.objects.filter(produto=p).count(), 1)
            self.assertTrue(
                Atividade.objects.filter(recurso="produtos", acao="editar").exists()
            )

    def test_legacy_hash(self):
        plain = b"Farm-private-test"
        legacy = bcrypt.hashpw(plain, bcrypt.gensalt()).decode().replace("$2b$", "$2y$")
        self.assertTrue(check_password(plain.decode(), password(legacy)))
        self.assertFalse(password(PUBLIC_HASH).startswith("bcrypt$"))
        with self.assertRaises(CommandError):
            call_command("carregar_exemplo")


class MigrationTests(TestCase):
    def setUp(self):
        # Dedicated schema in Django's test database. No connection to an external legacy DB.
        schema = "legado_teste_" + uuid4().hex
        dsn = make_conninfo(
            os.environ["DATABASE_URL"], dbname=connection.settings_dict["NAME"]
        )
        source = psycopg.connect(dsn, autocommit=True)
        self.addCleanup(source.close)
        source.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        self.addCleanup(
            source.execute,
            sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)),
        )
        source.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        source.execute(
            (Path(__file__).parent / "fixtures/legado.sql").read_text("utf8")
        )
        source.execute(
            "INSERT INTO clientes(nome,email,senha_hash) VALUES (%s,%s,%s)",
            (
                "Teste",
                "conta@example.invalid",
                bcrypt.hashpw(b"Teste-123!", bcrypt.gensalt()).decode(),
            ),
        )
        source.execute(
            "INSERT INTO cliente_lista_itens(cliente_id,produto_id,quantidade) VALUES(1,1,4)"
        )
        source.execute(
            "INSERT INTO cliente_favoritos(cliente_id,produto_id) VALUES(1,1)"
        )
        env = patch.dict(
            os.environ,
            {
                "LEGACY_DATABASE_URL": make_conninfo(
                    dsn, options="-c search_path=" + schema
                )
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def test_simulate_apply_and_refuse_duplicate(self):
        call_command("importar_legado", fuso="UTC")
        self.assertFalse(Produto.objects.exists())
        call_command("importar_legado", fuso="UTC", aplicar=True)
        self.assertEqual(Produto.objects.count(), 21)
        self.assertEqual(Oferta.objects.count(), 8)
        customer = Pessoa.objects.get(legado_id=1, is_staff=False)
        self.assertTrue(customer.check_password("Teste-123!"))
        self.assertEqual(Item.objects.get(cliente=customer, produto_id=1).quantidade, 4)
        self.assertTrue(
            Favorito.objects.filter(cliente=customer, produto_id=1).exists()
        )
        self.assertEqual(Produto.objects.get(pk=1).categoria_id, "higiene")
        self.assertTrue(Pessoa.objects.get(legado_id=1, is_staff=True).is_superuser)
        self.assertNotIn("bcrypt$", Pessoa.objects.get(is_staff=True).password)
        with self.assertRaises(CommandError):
            call_command("importar_legado", fuso="UTC", aplicar=True)


class LimiteAcessosTests(TestCase):
    """Limite de acessos por minuto, por IP, para quem não está logado."""

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Pessoa.objects.create_user(
            username="limite", email="limite@example.org", password="SenhaForte!2026"
        )

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    @override_settings(LIMITE_ACESSOS_POR_MINUTO=3)
    def test_bloqueia_depois_do_limite(self):
        for _ in range(3):
            self.assertNotEqual(self.client.get("/produtos.php").status_code, 429)
        bloqueado = self.client.get("/produto.php?id=1")
        self.assertEqual(bloqueado.status_code, 429)
        self.assertIn("Retry-After", bloqueado)
        # A API de busca conta no mesmo limite.
        self.assertEqual(self.client.get("/api/busca.php?q=a").status_code, 429)

    @override_settings(LIMITE_ACESSOS_POR_MINUTO=3)
    def test_outro_ip_nao_e_afetado(self):
        for _ in range(4):
            self.client.get("/produtos.php", REMOTE_ADDR="203.0.113.1")
        outro = self.client.get("/produtos.php", REMOTE_ADDR="203.0.113.2")
        self.assertEqual(outro.status_code, 200)

    @override_settings(LIMITE_ACESSOS_POR_MINUTO=3)
    def test_fotos_e_health_ficam_de_fora(self):
        for _ in range(5):
            self.assertNotEqual(self.client.get("/health/").status_code, 429)
            self.assertNotEqual(self.client.get("/uploads/nada.webp").status_code, 429)
        self.assertEqual(self.client.get("/produtos.php").status_code, 200)

    @override_settings(LIMITE_ACESSOS_POR_MINUTO=3)
    def test_cliente_logado_nao_e_limitado(self):
        self.client.force_login(self.cliente)
        for _ in range(6):
            self.assertEqual(self.client.get("/produtos.php").status_code, 200)


class SenhaAtualLimiteTests(TestCase):
    """Minha conta e Excluir conta: no máximo 5 senhas erradas a cada 10 minutos."""

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Pessoa.objects.create_user(
            username="senhaatual", email="senhaatual@example.org", password="SenhaForte!2026"
        )

    def setUp(self):
        self.client.force_login(self.cliente)

    def test_excluir_bloqueia_na_sexta_tentativa(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/excluir/", {"senha": "errada"}).status_code, 403)
        # Mesmo com a senha certa, a 6ª tentativa é recusada e a conta continua lá.
        r = self.client.post("/excluir/", {"senha": "SenhaForte!2026"})
        self.assertEqual(r.status_code, 429)
        self.assertTrue(Pessoa.objects.filter(pk=self.cliente.pk).exists())

    def test_minha_conta_e_excluir_dividem_o_limite(self):
        dados = {
            "first_name": "Teste",
            "email": "senhaatual@example.org",
            "telefone": "66999990000",
            "senha": "errada",
        }
        for _ in range(3):
            self.client.post("/minha-conta.php", dados)
        for _ in range(2):
            self.client.post("/excluir/", {"senha": "errada"})
        self.assertEqual(self.client.post("/minha-conta.php", dados).status_code, 429)

    def test_senha_certa_zera_o_contador(self):
        for _ in range(4):
            self.client.post("/excluir/", {"senha": "errada"})
        dados = {"first_name": "Teste", "email": "senhaatual@example.org", "telefone": "66999990000"}
        r = self.client.post("/minha-conta.php", dict(dados, senha="SenhaForte!2026"))
        self.assertNotEqual(r.status_code, 429)
        for _ in range(5):
            self.assertEqual(self.client.post("/excluir/", {"senha": "errada"}).status_code, 403)
