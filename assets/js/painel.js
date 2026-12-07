const painel = document.querySelector(".lateral");
const abrir = document.querySelector("#botao-menu-lateral");
const fechar = painel.querySelector(".fechar-menu");
const fundo = document.querySelector(".fundo-menu");
const conteudo = document.querySelector(".conteudo-painel");
const mobile = matchMedia("(max-width: 860px)");

function mostrarMenu(aberto) {
  painel.inert = mobile.matches && !aberto;
  painel.classList.toggle("aberta", aberto);
  abrir.setAttribute("aria-expanded", String(aberto));
  fundo.hidden = !aberto;
  conteudo.inert = aberto;
  if (aberto) fechar.focus();
  else if (mobile.matches) abrir.focus();
}

abrir.addEventListener("click", () => mostrarMenu(true));
fechar.addEventListener("click", () => mostrarMenu(false));
fundo.addEventListener("click", () => mostrarMenu(false));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !fundo.hidden) mostrarMenu(false);
});
mobile.addEventListener("change", () => mostrarMenu(false));
painel.inert = mobile.matches;
