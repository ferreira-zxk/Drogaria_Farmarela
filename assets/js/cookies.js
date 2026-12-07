/**
 * cookies.js — banner de cookies e consentimento (Drogarias Farmarela)
 * -----------------------------------------------------------------------
 * O site só usa um cookie NECESSÁRIO (farmarela_sessao), que não depende
 * de consentimento. O único conteúdo opcional que pode gravar cookies de
 * terceiros é o mapa do Google Maps. Por isso:
 *   - o iframe do mapa não vem no HTML; só é criado aqui, depois que o
 *     visitante permite (no banner ou no botão "Mostrar mapa");
 *   - "Só o necessário" e "Permitir" têm o mesmo destaque (recusar deve
 *     ser tão fácil quanto aceitar);
 *   - a escolha pode ser revista a qualquer momento pelo link
 *     "Preferências de cookies" no rodapé.
 *
 * A escolha fica guardada no próprio navegador (localStorage), sem ir
 * para o servidor. Se o navegador bloquear o armazenamento, a escolha
 * vale só para a página atual e o banner volta na próxima.
 * -----------------------------------------------------------------------
 */
(function () {
  "use strict";

  const CHAVE = "farmarelaConsentimentoCookies";
  const VERSAO = 1; // aumente se mudarem as categorias, para perguntar de novo

  let escolhaEmMemoria = null;

  function lerEscolha() {
    try {
      const salvo = JSON.parse(localStorage.getItem(CHAVE) || "null");
      if (salvo && salvo.versao === VERSAO && typeof salvo.mapa === "boolean") return salvo;
    } catch { /* armazenamento bloqueado ou valor inválido */ }
    return escolhaEmMemoria;
  }

  function salvarEscolha(permitirMapa) {
    escolhaEmMemoria = { versao: VERSAO, mapa: permitirMapa, data: new Date().toISOString() };
    try { localStorage.setItem(CHAVE, JSON.stringify(escolhaEmMemoria)); } catch { /* */ }
  }

  function carregarMapas() {
    document.querySelectorAll(".mapa-consentimento[data-mapa-src]").forEach((caixa) => {
      if (caixa.querySelector("iframe")) return;
      const iframe = document.createElement("iframe");
      iframe.src = caixa.dataset.mapaSrc; // validado no servidor (mapaEmbedValido)
      iframe.loading = "lazy";
      iframe.title = "Mapa de localização da Drogarias Farmarela";
      iframe.referrerPolicy = "no-referrer-when-downgrade";
      caixa.querySelector(".mapa-aviso")?.setAttribute("hidden", "");
      caixa.appendChild(iframe);
    });
  }

  function mapasCarregados() {
    return document.querySelector(".mapa-consentimento iframe") !== null;
  }

  const banner = () => document.getElementById("banner-cookies");

  function mostrarBanner(comEstadoAtual) {
    const b = banner();
    if (!b) return;
    const estado = document.getElementById("banner-cookies-estado");
    const escolha = lerEscolha();
    if (estado) {
      if (comEstadoAtual && escolha) {
        estado.textContent = escolha.mapa
          ? "Sua escolha atual: mapa do Google permitido."
          : "Sua escolha atual: só o necessário.";
        estado.hidden = false;
      } else {
        estado.hidden = true;
      }
    }
    b.hidden = false;
    if (comEstadoAtual) b.querySelector("[data-cookies]")?.focus();
  }

  function esconderBanner() {
    const b = banner();
    if (b) b.hidden = true;
  }

  function decidir(permitirMapa) {
    const tinhaMapa = mapasCarregados();
    salvarEscolha(permitirMapa);
    esconderBanner();
    if (permitirMapa) {
      carregarMapas();
    } else if (tinhaMapa) {
      // Retirar o consentimento: recarrega para remover o mapa já aberto.
      window.location.reload();
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const escolha = lerEscolha();
    if (escolha && escolha.mapa) carregarMapas();
    if (!escolha) mostrarBanner(false);

    document.body.addEventListener("click", (e) => {
      const opcao = e.target.closest("[data-cookies]");
      if (opcao) {
        decidir(opcao.dataset.cookies === "aceitar");
        return;
      }
      if (e.target.closest("[data-carregar-mapa]")) {
        // Clicar em "Mostrar mapa" é uma permissão explícita para o mapa.
        decidir(true);
        return;
      }
      if (e.target.closest("[data-abrir-cookies]")) {
        mostrarBanner(true);
      }
    });
  });
})();
