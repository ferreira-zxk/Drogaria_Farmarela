import hmac
import ipaddress
import json
import os
from datetime import timedelta
from hashlib import sha256

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import PasswordResetView
from django.core import signing
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from catalogo.catalog import active, product
from catalogo.models import Configuracao, Produto

from .forms import Login, Profile, Signup
from .models import Favorito, Item, Pessoa, Tentativa


def client_ip(request):
    """IP de quem está acessando, mesmo atrás do proxy do Render.

    No Render, REMOTE_ADDR é sempre o IP interno do proxy, igual para todos os
    visitantes. Por isso, atrás do proxy (TRUST_PROXY_HTTPS=1), usamos o IP que
    o próprio proxy informa: CF-Connecting-IP (Cloudflare, na frente do Render)
    ou a ÚLTIMA entrada do X-Forwarded-For. As anteriores podem ter sido
    enviadas pelo próprio visitante, então não servem.
    """
    if getattr(settings, "TRUST_PROXY", False):
        candidates = [
            request.META.get("HTTP_CF_CONNECTING_IP", ""),
            request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1],
        ]
        for value in candidates:
            try:
                return str(ipaddress.ip_address(value.strip()))
            except ValueError:
                continue
    return request.META.get("REMOTE_ADDR", "")


# Tentativas permitidas por janela de 10 minutos. A 6ª tentativa com o mesmo
# e-mail/usuário é bloqueada. O limite por IP é maior porque, atrás de redes
# compartilhadas (Wi-Fi público, operadora móvel), vários clientes usam o mesmo IP.
LIMITE_POR_CONTA = 5
LIMITE_POR_IP = 40


def limited(request, group, identity=""):
    keys = [group + ":" + salted_hmac(group, client_ip(request)).hexdigest()]
    if identity:
        keys.append(group + ":id:" + salted_hmac(group, identity.lower()).hexdigest())
    blocked = False
    with transaction.atomic():
        for key in sorted(keys):
            bucket, _ = Tentativa.objects.select_for_update().get_or_create(chave=key)
            now = timezone.now()
            if now - bucket.inicio >= timedelta(minutes=10):
                bucket.inicio, bucket.total = now, 0
            bucket.total += 1
            bucket.save()
            blocked |= bucket.total > (
                LIMITE_POR_CONTA if ":id:" in key else LIMITE_POR_IP
            )
    return blocked


def slowdown():
    return HttpResponse(
        "Muitas tentativas. Tente novamente em dez minutos.", status=429
    )


def confere_senha_atual(request):
    """Confere a senha atual pedida em Minha conta e em Excluir conta.

    As duas telas dividem o mesmo limite (LIMITE_POR_CONTA a cada 10 minutos),
    para quem estiver com a sessão de outra pessoa não poder testar senhas à
    vontade. Devolve None se a senha confere, "bloqueado" ou "errada".
    """
    identity = str(request.user.pk)
    if limited(request, "senha-atual", identity):
        return "bloqueado"
    if not request.user.check_password(request.POST.get("senha", "")):
        return "errada"
    Tentativa.objects.filter(
        chave="senha-atual:id:" + salted_hmac("senha-atual", identity).hexdigest()
    ).delete()
    return None


def form_page(request, form, title, **ctx):
    return render(request, "form.html", dict(form=form, title=title, **ctx))


