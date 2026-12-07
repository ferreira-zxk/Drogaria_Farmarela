import hashlib
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.files.storage import FileSystemStorage
from django.core.management.base import BaseCommand, CommandError
from PIL import Image

from catalogo.catalog import image_url


class Command(BaseCommand):
    help = "Valida as imagens do diretório public/uploads do legado. --aplicar copia ao disco persistente."

    def add_arguments(self, parser):
        parser.add_argument("origem", type=Path)
        parser.add_argument("--aplicar", action="store_true")

    def handle(self, origem, aplicar, **options):
        if not origem.is_dir():
            raise CommandError("Diretório de origem ausente.")
        store = FileSystemStorage(location=settings.MEDIA_ROOT)
        count = 0
        for folder in ("produtos", "banners", "logo"):
            for file in sorted((origem / folder).glob("*")):
                if file.name in (".htaccess", ".gitkeep"):
                    continue
                name = f"{folder}/{file.name}"
                if (
                    not image_url("uploads/" + name)
                    or not file.resolve().is_relative_to(origem.resolve())
                    or not file.is_file()
                ):
                    raise CommandError("Caminho inesperado em " + name)
                if file.stat().st_size > 5 * 1024 * 1024:
                    raise CommandError("Imagem acima de 5 MB: " + name)
                with Image.open(file) as im:
                    expected = {
                        ".jpg": "JPEG",
                        ".jpeg": "JPEG",
                        ".png": "PNG",
                        ".webp": "WEBP",
                    }
                    if (
                        im.format != expected.get(file.suffix.lower())
                        or im.width * im.height > 16000000
                    ):
                        raise CommandError("Conteúdo incompatível em " + name)
                    im.verify()
                if store.exists(name):
                    with file.open("rb") as a, store.open(name) as b:
                        if (
                            hashlib.file_digest(a, "sha256").digest()
                            != hashlib.file_digest(b, "sha256").digest()
                        ):
                            raise CommandError("Destino contém outra imagem: " + name)
                elif aplicar:
                    with file.open("rb") as stream:
                        saved = store.save(name, File(stream))
                    if saved != name:
                        store.delete(saved)
                        raise CommandError("Cópia concorrente. Execute novamente.")
                count += 1
        self.stdout.write(f"{count} imagens verificadas.")
