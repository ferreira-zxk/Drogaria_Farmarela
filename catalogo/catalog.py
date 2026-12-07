import re
from urllib.parse import urlsplit

from django.db.models import OuterRef, Subquery
from django.utils import timezone

from .models import Oferta, Produto


def image_url(value, fallback=""):
    if re.fullmatch(
        r"(?:assets/(?:img/(?:produtos|banners)|icons)/[\w.-]+\.(?:svg|png|jpe?g|webp)|uploads/(?:produtos|banners|logo)/[\w.-]+\.(?:png|jpe?g|webp))",
        value or "",
        re.I,
    ):
        return "/" + value
    return fallback


def external(value):
    try:
        url = urlsplit(value or "")
        if (
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not re.search(r"[\s\\]", value)
        ):
            return value
    except ValueError:
        pass
    return ""


def active():
    today = timezone.localdate()
    prices = Oferta.objects.filter(
        produto_id=OuterRef("pk"),
        status="ativo",
        data_inicio__lte=today,
        data_fim__gte=today,
    ).order_by("preco_promocional", "pk")
    return (
        Produto.objects.filter(ativo=True)
        .select_related("categoria")
        .annotate(
            promo=Subquery(prices.values("preco_promocional")[:1]),
            promo_id=Subquery(prices.values("id")[:1]),
            promo_inicio=Subquery(prices.values("data_inicio")[:1]),
            promo_fim=Subquery(prices.values("data_fim")[:1]),
            promo_criado=Subquery(prices.values("criado_em")[:1]),
        )
    )


def product(p):
    return dict(
        id=p.pk,
        nome=p.nome,
        descricao=p.descricao,
        categoriaId=p.categoria_id,
        categoriaNome=p.categoria.nome,
        categoriaEmoji=p.categoria.emoji,
        destaque=p.destaque,
        imagem=image_url(p.imagem, "/assets/img/produtos/sem-foto.svg"),
        precoNormal=float(p.preco_normal),
        ativo=p.ativo,
        oferta={
            "id": p.promo_id,
            "dataInicio": p.promo_inicio.isoformat(),
            "dataFim": p.promo_fim.isoformat(),
            "precoPromocional": float(p.promo),
        }
        if p.promo
        else None,
        desconto=round(100 * (1 - p.promo / p.preco_normal)) if p.promo else 0,
    )
