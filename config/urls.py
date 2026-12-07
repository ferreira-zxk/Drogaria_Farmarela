from django.contrib.auth.views import PasswordResetConfirmView
from django.urls import path
from django.views.generic import RedirectView, TemplateView

from catalogo import views as catalog
from contas import views as accounts
from painel import views as dashboard

handler400 = "config.security.bad_request"

urlpatterns = [
    path("", catalog.page),
    path("health/", catalog.health),
    path("favicon.ico", RedirectView.as_view(url="/assets/icons/favicon.ico", permanent=True)),
    path("uploads/<path:path>", catalog.media),
    path("api/produtos/", catalog.list_products),
    path("api/busca.php", catalog.search),
    path("cadastro.php", accounts.signup),
    path("entrar.php", accounts.signin),
    path("sair.php", accounts.signout),
    path("minha-conta.php", accounts.account),
    path("excluir/", accounts.delete_account),
    path("senha/", accounts.password),
    path("descadastrar.php", accounts.unsubscribe),
    path("recuperar/", accounts.Reset.as_view()),
    path("recuperar/enviado/", TemplateView.as_view(template_name="reset.html")),
    path(
        "recuperar/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(
            template_name="reset.html", success_url="/entrar.php"
        ),
        name="password_reset_confirm",
    ),
    path("admin/", dashboard.panel),
    path("admin/login.php", accounts.signin, {"staff": True}),
    path("admin/logout.php", accounts.signout),
    path("admin/perfil.php", accounts.password),
    path("admin/clientes-exportar.php", dashboard.export),
    path("admin/backup.php", dashboard.backup),
]
urlpatterns += [
    path(k + ".php", catalog.page, {"pagina": k})
    for k in (
        "index",
        "produto",
        "produtos",
        "ofertas",
        "sobre",
        "servicos",
        "categorias",
        "contato",
        "termos",
        "privacidade",
    )
]
urlpatterns += [
    path("api/" + k + ".php", accounts.api, {"kind": k}) for k in ("lista", "favoritos")
]
urlpatterns += [
    path("admin/" + k + ".php", dashboard.panel, {"section": k})
    for k in dashboard.SECTIONS
]
