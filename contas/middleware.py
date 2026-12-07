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
