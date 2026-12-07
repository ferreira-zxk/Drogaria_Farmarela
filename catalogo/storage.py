from django.core.files.base import ContentFile
from django.core.files.storage import Storage

from .models import ArquivoMidia


class MidiaNoBanco(Storage):
    def _save(self, name, content):
        ArquivoMidia.objects.create(nome=name, dados=content.read())
        return name

    def exists(self, name):
        return ArquivoMidia.objects.filter(pk=name).exists()

    def _open(self, name, mode="rb"):
        try:
            data = ArquivoMidia.objects.values_list("dados", flat=True).get(pk=name)
        except ArquivoMidia.DoesNotExist as exc:
            raise FileNotFoundError(name) from exc
        return ContentFile(bytes(data), name=name)

    def delete(self, name):
        ArquivoMidia.objects.filter(pk=name).delete()

    def url(self, name):
        return "/uploads/" + name
