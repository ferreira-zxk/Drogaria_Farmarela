import re
from urllib.parse import quote

from .catalog import active, external, image_url, product
from .models import Configuracao


def store(request):
    if request.path.startswith("/admin/"):
        return {}
    cfg = dict(
        Configuracao.objects.exclude(
            chave__in=["segredo_app", "limpeza_ultimo_resultado"]
        ).values_list("chave", "valor")
    )
    name = cfg.get("nome_farmacia") or "Drogarias Farmarela"
    number = cfg.get("whatsapp", "")
    ready = cfg.get("whatsapp_configurado") == "1" and bool(
        re.fullmatch(r"[0-9]{10,15}", number)
    )
    link = (
        "https://wa.me/"
        + number
        + "?text="
        + quote("Olá, " + name + "! Vim pelo site e gostaria de mais informações.")
        if ready
        else "/contato.php"
    )
    address = cfg.get("endereco", "")
    maps = external(cfg.get("mapa_embed"))
    account = None
    if request.user.is_authenticated and not request.user.is_staff:
        u = request.user
        account = dict(
            id=u.pk,
            nome=u.first_name,
            telefone=u.telefone,
            endereco=u.endereco,
            lista=[
                dict(produtoId=p, quantidade=q)
                for p, q in u.item_set.filter(produto__ativo=True).values_list(
                    "produto_id", "quantidade"
                )
            ],
            favoritos=list(
                u.favorito_set.filter(produto__ativo=True).values_list(
                    "produto_id", flat=True
                )
            ),
        )
    visible = {p["id"]: p for p in getattr(request, "visible_products", [])}
    if account:
        missing = [
            i["produtoId"] for i in account["lista"] if i["produtoId"] not in visible
        ]
        visible.update((p.pk, product(p)) for p in active().filter(pk__in=missing))

    def coord(key):
        try:
            return float(cfg[key])
        except (ValueError, KeyError):
            return None

    return dict(
        config=cfg,
        logoAtual=image_url(
            cfg.get("logo_customizada"), "/assets/icons/logo-header.png"
        ),
        tituloPagina=name,
        descricaoPagina="Produtos e ofertas em Confresa/MT.",
        cliente=account,
        clienteAtual=account,
        js_config=dict(
            nome=name,
            whatsapp=number,
            whatsappConfigurado=ready,
            lojaLat=coord("loja_latitude"),
            lojaLng=coord("loja_longitude"),
        ),
        catalogo=[
            {
                k: v
                for k, v in item.items()
                if k in ("id", "nome", "precoNormal", "oferta", "imagem")
            }
            for item in visible.values()
        ],
        whatsappConfigurado=ready,
        whatsappOk=ready,
        linkWhatsappTopo=link,
        linkWhatsappPrivacidade=link if ready else "",
        linkComoChegar="https://www.google.com/maps/dir/?api=1&destination="
        + quote(address),
        linkInstagram=external(cfg.get("instagram")),
        linkFacebook=external(cfg.get("facebook")),
        mapaSeguro=maps if maps.startswith("https://www.google.com/maps") else "",
        nomeFarmacia=name,
        cnpj=cfg.get("cnpj"),
        razaoSocial=cfg.get("razao_social"),
        enderecoFarmacia=address,
        emailContato=cfg.get("email_privacidade"),
        emailPrivacidade=cfg.get("email_privacidade"),
        telefoneFarmacia=cfg.get("telefone"),
        tituloLocalizacao="📍 Nossa Localização",
        eyebrowLocalizacao="Visite nossa loja",
        tituloServicos="💚 Nossos Serviços",
        eyebrowServicos="Como podemos ajudar",
    )
