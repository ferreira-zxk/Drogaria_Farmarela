/**
 * site.js — interações genéricas do site público (Drogarias Farmarela)
 * Renderização de dados (produtos, banners) é feita pelo PHP no servidor;
 * este arquivo só cuida de comportamento de interface.
 */
(function () {
  "use strict";

  /* ---------------- Menu mobile ---------------- */
  function ativarMenuMobile() {
    const menu = document.getElementById("menu-mobile");
    const abrir = document.getElementById("botao-abrir-menu");
    const fechar = document.getElementById("botao-fechar-menu");
    if (!menu || !abrir || !fechar) return;

    const abrirMenu = () => { menu.classList.add("aberto"); document.body.style.overflow = "hidden"; };
    const fecharMenu = () => { menu.classList.remove("aberto"); document.body.style.overflow = ""; };
    abrir.addEventListener("click", abrirMenu);
    fechar.addEventListener("click", fecharMenu);
    menu.addEventListener("click", (e) => { if (e.target === menu) fecharMenu(); });
    menu.querySelectorAll("a").forEach((a) => a.addEventListener("click", fecharMenu));
  }

  /* ---------------- Carrossel do banner principal ---------------- */
  let slideAtual = 0;
  let heroTimer = null;

  function ativarHeroCarrossel() {
    const slides = document.querySelectorAll(".hero-slide");
    const dots = document.querySelectorAll(".hero-dots button");
    const btnAnterior = document.getElementById("hero-anterior");
    const btnProximo = document.getElementById("hero-proximo");
    if (slides.length === 0) return;

    function irPara(indice) {
      const total = slides.length;
      slideAtual = ((indice % total) + total) % total;
      slides.forEach((s, i) => s.classList.toggle("ativo", i === slideAtual));
      dots.forEach((d, i) => d.classList.toggle("ativo", i === slideAtual));
      reiniciarAutoplay();
    }
    function reiniciarAutoplay() {
      clearInterval(heroTimer);
      if (slides.length > 1) heroTimer = setInterval(() => irPara(slideAtual + 1), 6000);
    }

    dots.forEach((d, i) => d.addEventListener("click", () => irPara(i)));
    if (btnAnterior) btnAnterior.addEventListener("click", () => irPara(slideAtual - 1));
    if (btnProximo) btnProximo.addEventListener("click", () => irPara(slideAtual + 1));
    reiniciarAutoplay();
  }

  /* ---------------- Busca ao vivo (dropdown), via endpoint seguro ---------------- */
  function ativarBusca() {
    const input = document.getElementById("input-busca");
    const caixa = document.getElementById("resultados-busca");
    const form = document.getElementById("form-busca");
    if (!input || !caixa || !form) return;

    let controladorAtual = null;

    function fmt(n) {
      return Number(n || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    async function buscar(termo) {
      termo = termo.trim();
      if (termo.length < 2) { caixa.classList.remove("aberto"); caixa.innerHTML = ""; return; }

      if (controladorAtual) controladorAtual.abort();
      controladorAtual = new AbortController();

      try {
        const resp = await fetch("/api/busca.php?q=" + encodeURIComponent(termo), { signal: controladorAtual.signal });
        const produtos = await resp.json();
        caixa.innerHTML = "";

        if (!Array.isArray(produtos) || produtos.length === 0) {
          const vazio = document.createElement("div");
          vazio.className = "resultado-vazio";
          vazio.textContent = `Nenhum produto encontrado para "${termo}".`;
          caixa.appendChild(vazio);
        } else {
          produtos.forEach((p) => {
            const precoUnit = p.oferta ? p.oferta.precoPromocional : p.precoNormal;
            const item = document.createElement("a");
            item.className = "resultado-item";
            item.href = "/produto.php?id=" + encodeURIComponent(p.id);

            const img = document.createElement("img");
            img.src = p.imagem;
            img.alt = "";
            item.appendChild(img);

            const textos = document.createElement("span");
            const nome = document.createElement("span");
            nome.className = "nome";
            nome.textContent = p.nome; // textContent -> nunca interpretado como HTML
            const preco = document.createElement("span");
            preco.className = "preco";
            preco.textContent = "R$ " + fmt(precoUnit);
            textos.appendChild(nome);
            textos.appendChild(document.createElement("br"));
            textos.appendChild(preco);
            item.appendChild(textos);

            caixa.appendChild(item);
          });
        }
        caixa.classList.add("aberto");
      } catch (err) {
        if (err.name !== "AbortError") console.error("Erro na busca:", err);
      }
    }

    let temporizador = null;
    input.addEventListener("input", (e) => {
      clearTimeout(temporizador);
      temporizador = setTimeout(() => buscar(e.target.value), 220);
    });
    document.addEventListener("click", (e) => { if (!form.contains(e.target)) caixa.classList.remove("aberto"); });
  }

  /* ---------------- Contador regressivo simbólico (fim do dia) ---------------- */
  function iniciarContador() {
    const elH = document.getElementById("ct-h");
    const elM = document.getElementById("ct-m");
    const elS = document.getElementById("ct-s");
    if (!elH) return;
    function atualizar() {
      const agora = new Date();
      const fim = new Date();
      fim.setHours(23, 59, 59, 999);
      const diff = Math.max(0, fim - agora) / 1000;
      elH.textContent = String(Math.floor(diff / 3600)).padStart(2, "0");
      elM.textContent = String(Math.floor((diff % 3600) / 60)).padStart(2, "0");
      elS.textContent = String(Math.floor(diff % 60)).padStart(2, "0");
    }
    atualizar();
    setInterval(atualizar, 1000);
  }

  document.addEventListener("DOMContentLoaded", () => {
    ativarMenuMobile();
    ativarHeroCarrossel();
    ativarBusca();
    iniciarContador();
  });
})();
