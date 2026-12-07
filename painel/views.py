import csv
import gzip
import os
import secrets
import tempfile
from urllib.parse import urlencode
from datetime import timedelta
from uuid import uuid4

from django import forms
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.http import require_http_methods, require_POST

from catalogo.models import Banner, Categoria, Configuracao, Oferta, Produto
from contas.models import Pessoa, Tentativa

from .forms import BannerForm, OfertaForm, Operator, ProductForm, StoreForm
from .models import Atividade

SECTIONS = {
    "dashboard": "📊 Visão geral",
    "produtos": "💊 Produtos",
    "categorias": "🏷️ Categorias",
    "ofertas": "🔥 Ofertas",
    "banners": "🖼️ Banners",
    "clientes": "🙋 Clientes",
    "usuarios": "👥 Administradores",
    "configuracoes": "⚙️ Configurações",
    "historico": "Atividades",
}
OWNER = {"usuarios", "configuracoes", "historico"}
RESOURCES = {
    "produtos": (Produto, ProductForm),
    "categorias": (
        Categoria,
        forms.modelform_factory(Categoria, fields=("id", "nome", "emoji", "ordem")),
    ),
    "ofertas": (Oferta, OfertaForm),
    "banners": (Banner, BannerForm),
    "usuarios": (Pessoa, Operator),
    "clientes": (
        Pessoa,
        forms.modelform_factory(
            Pessoa, fields=("is_active",), labels={"is_active": "Conta ativa"}
        ),
    ),
}


def audit(request, section, action, pk=""):
    Atividade.objects.create(
        operador=request.user.pk, recurso=section, acao=action, registro=str(pk)
    )


@require_http_methods(["GET", "POST"])
@transaction.atomic
def panel(request, section="dashboard"):
    if not request.user.is_authenticated:
        return redirect("/admin/login.php")
    if not request.user.is_staff or (
        section in OWNER and not request.user.is_superuser
    ):
        raise PermissionDenied
    ctx = {
        "section": section,
        "title": SECTIONS[section],
        "menu": {
            k: v
            for k, v in SECTIONS.items()
            if k not in OWNER or request.user.is_superuser
        },
    }
    list_params = {
        key: request.GET[key][:80]
        for key in ("busca", "situacao", "page")
        if request.GET.get(key)
    }
    list_url = request.path
    if list_params:
        list_url += "?" + urlencode(list_params)
    ctx["list_url"] = list_url
    if section == "dashboard":
        day = timezone.localdate()
        offers = Oferta.objects.filter(
            status="ativo", data_inicio__lte=day, data_fim__gte=day, produto__ativo=True
        )
        ctx.update(
            counts={
                "Produtos cadastrados": Produto.objects.count(),
                "Ofertas ativas agora": offers.count(),
                "Categorias": Categoria.objects.count(),
                "Banners ativos": Banner.objects.filter(status="ativo").count(),
            },
            hoje=day,
            amanha=day + timedelta(days=1),
            limite_ofertas=day + timedelta(days=3),
            ending=offers.filter(data_fim__lte=day + timedelta(days=3))
            .select_related("produto")
            .order_by("data_fim"),
        )
    elif section == "historico":
        ctx["events"] = ctx["page_obj"] = Paginator(
            Atividade.objects.all(), 50
        ).get_page(request.GET.get("page"))
    elif section == "configuracoes":
        initial = dict(
            Configuracao.objects.filter(chave__in=StoreForm.base_fields).values_list(
                "chave", "valor"
            )
        )
        initial["whatsapp_configurado"] = initial.get("whatsapp_configurado") == "1"
        form = StoreForm(request.POST or None, request.FILES or None, initial=initial)
        if request.method == "POST" and form.is_valid():
            for key, value in form.cleaned_data.items():
                if key == "logo":
                    if not value:
                        continue
                    key, value = (
                        "logo_customizada",
                        "uploads/"
                        + default_storage.save(f"logo/{uuid4().hex}.webp", value),
                    )
                if isinstance(value, bool):
                    value = int(value)
                Configuracao.objects.update_or_create(
                    chave=key, defaults={"valor": "" if value is None else str(value)}
                )
            audit(request, section, "editar")
            messages.success(request, "Configurações salvas.")
            return redirect(request.path)
        ctx["form"] = form
    else:
        model, formclass = RESOURCES[section]
        rows = model.objects.all().order_by("pk")
        if model == Produto:
            rows = rows.select_related("categoria")
        if model == Oferta:
            rows = rows.select_related("produto")
        if model == Pessoa:
            rows = rows.filter(is_staff=section == "usuarios")
        if section == "clientes" and not request.GET.get("id"):
            term = request.GET.get("busca", "").strip()[:80]
            if term:
                rows = rows.filter(
                    Q(email__icontains=term)
                    | Q(first_name__icontains=term)
                    | Q(telefone__icontains=term)
                )
            rows = rows.annotate(
                n_itens=Count("item", distinct=True),
                n_favoritos=Count("favorito", distinct=True),
            )
        pk = request.GET.get("id")
        if (
            pk
            and model != Categoria
            and (not pk.isascii() or not pk.isdigit() or len(pk) > 18)
        ):
            raise Http404
        obj = (
            get_object_or_404(
                rows.select_for_update() if request.method == "POST" else rows, pk=pk
            )
            if pk
            else None
        )
        editing = pk or "novo" in request.GET or request.method == "POST"
        if editing:
            if (
                section == "clientes"
                and obj is None
                or section == "usuarios"
                and obj
                and obj.is_superuser
                and obj != request.user
            ):
                raise PermissionDenied
            form = formclass(request.POST or None, request.FILES or None, instance=obj)
            if section == "categorias" and obj:
                form.fields["id"].disabled = True
            if section == "usuarios" and obj == request.user:
                form.fields["is_active"].disabled = True
            if request.method == "POST":
                action = request.POST.get("acao", "salvar")
                if action == "senha_temporaria" and section == "clientes" and obj:
                    # Quem gera a senha consegue entrar na conta do cliente:
                    # por isso só o administrador principal pode fazer isso.
                    if not request.user.is_superuser:
                        raise PermissionDenied
                    temporary = secrets.token_urlsafe(16)
                    obj.set_password(temporary)
                    obj.deve_trocar_senha = True
                    obj.save(update_fields=["password", "deve_trocar_senha"])
                    Tentativa.objects.filter(
                        chave="login:id:"
                        + salted_hmac("login", obj.email.lower()).hexdigest()
                    ).delete()
                    audit(request, section, "senha temporária", pk)
                    ctx.update(temporary=temporary, form=form, obj=obj, deletable=True)
                    return render(request, "painel.html", ctx)
                if action == "excluir":
                    if (
                        not obj
                        or model == Pessoa
                        and (obj == request.user or obj.is_superuser)
                    ):
                        raise PermissionDenied
                    try:
                        with transaction.atomic():
                            obj.delete()
                    except ProtectedError:
                        form.add_error(None, "Este registro está em uso.")
                    else:
                        audit(request, section, "excluir", pk)
                        messages.success(request, "Registro excluído.")
                        return redirect(list_url)
                else:
                    if section == "ofertas":
                        prod = request.POST.get("produto", "")
                        if prod.isascii() and prod.isdigit() and len(prod) <= 18:
                            list(Produto.objects.select_for_update().filter(pk=prod))
                    if form.is_valid():
                        try:
                            with transaction.atomic():
                                item = form.save(commit=False)
                                if model == Produto:
                                    item.atualizado_em = timezone.now()
                                item.save()
                        except IntegrityError:
                            form.add_error(None, "Registro duplicado ou inconsistente.")
                        else:
                            audit(
                                request, section, "editar" if pk else "criar", item.pk
                            )
                            messages.success(request, "Alterações salvas." if pk else "Cadastro criado.")
                            return redirect(list_url)
            ctx.update(
                form=form,
                obj=obj,
                deletable=obj
                and obj != request.user
                and not getattr(obj, "is_superuser", False),
            )
        else:
            if model == Produto:
                term = list_params.get("busca", "").strip()
                if term:
                    rows = rows.filter(Q(nome__icontains=term) | Q(categoria__nome__icontains=term))
                status = list_params.get("situacao")
                if status in ("ativo", "inativo"):
                    rows = rows.filter(ativo=status == "ativo")
                rows = rows.order_by("nome", "pk")
            ctx["rows"] = ctx["page_obj"] = Paginator(rows, 30).get_page(
                request.GET.get("page")
            )
    return render(request, "painel.html", ctx)


