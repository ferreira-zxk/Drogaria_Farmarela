from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection, transaction

from painel.views import BACKUP_APPS


class Command(BaseCommand):
    help = (
        "Restaura um backup baixado em Configurações › Backup do site. "
        "APAGA os dados atuais do banco e põe no lugar os do arquivo."
    )

    def add_arguments(self, parser):
        parser.add_argument("arquivo", help="Arquivo farmarela-backup-....json.gz")
        parser.add_argument(
            "--confirmar",
            action="store_true",
            help="Obrigatório: confirma que os dados atuais serão substituídos.",
        )

    def handle(self, arquivo, confirmar, **options):
        if not confirmar:
            raise CommandError(
                "Isto substitui TODOS os dados atuais. Rode de novo com --confirmar."
            )
        with transaction.atomic():
            # Tudo numa transação: se o arquivo tiver qualquer problema,
            # nada é apagado e o banco fica como estava.
            if connection.vendor == "postgresql":
                # Confirma restrições adiadas antes do TRUNCATE do flush.
                with connection.cursor() as cursor:
                    cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            call_command("flush", interactive=False, verbosity=0)
            call_command("loaddata", arquivo, verbosity=0)
        self.stdout.write(self.style.SUCCESS("Backup restaurado."))
        for app in BACKUP_APPS:
            self.stdout.write(f"  {app}: ok")
