from django.shortcuts import redirect


class PasswordChange:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.user.is_authenticated
            and request.user.deve_trocar_senha
            and request.path not in ("/senha/", "/sair.php", "/admin/logout.php")
        ):
            return redirect("/senha/")
        return self.get_response(request)


class PainelInativo:
    """Desconecta administradores depois de ADMIN_INATIVIDADE sem uso.

    A cada acesso o prazo é renovado; se o administrador ficar parado além
    dele, a sessão expira e o próximo acesso pede login de novo. Clientes
    continuam com a regra de sempre (sessão até fechar o navegador).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings

        if request.user.is_authenticated and request.user.is_staff:
            request.session.set_expiry(settings.ADMIN_INATIVIDADE)
        return self.get_response(request)
