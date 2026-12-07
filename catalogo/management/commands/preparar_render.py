import os

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, call_command
from django.db import connection, transaction

from catalogo.models import Banner, Categoria, Configuracao, Oferta, Produto


class Command(BaseCommand):
    help = "Inicializa o catálogo vazio e, opcionalmente, o primeiro administrador."

    @transaction.atomic
    def handle(self, **options):
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(19204967)")
        if not any(model.objects.exists() for model in (Categoria, Produto, Banner, Oferta, Configuracao)):
            call_command("carregar_exemplo")
        users = get_user_model().objects
        if os.getenv("DJANGO_SUPERUSER_PASSWORD") and not users.filter(is_superuser=True).exists():
            call_command("createsuperuser", interactive=False)
