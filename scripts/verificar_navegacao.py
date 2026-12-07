"""Smoke test with a local catalog copy. No message is sent to WhatsApp."""

import os
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

base = os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000")
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=os.getenv("CHROME_PATH") or None, headless=True
    )
    for width, height in ((1440, 900), (390, 844)):
        ctx = browser.new_context(
            viewport={"width": width, "height": height}, locale="pt-BR"
        )
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.add_init_script(
            "window.open=(url)=>{window.destinoTeste=url}; Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition:(ok,no)=>no()}})"
        )
        page.goto(base)
        page.locator('[data-cookies="recusar"]').click()
        assert page.locator(".hero-slide.ativo").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if width < 500:
            page.locator("#botao-abrir-sidebar-mobile").click()
            assert page.locator("#sidebar").get_attribute("data-expandida") == "true"
            page.locator("#botao-alternar-sidebar").click()
        page.locator("[data-add-lista]").first.click()
        if width < 500:
            page.locator("#botao-abrir-sidebar-mobile").click()
        page.locator("[data-abrir-lista]").click()
        page.get_by_label("Aumentar quantidade").click()
        page.locator("#botao-enviar-lista").click()
        page.wait_for_function("Boolean(window.destinoTeste)")
        url = urlsplit(page.evaluate("window.destinoTeste"))
        assert url.netloc == "wa.me" and "2 unidades" in parse_qs(url.query)["text"][0]
        page.locator(".fechar-gaveta").click()
        page.goto(base + "/produtos.php")
        page.locator("#input-busca").fill("shampoo")
        page.locator("#resultados-busca a").first.click()
        assert "produto.php?id=" in page.url
        assert not errors, errors
        ctx.close()
        print(
            f"OK {width}x{height}: navegação, busca, lista, quantidade e mensagem WhatsApp."
        )
    browser.close()
