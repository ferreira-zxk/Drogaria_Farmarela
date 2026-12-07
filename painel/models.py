from django.db import models


class Atividade(models.Model):
    quando = models.DateTimeField(auto_now_add=True)
    operador = models.BigIntegerField()
    acao = models.CharField(max_length=32)
    recurso = models.CharField(max_length=40)
    registro = models.CharField(max_length=80)

    class Meta:
        ordering = ["-quando"]
