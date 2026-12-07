from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class ArquivoMidia(models.Model):
    nome = models.CharField(max_length=255, primary_key=True)
    dados = models.BinaryField()


class Categoria(models.Model):
    id = models.SlugField(primary_key=True, max_length=40)
    nome = models.CharField(max_length=80)
    emoji = models.CharField(max_length=8, default="💊")
    ordem = models.IntegerField(default=0)

    class Meta:
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome


class Produto(models.Model):
    nome = models.CharField(max_length=180, db_index=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT)
    descricao = models.TextField(blank=True)
    imagem = models.CharField(
        max_length=255, default="assets/img/produtos/sem-foto.svg"
    )
    preco_normal = models.DecimalField(max_digits=10, decimal_places=2)
    destaque = models.BooleanField(default=False, db_index=True)
    ativo = models.BooleanField(default=True, db_index=True)
    criado_em = models.DateTimeField(default=timezone.now)
    atualizado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["nome", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(preco_normal__gt=0), name="produto_preco_positivo"
            )
        ]

    def __str__(self):
        return self.nome


class Oferta(models.Model):
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE)
    preco_promocional = models.DecimalField(max_digits=10, decimal_places=2)
    data_inicio = models.DateField()
    data_fim = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=[("ativo", "Ativo"), ("inativo", "Inativo")],
        default="ativo",
    )
    criado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["status", "data_inicio", "data_fim"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    data_fim__gte=models.F("data_inicio"), preco_promocional__gt=0
                ),
                name="oferta_datas_preco",
                violation_error_message="O último dia da oferta não pode ser antes do primeiro.",
            )
        ]

    def clean(self):
        if not (
            self.produto_id
            and self.data_inicio
            and self.data_fim
            and self.preco_promocional
        ):
            return
        if self.preco_promocional >= self.produto.preco_normal:
            raise ValidationError(
                "O preço promocional deve ser menor que o preço normal."
            )
        if (
            self.status == "ativo"
            and Oferta.objects.exclude(pk=self.pk)
            .filter(
                produto=self.produto,
                status="ativo",
                data_inicio__lte=self.data_fim,
                data_fim__gte=self.data_inicio,
            )
            .exists()
        ):
            raise ValidationError(
                "Já existe uma oferta ativa para este produto nesse período."
            )

    def __str__(self):
        return f"{self.produto} · {self.data_fim:%d/%m/%Y}"


class Banner(models.Model):
    titulo = models.CharField(max_length=150)
    descricao = models.CharField(max_length=255, blank=True)
    texto_botao = models.CharField(max_length=60, default="Ver ofertas")
    link = models.CharField(max_length=255, default="#ofertas")
    cor = models.CharField(
        max_length=10, choices=[(c, c.title()) for c in ("azul", "vermelho", "amarelo")]
    )
    imagem = models.CharField(max_length=255, blank=True)
    ordem = models.IntegerField(default=0)
    status = models.CharField(
        max_length=10, choices=Oferta._meta.get_field("status").choices, default="ativo"
    )

    def __str__(self):
        return self.titulo


class Configuracao(models.Model):
    chave = models.CharField(max_length=60, primary_key=True)
    valor = models.TextField(blank=True)

    def __str__(self):
        return self.chave
