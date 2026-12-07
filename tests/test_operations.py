import os
from datetime import timedelta
from urllib.parse import urlsplit

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from catalogo.models import Banner, Configuracao
from contas.models import Pessoa
from painel.models import Atividade


class Operations(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = Pessoa.objects.create_superuser(
            "dono", "dono@example.org", "Initial!456"
        )
        cls.customer = Pessoa.objects.create_user(
            "cliente", "cliente@example.org", "Inicial!123", aceita_marketing=True
        )
        cls.other = Pessoa.objects.create_user(
            "segundo", "segundo@example.org", "Inicial!123"
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_opt_in_export_and_unsubscribe(self):
        response = self.client.get("/admin/clientes-exportar.php")
        content = response.content.decode("utf-8-sig")
        self.assertIn(self.customer.email, content)
        self.assertNotIn(self.other.email, content)
        url = urlsplit(content.splitlines()[1].split(";")[-1])
        self.client.logout()
        self.client.post(url.path + "?" + url.query)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.aceita_marketing)

    def test_customer_activation_and_assisted_reset(self):
        url = f"/admin/clientes.php?id={self.customer.pk}"
        response = self.client.post(url, {"acao": "senha_temporaria"})
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password(response.context["temporary"]))
        self.assertTrue(self.customer.deve_trocar_senha)
        self.assertNotIn(
            response.context["temporary"], str(list(Atividade.objects.values()))
        )
        self.client.post(url, {"acao": "salvar"})
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

    def test_banner_settings_validation(self):
        url = "/admin/banners.php?novo=1"
        data = dict(
            titulo="Bem-vindo",
            texto_botao="Ofertas",
            ordem=1,
            cor="azul",
            status="ativo",
        )
        self.client.post(url, {**data, "link": "invalido"})
        self.assertFalse(Banner.objects.exists())
        self.client.post(url, {**data, "link": "#ofertas"})
        self.assertEqual(Banner.objects.get().titulo, "Bem-vindo")
        form = {
            "nome_farmacia": "Farmarela",
            "whatsapp": "5566999999999",
            "whatsapp_configurado": "on",
            "cnpj": "01.432.582/0001-48",
        }
        self.client.post("/admin/configuracoes.php", form)
        self.assertEqual(
            Configuracao.objects.get(chave="whatsapp_configurado").valor, "1"
        )
        self.assertContains(self.client.get("/"), "https://wa.me/5566999999999")
        self.client.post("/admin/configuracoes.php", {**form, "cnpj": "123"})
        self.assertEqual(Configuracao.objects.get(chave="cnpj").valor, form["cnpj"])

    def test_retention_dry_run_and_owner_protection(self):
        old = timezone.now() - timedelta(days=800)
        Pessoa.objects.filter(pk__in=[self.customer.pk, self.owner.pk]).update(
            last_login=old
        )
        call_command("retencao", verbosity=0)
        self.assertTrue(Pessoa.objects.filter(pk=self.customer.pk).exists())
        call_command("retencao", aplicar=True, verbosity=0)
        self.assertFalse(Pessoa.objects.filter(pk=self.customer.pk).exists())
        self.assertTrue(Pessoa.objects.filter(pk=self.owner.pk).exists())


from django.test import override_settings as _override


class HostAndHealth(TestCase):
    @_override(SECURE_SSL_REDIRECT=True)
    def test_health_ignora_host_interno_e_https(self):
        r = self.client.get("/health/", HTTP_HOST="localhost:10000")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok"})

    @_override(SECURE_SSL_REDIRECT=True)
    def test_host_invalido_responde_400_sem_erro_500(self):
        r = self.client.get("/", HTTP_HOST="invasor.example")
        self.assertEqual(r.status_code, 400)


class AdminLoginByEmail(TestCase):
    def test_admin_entra_com_usuario_ou_email(self):
        Pessoa.objects.create_superuser("davi", "Davi@Example.org", "Farma!Confresa2026")
        for ident in ("davi", "davi@example.org"):
            c = self.client_class()
            r = c.post("/admin/login.php", {"identificador": ident, "senha": "Farma!Confresa2026"})
            self.assertEqual(r.status_code, 302, ident)
            self.assertEqual(r["Location"], "/admin/dashboard.php")

    def test_cliente_nao_entra_pelo_login_do_admin(self):
        Pessoa.objects.create_user("x" * 32, "ana@example.org", "UmaSenha!48")
        r = self.client.post("/admin/login.php", {"identificador": "ana@example.org", "senha": "UmaSenha!48"})
        self.assertEqual(r.status_code, 200)


