(() => {
  const chave = "farmarela-tema";
  const raiz = document.documentElement;
  function aplicar(valor) {
    const escuro = valor !== "claro";
    raiz.dataset.tema = escuro ? "escuro" : "claro";
    document.querySelectorAll("[data-alternar-tema]").forEach(botao => {
      botao.setAttribute("aria-pressed", String(escuro));
      botao.title = escuro ? "Usar modo claro" : "Usar modo escuro";
    });
  }
  let salvo;
  try { salvo = localStorage.getItem(chave); } catch {}
  aplicar(salvo);
  document.addEventListener("DOMContentLoaded", () => {
    aplicar(raiz.dataset.tema);
    document.querySelectorAll("[data-alternar-tema]").forEach(botao => {
      botao.hidden = false;
      botao.addEventListener("click", () => {
        const tema = raiz.dataset.tema === "escuro" ? "claro" : "escuro";
        aplicar(tema);
        try { localStorage.setItem(chave, tema); } catch {}
      });
    });
  });
  window.addEventListener("storage", evento => {
    if (evento.key === chave || evento.key === null) aplicar(evento.newValue);
  });
})();
