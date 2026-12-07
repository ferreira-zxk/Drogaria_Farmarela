/**
 * conta.js — conta OPCIONAL de cliente (Drogarias Farmarela)
 * -----------------------------------------------------------------------
 * - Envia dados para as rotas da conta (api/lista.php, api/favoritos.php)
 *   com o token CSRF da página no cabeçalho X-CSRF-Token.
 * - Botões de favorito (coração): sem login, levam para a tela de entrar;
 *   com login, marcam/desmarcam o produto na conta.
 *
 * window.FARMARELA_CLIENTE vem do rodapé (null quando não há login).
 * -----------------------------------------------------------------------
 */
(function () {
  "use strict";

  const cliente = window.FARMARELA_CLIENTE || null;
  const metaCsrf = document.querySelector('meta[name="csrf-token"]');
  const tokenCsrf = metaCsrf ? metaCsrf.getAttribute("content") : "";

  /** POST JSON para uma rota da conta. `keepalive` deixa a requisição
   *  terminar mesmo se a pessoa mudar de página logo em seguida. */
  async function postJson(url, dados) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": tokenCsrf },
      body: JSON.stringify(dados),
      credentials: "same-origin",
      keepalive: true,
    });
    let corpo = null;
    try { corpo = await resp.json(); } catch { /* sem corpo JSON */ }
    if (!resp.ok) throw new Error((corpo && corpo.erro) || "Falha na comunicação com o site.");
    return corpo;
  }

  const favoritos = new Set(cliente ? cliente.favoritos || [] : []);

  function aplicarEstadoFavorito(botao) {
    const id = Number(botao.dataset.favorito);
    const ativo = favoritos.has(id);
    botao.classList.toggle("ativo", ativo);
    botao.setAttribute("aria-pressed", ativo ? "true" : "false");
    botao.setAttribute("aria-label", ativo ? "Remover dos favoritos" : "Adicionar aos favoritos");
    botao.title = ativo ? "Remover dos favoritos" : "Favoritar";
  }

  function atualizarFavoritosNoDOM() {
    document.querySelectorAll("[data-favorito]").forEach(aplicarEstadoFavorito);
  }

  document.addEventListener("DOMContentLoaded", () => {
    atualizarFavoritosNoDOM();

    document.body.addEventListener("click", async (e) => {
      const botao = e.target.closest("[data-favorito]");
      if (!botao) return;
      e.preventDefault();

      if (!cliente) {
        const voltar = window.FARMARELA_VOLTAR || "index.php";
        window.location.href = "/entrar.php?voltar=" + encodeURIComponent(voltar);
        return;
      }

      const id = Number(botao.dataset.favorito);
      botao.disabled = true;
      try {
        const resposta = await postJson("/api/favoritos.php", { produtoId: id });
        if (resposta.favorito) favoritos.add(id);
        else favoritos.delete(id);
        atualizarFavoritosNoDOM();
      } catch (erro) {
        window.alert(erro.message);
      } finally {
        botao.disabled = false;
      }
    });
  });

  window.FarmarelaConta = { cliente, postJson };
})();