@require_http_methods(["GET", "POST"])
def signin(request, staff=False):
    form = Login(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ident = form.cleaned_data["identificador"]
        if limited(request, "login", ident):
            return slowdown()
        # O formulário anuncia "E-mail ou usuário". Clientes entram só pelo e-mail
        # (o username deles é um UUID interno); operadores podem usar qualquer um.
        username = (
            Pessoa.objects.filter(email__iexact=ident, is_staff=staff)
            .values_list("username", flat=True)
            .first()
        )
        if staff and not username:
            username = ident
        user = authenticate(
            request, username=username or "", password=form.cleaned_data["senha"]
        )
        if user and user.is_staff == staff:
            Tentativa.objects.filter(
                chave="login:id:" + salted_hmac("login", ident.lower()).hexdigest()
            ).delete()
            login(request, user)
            target = request.GET.get("voltar", "")
            if (
                target
                and url_has_allowed_host_and_scheme(target, {request.get_host()})
                and target.startswith("/")
                and not target.startswith("//")
            ):
                return redirect(target)
            return redirect("/admin/dashboard.php" if staff else "/minha-conta.php")
        form.add_error(None, "Credenciais inválidas.")
    if staff:
        return render(request, "admin_login.html", {"form": form})
    return render(request, "reset.html", {"form": form, "signin": True})


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.method == "POST" and limited(request, "cadastro"):
        return slowdown()
    form = Signup(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError as error:
            if (
                getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)
                != "email_unico"
            ):
                raise
            # E-mail já cadastrado: nenhuma conta nova foi criada, então não há
            # com quem entrar. Manda para o login, onde a pessoa usa a senha dela
            # ou a recuperação de acesso.
            messages.info(
                request,
                "Este e-mail já tem cadastro. Entre com sua senha ou use a recuperação de acesso.",
            )
            return redirect("/entrar.php")
        # Conta criada: já entra direto, sem pedir e-mail e senha de novo.
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Conta criada! Você já está conectado.")
        return redirect("/minha-conta.php")
    return render(request, "reset.html", {"form": form, "signup": True})


@login_required
@require_http_methods(["GET", "POST"])
def account(request):
    if request.user.is_staff:
        return redirect("/admin/dashboard.php")
    form = Profile(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        resultado = confere_senha_atual(request)
        if resultado == "bloqueado":
            return slowdown()
        if resultado == "errada":
            form.add_error(None, "Confirme sua senha atual.")
        else:
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error(None, "Confira os dados informados.")
            else:
                messages.success(request, "Dados atualizados.")
                return redirect("/minha-conta.php")
    favorites = [product(p) for p in active().filter(favorito__cliente=request.user)]
    request.visible_products = favorites
    return form_page(request, form, "Minha conta", profile=True, favorites=favorites)


@login_required
@require_http_methods(["GET", "POST"])
def password(request):
    if request.method == "POST" and limited(request, "senha", str(request.user.pk)):
        return slowdown()
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        u = form.save(commit=False)
        u.deve_trocar_senha = False
        u.save()
        update_session_auth_hash(request, u)
        messages.success(request, "Senha alterada.")
        return redirect("/admin/dashboard.php" if u.is_staff else "/minha-conta.php")
    return form_page(request, form, "Alterar senha")


@login_required
@require_POST
def delete_account(request):
    if request.user.is_staff:
        raise PermissionDenied
    resultado = confere_senha_atual(request)
    if resultado == "bloqueado":
        return slowdown()
    if resultado == "errada":
        raise PermissionDenied
    with transaction.atomic():
        u = request.user
        logout(request)
        u.delete()
    return redirect("/")


@require_POST
def signout(request):
    logout(request)
    return redirect("/")


class Reset(PasswordResetView):
    template_name = "reset.html"
    email_template_name = "reset_email.txt"
    subject_template_name = "reset_subject.txt"
    success_url = "/recuperar/enviado/"

    def form_valid(self, form):
        if not settings.PUBLIC_BASE_URL:
            raise ImproperlyConfigured("Configure PUBLIC_BASE_URL para a recuperação de senha.")
        self.extra_email_context = {"public_base_url": settings.PUBLIC_BASE_URL}
        return super().form_valid(form)

    def post(self, request, *args, **kwargs):
        if limited(request, "recuperar", request.POST.get("email", "")[:180]):
            return slowdown()
        return super().post(request, *args, **kwargs)


@require_http_methods(["GET", "POST"])
def unsubscribe(request):
    try:
        pk = signing.loads(request.GET.get("token", ""), salt="ofertas")
    except signing.BadSignature:
        legacy = request.GET.get("c", "")
        token = request.GET.get("t", "")
        secret = (
            os.getenv("LEGACY_APP_SECRET")
            or Configuracao.objects.filter(chave="segredo_app")
            .values_list("valor", flat=True)
            .first()
        )
        if (
            not secret
            or not legacy.isascii()
            or not legacy.isdigit()
            or len(legacy) > 18
        ):
            raise PermissionDenied
        expected = hmac.new(
            secret.encode(), ("descadastro-marketing|" + legacy).encode(), sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, token):
            raise PermissionDenied
        pk = get_object_or_404(Pessoa, legado_id=int(legacy), is_staff=False).pk
    if request.method == "POST":
        Pessoa.objects.filter(pk=pk, is_staff=False).update(
            aceita_marketing=False, marketing_atualizado_em=timezone.now()
        )
        messages.success(request, "Você não receberá mais e-mails de ofertas.")
        return redirect("/")
    return form_page(request, None, "Cancelar e-mails de ofertas")


@require_http_methods(["POST", "GET"])
def api(request, kind):
    u = request.user
    if not u.is_authenticated or u.is_staff:
        return JsonResponse({"erro": "Entre na sua conta."}, status=401)
    if request.method == "GET":
        if kind == "favoritos":
            return JsonResponse(
                {"favoritos": list(u.favorito_set.values_list("produto_id", flat=True))}
            )
        return JsonResponse(
            {
                "itens": [
                    {"produtoId": i.produto_id, "quantidade": i.quantidade}
                    for i in u.item_set.all()
                ]
            }
        )
    try:
        if len(request.body) > 20000:
            raise ValueError
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
        with transaction.atomic():
            Pessoa.objects.select_for_update().get(pk=u.pk)
            if kind == "favoritos":
                pk = data.get("produtoId")
                if (
                    type(pk) != int
                    or not 0 < pk < 2**63
                    or not Produto.objects.filter(pk=pk, ativo=True).exists()
                ):
                    raise ValueError
                f, created = Favorito.objects.get_or_create(cliente=u, produto_id=pk)
                if not created:
                    f.delete()
                return JsonResponse({"favorito": created})
            items = data.get("itens")
            if not isinstance(items, list) or len(items) > 100:
                raise ValueError
            quantities = {}
            for row in items:
                if not isinstance(row, dict):
                    raise ValueError
                pk, q = row.get("produtoId"), row.get("quantidade")
                if (
                    type(pk) != int
                    or not 0 < pk < 2**63
                    or pk in quantities
                    or type(q) != int
                    or not 1 <= q <= 99
                ):
                    raise ValueError
                quantities[pk] = q
            if Produto.objects.filter(pk__in=quantities, ativo=True).count() != len(
                quantities
            ):
                raise ValueError
            u.item_set.exclude(produto_id__in=quantities).delete()
            for pk, q in quantities.items():
                Item.objects.update_or_create(
                    cliente=u,
                    produto_id=pk,
                    defaults={"quantidade": q, "atualizado_em": timezone.now()},
                )
            return JsonResponse({"ok": True, "itens": len(quantities)})
    except (ValueError, RecursionError, UnicodeDecodeError):
        return JsonResponse(
            {"erro": "Confira os produtos e as quantidades."}, status=422
        )
