import re
from decimal import Decimal
from io import BytesIO
from uuid import uuid4

from django import forms
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils.formats import number_format
from PIL import Image, ImageOps

from catalogo.catalog import external
from catalogo.models import Banner, Oferta, Produto
from contas.models import Pessoa


def campo_preco(label, help_text=""):
    """Preço digitado do jeito brasileiro: "19,90" (também aceita "19.90").

    Não usa <input type="number">: nele a vírgula é descartada por vários
    navegadores, e "12,90" chegava ao servidor como 1290, sem aviso.
    Com localize=True o Django converte a vírgula decimal (LANGUAGE_CODE pt-br).
    """
    return forms.DecimalField(
        label=label,
        help_text=help_text,
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        localize=True,
        error_messages={
            "invalid": "Digite um valor como 19,90.",
            "min_value": "O valor precisa ser maior que zero.",
            "max_decimal_places": "Use no máximo dois dígitos depois da vírgula.",
        },
        widget=forms.TextInput(
            attrs={"inputmode": "decimal", "placeholder": "Ex.: 19,90", "autocomplete": "off"}
        ),
    )


def raster(file):
    if file.size > 5 * 1024 * 1024:
        raise ValidationError("O limite é de 5 MB.")
    try:
        with Image.open(file) as image:
            if (
                image.format not in {"JPEG", "PNG", "WEBP"}
                or image.width * image.height > 16000000
            ):
                raise ValidationError("Envie JPEG, PNG ou WebP de até 16 megapixels.")
            image.load()
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((1920, 1920))
            out = BytesIO()
            image.save(out, "WEBP", quality=85)
            return ContentFile(out.getvalue())
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("Arquivo de imagem inválido.") from exc


