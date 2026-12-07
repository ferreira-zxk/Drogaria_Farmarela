import re
from pathlib import Path

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from .catalog import active, external, image_url, product
from .models import Banner, Categoria


@require_safe
def page(request, pagina="index"):
    products = active()
    ctx = {"pagina": pagina, "categorias": Categoria.objects.all()}
    ctx["tituloPagina"] = {
        "index": "Ofertas e produtos em Confresa/MT",
        "servicos": "Serviços",
        "sobre": "Sobre nós",
        "contato": "Contato",
        "ofertas": "Ofertas do Dia",
        "categorias": "Categorias",
        "privacidade": "Política de Privacidade",
        "termos": "Termos de Uso",
        "produtos": "Produtos",
    }.get(pagina, "Produto") + " — Drogarias Farmarela"
    if pagina == "index":
        banners = list(Banner.objects.filter(status="ativo").order_by("ordem", "pk"))
        for b in banners:
            b.foto = image_url(b.imagem)
            b.href = external(b.link) or (
                b.link
                if re.fullmatch(
                    r"#[\w-]+|(?:produtos|ofertas|categorias|contato)\.php", b.link
                )
                else "/contato.php"
            )
            if b.link == "whatsapp":
                from .context import store

                b.href = store(request)["linkWhatsappTopo"]
        ctx.update(
            banners=banners,
            academia=[
                product(p)
                for p in products.filter(categoria_id="academia").order_by("-destaque", "pk")[:12]
            ],
            ofertas=[
                product(p)
                for p in products.filter(promo__isnull=False).order_by(
                    "-promo_criado", "pk"
                )[:24]
            ],
            destaques=[
                product(p)
                for p in products.filter(destaque=True).order_by("-criado_em", "pk")[
                    :24
                ]
            ],
            outrosSaude=[
                product(p)
                for p in products.filter(
                    categoria_id__in=["vitaminas", "medicamentos"]
                )[:12]
            ],
        )
        for category in ("higiene", "beleza", "cabelos", "bebes", "bucal"):
            ctx[category] = [
                product(p)
                for p in products.filter(categoria_id=category).order_by(
                    "-criado_em", "pk"
                )[:4]
            ]
    elif pagina in ("produtos", "ofertas"):
        term = request.GET.get("busca", "").strip()[:80]
        cat = request.GET.get("categoria", "")[:40]
        if cat:
            products = products.filter(categoria_id=cat)
        if term:
            products = products.filter(nome__icontains=term)
        if pagina == "ofertas":
            products = products.filter(promo__isnull=False)
        page_obj = Paginator(products, 24).get_page(request.GET.get("page"))
        ctx.update(
            page_obj=page_obj,
            termoBusca=term,
            categoriaSelecionada=cat,
            nomeCategoria=next((c.nome for c in ctx["categorias"] if c.pk == cat), ""),
        )
        ctx[pagina] = [product(p) for p in page_obj]
    elif pagina == "produto":
        raw = request.GET.get("id", "")
        if not re.fullmatch(r"[0-9]{1,18}", raw):
            raise Http404
        p = products.filter(pk=raw).first()
        if not p:
            raise Http404
        item = product(p)
        ctx.update(
            produto=item,
            tituloPagina=p.nome + " — Drogarias Farmarela",
            emOferta=item["oferta"],
            desconto=item["desconto"],
            relacionados=[
                product(r)
                for r in products.filter(categoria=p.categoria).exclude(pk=p.pk)[:8]
            ],
        )
    request.visible_products = [
        item
        for key in (
            "ofertas",
            "destaques",
            "outrosSaude",
            "academia",
            "relacionados",
            "produtos",
            "higiene",
            "beleza",
            "cabelos",
            "bebes",
            "bucal",
        )
        for item in ctx.get(key, [])
    ]
    if "produto" in ctx:
        request.visible_products.append(ctx["produto"])
    return render(request, pagina + ".html", ctx)


@require_safe
def list_products(request):
    raw = request.GET.get("ids", "")
    if not re.fullmatch(r"[0-9]{1,18}(,[0-9]{1,18}){0,99}", raw):
        return JsonResponse({"erro": "Identificadores inválidos."}, status=400)
    return JsonResponse(
        [product(p) for p in active().filter(pk__in=raw.split(","))], safe=False
    )


@require_safe
def search(request):
    q = request.GET.get("q", "").strip()[:80]
    return JsonResponse(
        [product(p) for p in active().filter(nome__icontains=q)[:10]]
        if len(q) >= 2
        else [],
        safe=False,
    )


@require_safe
def media(request, path):
    if not image_url("uploads/" + path):
        raise Http404
    if settings.STORAGES["default"]["BACKEND"] == "catalogo.storage.MidiaNoBanco":
        try:
            return FileResponse(default_storage.open(path, "rb"), filename=Path(path).name)
        except FileNotFoundError as exc:
            raise Http404 from exc
    file = Path(settings.MEDIA_ROOT) / path
    if not file.is_file() or not file.resolve().is_relative_to(
        Path(settings.MEDIA_ROOT).resolve()
    ):
        raise Http404
    return FileResponse(file.open("rb"))


@require_safe
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})
