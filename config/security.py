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


class LimiteAcessos:
    """Limita quantos acessos por minuto um mesmo IP faz sem estar logado.

    Protege páginas e APIs públicas (produto.php, produtos.php, api/busca.php,
    api/produtos/) contra robôs que copiam o catálogo ou sobrecarregam o servidor.
    Fotos (/uploads/), arquivos estáticos (/assets/) e o health check ficam de fora:
    uma única página de produtos carrega dezenas de imagens.

    A contagem fica no cache em memória de cada processo do gunicorn. Com 2
    workers, o limite efetivo fica entre 1x e 2x o valor configurado.
    Clientes e administradores logados não são limitados aqui; o login, o
    cadastro e a recuperação de senha têm limites próprios (contas.views.limited).
    """

    LIVRES = ("/uploads/", "/assets/", "/favicon.ico", "/health/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings

        limite = getattr(settings, "LIMITE_ACESSOS_POR_MINUTO", 0)
        user = getattr(request, "user", None)
        if (
            limite
            and not request.path.startswith(self.LIVRES)
            and not (user and user.is_authenticated)
        ):
            import time

            from django.core.cache import cache
            from django.http import HttpResponse
            from django.utils.crypto import salted_hmac

            from contas.views import client_ip

            agora = time.time()
            janela = int(agora // 60)
            chave = "acessos:%s:%d" % (
                salted_hmac("acessos", client_ip(request)).hexdigest(),
                janela,
            )
            if cache.add(chave, 1, timeout=120):
                total = 1
            else:
                try:
                    total = cache.incr(chave)
                except ValueError:  # a chave expirou entre o add e o incr
                    cache.set(chave, 1, timeout=120)
                    total = 1
            if total > limite:
                resposta = HttpResponse(
                    "Muitos acessos em pouco tempo. Aguarde um minuto e tente de novo.",
                    status=429,
                    content_type="text/plain; charset=utf-8",
                )
                resposta["Retry-After"] = str(60 - int(agora % 60) or 1)
                return resposta
        return self.get_response(request)


def bad_request(request, exception=None):
    """Página 400 que não depende de sessão nem de CSRF.

    O ``bad_request`` padrão do Django exige o token CSRF; como o projeto guarda o
    token na sessão, um Host inválido (barrado antes do SessionMiddleware) virava erro 500.
    """
    from django.http import HttpResponseBadRequest
    from django.template import loader

    return HttpResponseBadRequest(loader.get_template("400.html").render())
