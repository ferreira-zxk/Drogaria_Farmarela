import json
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalogo.models import Banner, Categoria, Configuracao, Oferta, Produto


class Command(BaseCommand):
    help = "Carrega o mostruário original exclusivamente em catálogo vazio."

    @transaction.atomic
    def handle(self, **options):
        models = (Configuracao, Categoria, Produto, Oferta, Banner)
        if any(model.objects.exists() for model in models):
            raise CommandError("O catálogo de destino deve estar vazio.")
        data = json.loads(
            (Path(__file__).resolve().parents[2] / "original.json").read_text(
                encoding="utf8"
            )
        )
        original_products = []
        for table, model in zip(
            ("configuracoes", "categorias", "produtos", "ofertas", "banners"), models
        ):
            for row in data[table]:
                if model == Oferta:
                    for field in ("data_inicio", "data_fim"):
                        row[field] = timezone.localdate() + timedelta(
                            days=int(row[field])
                        )
                    row["produto"] = original_products[row.pop("produto_id") - 1]
                obj = model.objects.create(**row)
                if model == Produto:
                    original_products.append(obj)