class Endurecimento(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = Pessoa.objects.create_superuser("chefe", "chefe@example.org", "Initial!456")
        cls.operador = Pessoa.objects.create_user("operador2", "op@example.org", "Inicial!123", is_staff=True)
        cls.customer = Pessoa.objects.create_user("cli9", "cli9@example.org", "Inicial!123")

    def test_senha_temporaria_so_para_principal(self):
        self.client.force_login(self.operador)
        url = f"/admin/clientes.php?id={self.customer.pk}"
        self.assertNotContains(self.client.get(url), "Gerar senha temporária")
        self.assertEqual(self.client.post(url, {"acao": "senha_temporaria"}).status_code, 403)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password("Inicial!123"))
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(url), "Gerar senha temporária")

    def test_painel_expira_por_inatividade_e_cliente_nao(self):
        from django.conf import settings

        self.client.force_login(self.operador)
        self.client.get("/admin/")
        self.assertEqual(self.client.session.get_expiry_age(), settings.ADMIN_INATIVIDADE)
        self.client.logout()
        self.client.force_login(self.customer)
        self.client.get("/minha-conta.php")
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_erro_500_fica_registrado_no_log(self):
        from unittest.mock import patch

        from django.test import Client

        cliente = Client(raise_request_exception=False)
        with patch("catalogo.views.active", side_effect=RuntimeError("falha de teste")):
            with self.assertLogs("django.request", level="ERROR") as log:
                resposta = cliente.get("/sobre.php")
        self.assertEqual(resposta.status_code, 500)
        self.assertIn("falha de teste", "\n".join(log.output))


class BackupDoSite(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("carregar_exemplo")
        cls.owner = Pessoa.objects.create_superuser("dona", "dona@example.org", "Initial!456")
        cls.operador = Pessoa.objects.create_user("op3", "op3@example.org", "Inicial!123", is_staff=True)
        cls.cliente = Pessoa.objects.create_user(
            "cli3", "cli3@example.org", "Inicial!123", first_name="Bia", telefone="(66) 90000-0000"
        )

    def test_backup_e_restauracao_completos(self):
        import gzip
        import tempfile

        from catalogo.models import ArquivoMidia, Oferta, Produto
        from contas.models import Favorito, Item

        produto = Produto.objects.first()
        Item.objects.create(cliente=self.cliente, produto=produto, quantidade=3)
        Favorito.objects.create(cliente=self.cliente, produto=produto)
        ArquivoMidia.objects.create(nome="produtos/foto.webp", dados=b"\x00\xffimagem")
        antes = {
            "produtos": Produto.objects.count(),
            "ofertas": Oferta.objects.count(),
            "banners": Banner.objects.count(),
            "config": Configuracao.objects.count(),
            "pessoas": Pessoa.objects.count(),
        }

        self.client.force_login(self.operador)
        self.assertEqual(self.client.post("/admin/backup.php").status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/admin/backup.php").status_code, 405)
        self.assertContains(self.client.get("/admin/configuracoes.php"), "Baixar backup")
        resposta = self.client.post("/admin/backup.php")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("farmarela-backup-", resposta["Content-Disposition"])
        dados = b"".join(resposta.streaming_content)
        self.assertIn(b"cli3@example.org", gzip.decompress(dados))
        self.assertTrue(Atividade.objects.filter(acao="backup").exists())

        with tempfile.NamedTemporaryFile(suffix=".json.gz", delete=False) as f:
            f.write(dados)
        Produto.objects.all().update(nome="ALTERADO")
        self.cliente.delete()
        with self.assertRaises(Exception):
            call_command("restaurar_backup", f.name)  # sem --confirmar não faz nada
        call_command("restaurar_backup", f.name, confirmar=True, stdout=open(os.devnull, "w"))

        self.assertEqual(
            antes,
            {
                "produtos": Produto.objects.count(),
                "ofertas": Oferta.objects.count(),
                "banners": Banner.objects.count(),
                "config": Configuracao.objects.count(),
                "pessoas": Pessoa.objects.count(),
            },
        )
        self.assertFalse(Produto.objects.filter(nome="ALTERADO").exists())
        cliente = Pessoa.objects.get(email="cli3@example.org")
        self.assertTrue(cliente.check_password("Inicial!123"))
        self.assertEqual(Item.objects.get(cliente=cliente).quantidade, 3)
        self.assertTrue(Favorito.objects.filter(cliente=cliente).exists())
        self.assertEqual(bytes(ArquivoMidia.objects.get(pk="produtos/foto.webp").dados), b"\x00\xffimagem")
        os.unlink(f.name)
