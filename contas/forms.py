import re
from uuid import uuid4

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from .models import Pessoa


class Profile(forms.ModelForm):
    first_name = forms.CharField(label="Nome", max_length=120)
    email = forms.EmailField(label="E-mail", max_length=180)

    class Meta:
        model = Pessoa
        fields = ("first_name", "email", "telefone", "endereco", "aceita_marketing")
        labels = {
            "endereco": "Endereço",
            "aceita_marketing": "Quero receber ofertas por e-mail",
        }

    def clean_email(self):
        value = self.cleaned_data["email"].lower()
        if (
            Pessoa.objects.exclude(pk=self.instance.pk)
            .filter(email__iexact=value)
            .exists()
        ):
            raise forms.ValidationError(
                "Confira os dados informados ou recupere o acesso à conta."
            )
        return value

    def clean_telefone(self):
        raw = self.cleaned_data["telefone"]
        if raw and not re.fullmatch(r"[\d ()+.-]+", raw):
            raise forms.ValidationError("Informe um telefone válido com DDD.")
        digits = re.sub(r"\D", "", raw)
        if digits and len(digits) not in (10, 11, 12, 13):
            raise forms.ValidationError("Confira o DDD e o número.")
        return digits

    def save(self, commit=True):
        if "aceita_marketing" in self.changed_data:
            self.instance.marketing_atualizado_em = timezone.now()
        return super().save(commit)


class Signup(Profile):
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)
    confirmar = forms.CharField(label="Confirme a senha", widget=forms.PasswordInput)
    termos = forms.BooleanField(label="Li e aceito os Termos de Uso.")
    consentimento = forms.BooleanField(
        label="Autorizo salvar minha lista e meus favoritos na conta."
    )

    def clean_email(self):
        return self.cleaned_data["email"].lower()

    def _get_validation_exclusions(self):
        # The database enforces email uniqueness. An existing account receives
        # the same public registration response as a new one.
        return super()._get_validation_exclusions() | {"email"}

    def clean(self):
        data = super().clean()
        if data.get("senha") != data.get("confirmar"):
            self.add_error("confirmar", "As senhas precisam ser iguais.")
        if data.get("senha"):
            validate_password(
                data["senha"],
                Pessoa(
                    email=data.get("email", ""), first_name=data.get("first_name", "")
                ),
            )
        return data

    def save(self, commit=True):
        self.instance.username = uuid4().hex
        self.instance.termos_aceitos_em = self.instance.consentimento_em = (
            timezone.now()
        )
        self.instance.set_password(self.cleaned_data["senha"])
        return super().save(commit)


class Login(forms.Form):
    identificador = forms.CharField(label="E-mail ou usuário", max_length=180)
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput, max_length=512)
