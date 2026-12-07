from calendar import monthrange
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from contas.models import Item, Pessoa, Tentativa


def months_before(value, months):
    index = value.year * 12 + value.month - 1 - months
    year, month = divmod(index, 12)
    return value.replace(
        year=year, month=month + 1, day=min(value.day, monthrange(year, month + 1)[1])
    )


class Command(BaseCommand):
    help = "Revisa contas, itens e contadores vencidos. --aplicar efetiva a política de retenção."

    def add_arguments(self, parser):
        parser.add_argument("--aplicar", action="store_true")

    @transaction.atomic
    def handle(self, aplicar, **options):
        now = timezone.now()
        cutoff = months_before(now, 24)
        sets = [
            Pessoa.objects.filter(is_staff=False).filter(
                Q(last_login__lt=cutoff) | Q(last_login=None, date_joined__lt=cutoff)
            ),
            Item.objects.filter(atualizado_em__lt=months_before(now, 12)),
            Tentativa.objects.filter(inicio__lt=now - timedelta(days=1)),
        ]
        for qs in sets:
            self.stdout.write(f"{qs.model.__name__}: {qs.count()}")
            if aplicar:
                qs.delete()