def export(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        raise PermissionDenied
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="clientes-ofertas.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["nome", "email", "link_descadastro"])

    def safe(value):
        return (
            "'" + value
            if value.lstrip().startswith(("=", "+", "-", "@"))
            or value.startswith(("\t", "\r", "\n"))
            else value
        )

    for u in (
        Pessoa.objects.filter(is_active=True, is_staff=False, aceita_marketing=True)
        .order_by("first_name")
        .iterator()
    ):
        link = request.build_absolute_uri(
            "/descadastrar.php?token=" + signing.dumps(u.pk, salt="ofertas")
        )
        writer.writerow([safe(u.first_name), safe(u.email), link])
    audit(request, "clientes", "exportar")
    return response


# Tudo o que o site guarda no banco: catálogo, configurações, imagens enviadas
# (ArquivoMidia), clientes com listas e favoritos, administradores e o histórico.
# Fica de fora só o contador de tentativas de login (temporário).
BACKUP_APPS = ["catalogo", "contas", "painel"]
BACKUP_EXCLUIR = ["contas.tentativa"]


@require_POST
def backup(request):
    """Baixa uma cópia completa do banco (.json.gz), restaurável com
    `python manage.py restaurar_backup ARQUIVO --confirmar`.

    Só o administrador principal: o arquivo contém dados pessoais dos clientes
    e os hashes das senhas.
    """
    if not request.user.is_authenticated or not request.user.is_superuser:
        raise PermissionDenied
    arquivo = tempfile.NamedTemporaryFile(suffix=".json.gz", delete=False)
    arquivo.close()
    try:
        with gzip.open(arquivo.name, "wt", encoding="utf-8") as saida:
            call_command(
                "dumpdata",
                *BACKUP_APPS,
                exclude=BACKUP_EXCLUIR,
                natural_foreign=True,
                stdout=saida,
            )
        conteudo = open(arquivo.name, "rb")
    finally:
        os.unlink(arquivo.name)  # o arquivo aberto continua legível até o fim do envio
    audit(request, "configuracoes", "backup")
    nome = f"farmarela-backup-{timezone.localtime():%Y-%m-%d-%H%M}.json.gz"
    resposta = FileResponse(conteudo, as_attachment=True, filename=nome)
    resposta["Cache-Control"] = "private, no-store"
    return resposta
