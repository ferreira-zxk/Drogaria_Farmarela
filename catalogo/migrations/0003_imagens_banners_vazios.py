from django.db import migrations

# Imagens de fundo para os banners de demonstração que ainda não têm foto.
# Só preenche quem está com o campo vazio: banner que já tem imagem
# (enviada pelo painel ou a da Academia) não é tocado.
IMAGENS = {
    "azul": "assets/img/banners/ofertas-do-dia-azul.webp",
    "vermelho": "assets/img/banners/semana-de-ofertas-vermelho.webp",
    "amarelo": "assets/img/banners/cuide-de-voce-amarelo.webp",
}


def preencher(apps, schema_editor):
    Banner = apps.get_model("catalogo", "Banner")
    for cor, imagem in IMAGENS.items():
        Banner.objects.filter(cor=cor, imagem="").update(imagem=imagem)


class Migration(migrations.Migration):
    dependencies = [("catalogo", "0002_arquivo_midia")]
    operations = [migrations.RunPython(preencher, migrations.RunPython.noop)]
