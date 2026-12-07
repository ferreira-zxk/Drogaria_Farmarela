from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from catalogo.models import Produto


class Pessoa(AbstractUser):
    telefone = models.CharField(max_length=20, blank=True)
    endereco = models.CharField(max_length=255, blank=True)
    consentimento_em = models.DateTimeField(null=True)
    termos_aceitos_em = models.DateTimeField(null=True)
    aceita_marketing = models.BooleanField(default=False)
    marketing_atualizado_em = models.DateTimeField(null=True)
    deve_trocar_senha = models.BooleanField(default=False)
    legado_id = models.BigIntegerField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"), condition=~models.Q(email=""), name="email_unico"
            ),
            models.UniqueConstraint(
                fields=["is_staff", "legado_id"], name="id_legado_por_tipo"
            ),
        ]

    def __str__(self):
        return self.first_name or self.username


class Item(models.Model):
    cliente = models.ForeignKey(Pessoa, on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE)
    quantidade = models.PositiveSmallIntegerField()
    atualizado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cliente", "produto"], name="item_unico"),
            models.CheckConstraint(
                condition=models.Q(quantidade__range=(1, 99)), name="item_quantidade"
            ),
        ]


class Favorito(models.Model):
    cliente = models.ForeignKey(Pessoa, on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE)
    criado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cliente", "produto"], name="favorito_unico"
            )
        ]


class Tentativa(models.Model):
    chave = models.CharField(primary_key=True, max_length=191)
    inicio = models.DateTimeField(default=timezone.now)
    total = models.PositiveIntegerField(default=0)