class Picture(forms.ModelForm):
    foto = forms.FileField(label="Enviar imagem", required=False)
    galeria = forms.ChoiceField(label="Imagem do projeto", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        directory = "produtos" if self._meta.model == Produto else "banners"
        names = sorted(
            p
            for p in (settings.BASE_DIR / "assets/img" / directory).iterdir()
            if p.suffix.lower() in {".svg", ".webp", ".png", ".jpg", ".jpeg"}
        )
        self.fields["galeria"].choices = [("", "Manter imagem")] + [
            ("assets/img/" + directory + "/" + p.name, p.stem) for p in names
        ]

    def clean_foto(self):
        file = self.cleaned_data.get("foto")
        return raster(file) if file else None

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data["galeria"]:
            obj.imagem = self.cleaned_data["galeria"]
        if self.cleaned_data["foto"]:
            folder = "produtos" if isinstance(obj, Produto) else "banners"
            obj.imagem = "uploads/" + default_storage.save(
                f"{folder}/{uuid4().hex}.webp", self.cleaned_data["foto"]
            )
        if commit:
            obj.save()
        return obj


class ProductForm(Picture):
    preco_normal = campo_preco("Preço normal (R$)")

    class Meta:
        model = Produto
        fields = ("nome", "categoria", "descricao", "preco_normal", "destaque", "ativo")
        labels = {"descricao": "Descrição", "preco_normal": "Preço normal"}


class ProdutoComPreco(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        texto = f"{obj.nome} · R$ {number_format(obj.preco_normal, 2, use_l10n=True)}"
        return texto if obj.ativo else texto + " (inativo)"


class OfertaForm(forms.ModelForm):
    produto = ProdutoComPreco(
        queryset=Produto.objects.order_by("nome", "pk"),
        label="Produto",
        empty_label="Selecione um produto do catálogo",
        help_text="O valor ao lado do nome é o preço normal do produto.",
    )
    preco_promocional = campo_preco(
        "Preço da oferta (R$)",
        "Valor que o cliente vai pagar. Precisa ser menor que o preço normal.",
    )

    class Meta:
        model = Oferta
        fields = ("produto", "preco_promocional", "data_inicio", "data_fim", "status")
        labels = {
            "data_inicio": "Primeiro dia da oferta",
            "data_fim": "Último dia da oferta",
            "status": "Exibição no catálogo",
        }
        help_texts = {
            "data_fim": "Para uma oferta de um dia só, use a mesma data nos dois campos."
        }
        widgets = {
            k: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
            for k in ("data_inicio", "data_fim")
        }


class BannerForm(Picture):
    class Meta:
        model = Banner
        fields = (
            "titulo",
            "descricao",
            "texto_botao",
            "link",
            "cor",
            "ordem",
            "status",
        )
        labels = {
            "titulo": "Título",
            "descricao": "Descrição",
            "texto_botao": "Texto do botão",
        }

    def clean_link(self):
        link = self.cleaned_data["link"]
        if not (
            external(link)
            or re.fullmatch(
                r"whatsapp|#[\w-]+|(?:produtos|ofertas|categorias|contato)\.php", link
            )
        ):
            raise ValidationError(
                "Use um destino interno, whatsapp ou um endereço HTTPS."
            )
        return link


class Operator(forms.ModelForm):
    senha = forms.CharField(
        label="Nova senha temporária", required=False, widget=forms.PasswordInput
    )

    class Meta:
        model = Pessoa
        fields = ("username", "first_name", "email", "is_active")
        labels = {"username": "Usuário", "first_name": "Nome", "is_active": "Ativo"}

    def clean_senha(self):
        value = self.cleaned_data["senha"]
        if value:
            validate_password(value, self.instance)
        elif not self.instance.pk:
            raise ValidationError("Informe a senha inicial.")
        return value

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.is_staff = True
        if self.cleaned_data["senha"]:
            obj.set_password(self.cleaned_data["senha"])
            obj.deve_trocar_senha = True
        if commit:
            obj.save()
        return obj


class StoreForm(forms.Form):
    nome_farmacia = forms.CharField(max_length=150)
    endereco = forms.CharField(label="Endereço", max_length=255, required=False)
    horario = forms.CharField(label="Horário", max_length=180, required=False)
    whatsapp = forms.RegexField(
        r"^[0-9]{10,15}$", required=False, label="WhatsApp com código do país"
    )
    whatsapp_configurado = forms.BooleanField(required=False, label="Ativar WhatsApp")
    telefone = forms.CharField(max_length=30, required=False)
    instagram = forms.URLField(required=False)
    facebook = forms.URLField(required=False)
    mapa_embed = forms.URLField(required=False, label="Mapa incorporado do Google")
    # Texto em vez de number: aceita "-10,6515" com vírgula (ver campo_preco).
    loja_latitude = forms.DecimalField(
        min_value=-90, max_value=90, required=False, localize=True,
        widget=forms.TextInput(attrs={"inputmode": "text", "placeholder": "Ex.: -10,6515535"}),
    )
    loja_longitude = forms.DecimalField(
        min_value=-180, max_value=180, required=False, localize=True,
        widget=forms.TextInput(attrs={"inputmode": "text", "placeholder": "Ex.: -51,5699197"}),
    )
    razao_social = forms.CharField(label="Razão social", max_length=180, required=False)
    cnpj = forms.CharField(max_length=18, required=False)
    email_privacidade = forms.EmailField(required=False)
    logo = forms.FileField(required=False)

    def clean_cnpj(self):
        raw = self.cleaned_data["cnpj"]
        if not raw:
            return ""
        digits = re.sub(r"[./-]", "", raw)
        if not re.fullmatch(r"[0-9]{14}", digits) or len(set(digits)) == 1:
            raise ValidationError("CNPJ inválido.")
        for size in (12, 13):
            weights = list(range(size - 7, 1, -1)) + list(range(9, 1, -1))
            rest = sum(int(d) * w for d, w in zip(digits[:size], weights)) % 11
            if int(digits[size]) != (0 if rest < 2 else 11 - rest):
                raise ValidationError("Confira os dígitos verificadores do CNPJ.")
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"

    def clean_logo(self):
        file = self.cleaned_data.get("logo")
        return raster(file) if file else None

    def clean(self):
        data = super().clean()
        if data.get("whatsapp_configurado") and not data.get("whatsapp"):
            self.add_error("whatsapp", "Informe o número antes de ativar.")
        for key in ("instagram", "facebook", "mapa_embed"):
            if data.get(key) and not external(data[key]):
                self.add_error(key, "Use um endereço HTTPS.")
        if data.get("mapa_embed") and not data["mapa_embed"].startswith(
            "https://www.google.com/maps"
        ):
            self.add_error("mapa_embed", "Use um mapa do Google.")
        return data
