"""Read a consistent legacy PostgreSQL snapshot into an empty Django database."""

import os
import re
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError, no_style
from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from psycopg import sql
from psycopg.rows import dict_row

from catalogo.catalog import image_url
from catalogo.models import Banner, Categoria, Configuracao, Oferta, Produto
from contas.models import Favorito, Item, Pessoa, Tentativa

PUBLIC_HASH = "$2y$10$rQaggHy4Kp6.bkpMKi7TUuCIr2VWP7hEqSUroEkV/rfbtCbIFtnWy"


def password(encoded):
    if encoded != PUBLIC_HASH and re.fullmatch(
        r"\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}", encoded
    ):
        return "bcrypt$" + encoded
    # Random unknown password permits Django's email recovery flow.
    return make_password(uuid4().hex + uuid4().hex)


class Command(BaseCommand):
    help = "Importação em destino vazio. Simula por padrão; --aplicar confirma."

    def add_arguments(self, parser):
        parser.add_argument("--aplicar", action="store_true")
        parser.add_argument(
            "--fuso",
            required=True,
            help="Fuso dos TIMESTAMP sem offset na origem, por exemplo UTC.",
        )

    @transaction.atomic
    def handle(self, aplicar, fuso, **options):
        models = (
            Categoria,
            Produto,
            Oferta,
            Banner,
            Configuracao,
            Pessoa,
            Favorito,
            Item,
            Tentativa,
        )
        if not os.getenv("LEGACY_DATABASE_URL"):
            raise CommandError("Defina LEGACY_DATABASE_URL.")
        zone = ZoneInfo(fuso)
        with connection.cursor() as cursor:
            for m in models:
                cursor.execute(
                    sql.SQL("LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE").format(
                        sql.Identifier(m._meta.db_table)
                    )
                )
        if any(m.objects.exists() for m in models):
            raise CommandError("Importação recusada: o destino contém registros.")
        clients = {}
        with psycopg.connect(
            os.environ["LEGACY_DATABASE_URL"], row_factory=dict_row
        ) as source:
            source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")

            def rows(table):
                with source.cursor(name="read_" + table) as cur:
                    cur.execute(
                        sql.SQL("SELECT * FROM {}").format(sql.Identifier(table))
                    )
                    for data in cur:
                        for k, v in data.items():
                            if isinstance(v, datetime) and v.tzinfo is None:
                                data[k] = v.replace(tzinfo=zone)
                        yield data

            for table, m in (
                ("categorias", Categoria),
                ("produtos", Produto),
                ("ofertas", Oferta),
                ("banners", Banner),
                ("configuracoes", Configuracao),
            ):
                for row in rows(table):
                    for field in ("descricao", "imagem", "valor"):
                        if field in row and row[field] is None:
                            row[field] = ""
                    ref = row.get("imagem") or (
                        row.get("valor")
                        if row.get("chave") == "logo_customizada"
                        else ""
                    )
                    if ref:
                        path = image_url(ref)
                        if not path:
                            raise CommandError(
                                f"Imagem inválida em {table}, registro {row.get('id', 'logo')}."
                            )
                        file = (
                            (settings.MEDIA_ROOT / path.removeprefix("/uploads/"))
                            if path.startswith("/uploads/")
                            else settings.BASE_DIR / path[1:]
                        )
                        if not file.is_file():
                            raise CommandError(
                                f"Imagem ausente: {ref}. Copie a mídia antes da importação."
                            )
                    obj = m(**row)
                    obj.full_clean()
                    obj.save(force_insert=True)
            for staff, table in ((True, "usuarios"), (False, "clientes")):
                for row in rows(table):
                    pk = row["id"]
                    user = Pessoa.objects.create(
                        username=row["usuario"] if staff else uuid4().hex,
                        legado_id=pk,
                        is_staff=staff,
                        is_superuser=bool(row.get("principal", 0)),
                        is_active=bool(row["ativo"]),
                        first_name=row["nome"],
                        email=row.get("email", "").lower(),
                        password=password(row["senha_hash"]),
                        date_joined=row["criado_em"],
                        last_login=row.get("ultimo_acesso_em"),
                        telefone=row.get("telefone") or "",
                        endereco=row.get("endereco") or "",
                        deve_trocar_senha=bool(row["deve_trocar_senha"]),
                        termos_aceitos_em=row.get("termos_aceitos_em"),
                        consentimento_em=row.get("consentimento_em"),
                        aceita_marketing=bool(row.get("aceita_marketing", 0)),
                        marketing_atualizado_em=row.get("marketing_atualizado_em"),
                    )
                    if not staff:
                        clients[pk] = user.pk
            for table, m in (
                ("cliente_favoritos", Favorito),
                ("cliente_lista_itens", Item),
            ):
                for row in rows(table):
                    row["cliente_id"] = clients[row["cliente_id"]]
                    m.objects.create(**row)
            for row in rows("tentativas_login"):
                ident = row["identificador"]
                by_email = ident.startswith("cliente:")
                key = ("login:id:" if by_email else "login:") + salted_hmac(
                    "login", ident.removeprefix("cliente:")
                ).hexdigest()
                locked = row["bloqueado_ate"] and row["bloqueado_ate"] > timezone.now()
                Tentativa.objects.create(
                    chave=key,
                    inicio=timezone.now() if locked else row["atualizado_em"],
                    total=41 if locked else row["tentativas"],
                )
        with connection.cursor() as cursor:
            for stmt in connection.ops.sequence_reset_sql(no_style(), models):
                cursor.execute(stmt)
        for model in models:
            self.stdout.write(f"{model.__name__}: {model.objects.count()}")
        if not aplicar:
            transaction.set_rollback(True)
        self.stdout.write(
            "Importação confirmada."
            if aplicar
            else "Simulação concluída; transação revertida."
        )
