/**
 * Glassy Sidebar — barra lateral de navegação expansível.
 *
 * Comportamento:
 *  - Desktop (>860px): recolhida (~64px, só ícones) por padrão; o botão no
 *    topo expande para ~228px (mostrando os nomes) e empurra o conteúdo.
 *  - Mobile/tablet retrato (<=860px): a barra abre como um painel por cima
 *    do conteúdo (overlay), com um fundo escurecido; fecha pelo botão,
 *    tocando fora (no fundo) ou pressionando Esc.
 *  - Nunca confia em JS para decidir destino de link nem controle de
 *    acesso: isso continua 100% no servidor. Este script só controla a
 *    exibição/estado visual da navegação.
 */
(function () {
  'use strict';

  const sidebar = document.getElementById('sidebar');
  const botaoAlternar = document.getElementById('botao-alternar-sidebar');
  const botaoAbrirMobile = document.getElementById('botao-abrir-sidebar-mobile');
  const backdrop = document.getElementById('sidebar-backdrop');

  if (!sidebar || !botaoAlternar) return;

  const consultaMobile = window.matchMedia('(max-width: 860px)');

  function ehMobile() {
    return consultaMobile.matches;
  }

  function lerPreferenciaSalva() {
    try {
      return sessionStorage.getItem('farmarela_sidebar_expandida') !== '0';
    } catch (e) {
      return false;
    }
  }

  function salvarPreferencia(expandida) {
    try {
      sessionStorage.setItem('farmarela_sidebar_expandida', expandida ? '1' : '0');
    } catch (e) {
      /* armazenamento indisponível (modo privado etc.) — segue sem persistir */
    }
  }

  function aplicarEstado(expandida, opts) {
    opts = opts || {};
    sidebar.setAttribute('data-expandida', expandida ? 'true' : 'false');
    botaoAlternar.setAttribute('aria-expanded', expandida ? 'true' : 'false');
    botaoAlternar.setAttribute('aria-label', expandida ? 'Recolher menu de navegação' : 'Expandir menu de navegação');

    if (botaoAbrirMobile) {
      botaoAbrirMobile.setAttribute('aria-expanded', expandida ? 'true' : 'false');
    }

    sidebar.inert = ehMobile() && !expandida;
    if (ehMobile()) {
      document.body.classList.remove('sidebar-expandida-layout');
      if (backdrop) backdrop.hidden = !expandida;
      document.body.style.overflow = expandida ? 'hidden' : '';
    } else {
      document.body.classList.toggle('sidebar-expandida-layout', expandida);
      if (backdrop) backdrop.hidden = true;
      document.body.style.overflow = '';
      if (!opts.semPersistir) salvarPreferencia(expandida);
    }

    if (expandida && ehMobile()) {
      // move o foco para dentro do painel ao abrir no mobile
      const primeiroLink = sidebar.querySelector('.item-sidebar');
      if (primeiroLink) primeiroLink.focus({ preventScroll: true });
    }
  }

  function alternar() {
    const expandidaAtual = sidebar.getAttribute('data-expandida') === 'true';
    aplicarEstado(!expandidaAtual);
  }

  function fechar() {
    aplicarEstado(false);
    (ehMobile() ? botaoAbrirMobile : botaoAlternar).focus({ preventScroll: true });
  }

  botaoAlternar.addEventListener('click', () => ehMobile() ? fechar() : alternar());

  if (botaoAbrirMobile) {
    botaoAbrirMobile.addEventListener('click', function () {
      aplicarEstado(true);
    });
  }

  if (backdrop) {
    backdrop.addEventListener('click', fechar);
  }

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && sidebar.getAttribute('data-expandida') === 'true' && ehMobile()) {
      fechar();
    }
  });

  // Ao redimensionar a janela cruzando o breakpoint, normaliza o estado
  // (evita ficar com o overlay mobile "preso" aberto numa tela grande).
  consultaMobile.addEventListener('change', function () {
    if (ehMobile()) {
      aplicarEstado(false, { semPersistir: true });
    } else {
      document.body.style.overflow = '';
      if (backdrop) backdrop.hidden = true;
      aplicarEstado(lerPreferenciaSalva(), { semPersistir: true });
    }
  });

  // Estado inicial: no desktop, respeita a última preferência da aba
  // (expandida ou recolhida); no mobile, sempre começa fechada.
  aplicarEstado(ehMobile() ? false : lerPreferenciaSalva(), { semPersistir: true });
})();
