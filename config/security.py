class Headers:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-src https://www.google.com; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
        )
        if response.get("Content-Type", "").startswith(
            ("text/html", "application/json")
        ):
            response["Cache-Control"] = "private, no-store"
        return response


class Health:
    """Responde ao health check antes da validação de Host e do redirecionamento HTTPS.

    O Render faz a verificação pela rede interna, com Host como ``localhost:10000`` e
    sem X-Forwarded-Proto. Sem este atalho o Django recusaria o Host (ALLOWED_HOSTS)
    ou redirecionaria para HTTPS, e o deploy nunca ficaria ativo.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/health/" and request.method in ("GET", "HEAD"):
            from django.db import connection
            from django.http import JsonResponse

            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
            except Exception:
                return JsonResponse({"status": "erro"}, status=503)
            return JsonResponse({"status": "ok"})
        return self.get_response(request)


def bad_request(request, exception=None):
    """Página 400 que não depende de sessão nem de CSRF.

    O ``bad_request`` padrão do Django exige o token CSRF; como o projeto guarda o
    token na sessão, um Host inválido (barrado antes do SessionMiddleware) virava erro 500.
    """
    from django.http import HttpResponseBadRequest
    from django.template import loader

    return HttpResponseBadRequest(loader.get_template("400.html").render())
