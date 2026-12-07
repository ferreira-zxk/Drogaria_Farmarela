/**
 * minha-lista.js — "Minha Lista" (Drogarias Farmarela)
 * -----------------------------------------------------------------------
 * Lista de interesse montada pelo cliente durante a navegação. Não é um
 * carrinho: não há checkout nem pagamento, só o envio por WhatsApp para
 * consultar disponibilidade e valores.
 *
 * Guardada em sessionStorage (dura a visita). Se o cliente estiver logado
 * na conta opcional, a lista também é salva no servidor (api/lista.php)
 * e aparece em qualquer aparelho. Os detalhes de cada produto
 * (nome, foto, preço/oferta vigente) vêm de `window.CATALOGO_PRODUTOS`,
 * que cada página PHP embute já filtrado e calculado no servidor —
 * o JavaScript nunca decide sozinho se uma oferta está ou não vigente.
 * -----------------------------------------------------------------------
 */
(function () {
  "use strict";

  const CHAVE = "farmarelaMinhaLista";
  // Guarda o id do cliente cuja lista já foi mesclada neste navegador.
  const CHAVE_SINCRONIA = "farmarelaListaContaId";
  const QTD_MAX = 99;        // mesmos limites validados no servidor
  const ITENS_MAX = 100;
  const catalogo = window.CATALOGO_PRODUTOS || [];
  const configFarmacia = window.FARMARELA_CONFIG || { nome: "Drogarias Farmarela", whatsapp: "", whatsappConfigurado: false };
  const cliente = window.FARMARELA_CLIENTE || null;

  function produtoPorId(id) {
    return catalogo.find((p) => p.id === id) || null;
  }

  function lerLista() {
    try {
      return JSON.parse(sessionStorage.getItem(CHAVE)) || [];
    } catch {
      return [];
    }
  }

  function gravarLocal(lista) {
    try { sessionStorage.setItem(CHAVE, JSON.stringify(lista)); } catch { /* armazenamento indisponível */ }
  }

  function salvarLista(lista) {
    gravarLocal(lista);
    atualizarContador();
    agendarEnvioServidor();
  }

  // ---------------------------------------------------------------- conta
  // Envia a lista para a conta com um pequeno atraso, para juntar cliques
  // seguidos no "+"/"−" num único envio. Se a pessoa sair da página antes,
  // o envio pendente é feito na hora (pagehide).
  let envioPendente = null;

  function enviarAgora() {
    if (!cliente || !window.FarmarelaConta) return;
    clearTimeout(envioPendente);
    envioPendente = null;
    window.FarmarelaConta.postJson("/api/lista.php", { itens: lerLista() }).catch(() => {
      /* sem conexão: a lista continua no navegador e vai no próximo envio */
    });
  }

  function agendarEnvioServidor() {
    if (!cliente) return;
    clearTimeout(envioPendente);
    envioPendente = setTimeout(enviarAgora, 400);
  }

  window.addEventListener("pagehide", () => {
    if (envioPendente) enviarAgora();
  });

  /**
   * Ao carregar a página:
   *  - sem login, mas a lista era de uma conta (a pessoa saiu): apaga a
   *    lista deste navegador, para não ficar visível num computador
   *    compartilhado;
   *  - logo depois de entrar: junta o que já estava no navegador com a
   *    lista salva na conta (fica a maior quantidade de cada produto);
   *  - nas páginas seguintes: a lista salva na conta é a que vale (assim
   *    uma mudança feita em outro aparelho aparece aqui).
   */
  function sincronizarComConta() {
    let contaSincronizada = null;
    try { contaSincronizada = sessionStorage.getItem(CHAVE_SINCRONIA); } catch { /* sem armazenamento */ }

    if (!cliente) {
      if (contaSincronizada) {
        try { sessionStorage.removeItem(CHAVE); sessionStorage.removeItem(CHAVE_SINCRONIA); } catch { /* */ }
      }
      return;
    }

    const daConta = (cliente.lista || []).filter((i) => produtoPorId(i.produtoId));
    if (contaSincronizada === String(cliente.id)) {
      gravarLocal(daConta);
      return;
    }

    const mesclada = daConta.map((i) => ({ produtoId: i.produtoId, quantidade: i.quantidade }));
    (contaSincronizada ? [] : lerLista()).forEach((local) => {
      if (!produtoPorId(local.produtoId)) return;
      const existente = mesclada.find((i) => i.produtoId === local.produtoId);
      if (existente) existente.quantidade = Math.min(QTD_MAX, Math.max(existente.quantidade, local.quantidade));
      else if (mesclada.length < ITENS_MAX) mesclada.push({ produtoId: local.produtoId, quantidade: Math.min(QTD_MAX, local.quantidade) });
    });

    gravarLocal(mesclada);
    try { sessionStorage.setItem(CHAVE_SINCRONIA, String(cliente.id)); } catch { /* */ }
    if (JSON.stringify(mesclada) !== JSON.stringify(daConta)) enviarAgora();
  }



  function adicionarProduto(produtoId) {
    if (!produtoPorId(produtoId)) return; // ignora ids desconhecidos (defesa extra)
    const lista = lerLista();
    const existente = lista.find((i) => i.produtoId === produtoId);
    if (existente) existente.quantidade = Math.min(QTD_MAX, existente.quantidade + 1);
    else if (lista.length < ITENS_MAX) lista.push({ produtoId, quantidade: 1 });
    else return;
    salvarLista(lista);
  }

  function alterarQuantidade(produtoId, delta) {
    const lista = lerLista();
    const item = lista.find((i) => i.produtoId === produtoId);
    if (!item) return;
    item.quantidade = Math.min(QTD_MAX, item.quantidade + delta);
    const nova = item.quantidade <= 0 ? lista.filter((i) => i.produtoId !== produtoId) : lista;
    salvarLista(nova);
    renderGaveta();
  }

  function removerProduto(produtoId) {
    salvarLista(lerLista().filter((i) => i.produtoId !== produtoId));
    renderGaveta();
  }

  function totalItens() {
    return lerLista().reduce((soma, i) => soma + i.quantidade, 0);
  }

  function atualizarContador() {
    document.querySelectorAll(".contador-lista").forEach((el) => {
      const n = totalItens();
      el.textContent = String(n);
      el.hidden = n === 0;
    });
  }

  function fmt(n) {
    return Number(n || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  /** Cria os elementos do item da lista via DOM API (não innerHTML), evitando
   *  qualquer risco de XSS mesmo que um nome de produto contenha caracteres
   *  especiais — o texto é sempre inserido via textContent. */
  function criarElementoItem(produto, quantidade) {
    const precoUnit = produto.oferta ? produto.oferta.precoPromocional : produto.precoNormal;

    const div = document.createElement("div");
    div.className = "item-lista";

    const img = document.createElement("img");
    img.src = produto.imagem;
    img.alt = "";
    div.appendChild(img);

    const info = document.createElement("div");
    info.className = "info";

    const nome = document.createElement("div");
    nome.className = "nome";
    nome.textContent = produto.nome;
    info.appendChild(nome);

    const preco = document.createElement("div");
    preco.className = "preco-linha";
    preco.textContent = `R$ ${fmt(precoUnit)} un.`;
    info.appendChild(preco);

    const controle = document.createElement("div");
    controle.className = "controle-qtd";

    const btnMenos = document.createElement("button");
    btnMenos.type = "button";
    btnMenos.textContent = "−";
    btnMenos.setAttribute("aria-label", "Diminuir quantidade");
    btnMenos.addEventListener("click", () => alterarQuantidade(produto.id, -1));

    const spanQtd = document.createElement("span");
    spanQtd.textContent = String(quantidade);

    const btnMais = document.createElement("button");
    btnMais.type = "button";
    btnMais.textContent = "+";
    btnMais.setAttribute("aria-label", "Aumentar quantidade");
    btnMais.addEventListener("click", () => alterarQuantidade(produto.id, 1));

    controle.append(btnMenos, spanQtd, btnMais);
    info.appendChild(controle);

    const btnRemover = document.createElement("button");
    btnRemover.type = "button";
    btnRemover.className = "remover-item";
    btnRemover.textContent = "Remover";
    btnRemover.addEventListener("click", () => removerProduto(produto.id));
    info.appendChild(btnRemover);

    div.appendChild(info);
    return div;
  }

  function renderGaveta() {
    const lista = lerLista();
    const caixa = document.getElementById("gaveta-itens");
    if (!caixa) return;
    caixa.innerHTML = "";

    if (lista.length === 0) {
      const vazio = document.createElement("div");
      vazio.className = "gaveta-vazia";
      vazio.innerHTML = `
        <svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 2l1.5 5M18 2l-1.5 5M3.5 7h17l-1.6 10.6a2 2 0 0 1-2 1.7H7.1a2 2 0 0 1-2-1.7L3.5 7z"/></svg>
        <p>Sua lista está vazia.<br/>Navegue pelo site e adicione produtos que você tem interesse.</p>`;
      caixa.appendChild(vazio);
      atualizarBotaoWhatsapp(0);
      return;
    }

    lista.forEach((item) => {
      const produto = produtoPorId(item.produtoId);
      if (!produto) return;
      caixa.appendChild(criarElementoItem(produto, item.quantidade));
    });

    atualizarBotaoWhatsapp(totalItens());
  }

  function atualizarBotaoWhatsapp(qtd) {
    const btn = document.getElementById("botao-enviar-lista");
    if (btn) btn.disabled = qtd === 0 || !configFarmacia.whatsappConfigurado;
    const limpar = document.getElementById("botao-limpar-lista");
    if (limpar) limpar.hidden = qtd === 0;
  }

  // ----------------------------------------------------------- limpar lista
  // Esvazia a lista no navegador e, se houver conta, também no servidor
  // (na hora, sem esperar o atraso normal), para ela não voltar ao recarregar.
  function limparLista() {
    salvarLista([]);
    enviarAgora();
    renderGaveta();
    atualizarBotoesAddNoDOM();
  }

  // Preferência "Esvaziar a lista depois de enviar": vem marcada e fica
  // lembrada neste aparelho (localStorage, porque vale para as próximas visitas).
  const CHAVE_ESVAZIAR = "farmarelaEsvaziarAposEnviar";

  function deveEsvaziarAposEnviar() {
    const caixa = document.getElementById("esvaziar-apos-enviar");
    return caixa ? caixa.checked : true;
  }

  function prepararOpcoesDeLimpeza() {
    const caixa = document.getElementById("esvaziar-apos-enviar");
    if (caixa) {
      try {
        const salvo = localStorage.getItem(CHAVE_ESVAZIAR);
        if (salvo !== null) caixa.checked = salvo === "1";
      } catch { /* armazenamento indisponível: fica o padrão (marcado) */ }
      caixa.addEventListener("change", () => {
        try { localStorage.setItem(CHAVE_ESVAZIAR, caixa.checked ? "1" : "0"); } catch { /* */ }
      });
    }
    const botao = document.getElementById("botao-limpar-lista");
    if (botao) {
      botao.addEventListener("click", () => {
        if (totalItens() === 0) return;
        if (window.confirm("Remover todos os produtos da sua lista?")) limparLista();
      });
    }
  }

  function montarMensagemWhatsapp() {
    const lista = lerLista();
    const linhas = lista
      .map((item) => {
        const p = produtoPorId(item.produtoId);
        if (!p) return null;
        return `• ${p.nome} — ${item.quantidade} unidade${item.quantidade > 1 ? "s" : ""}`;
      })
      .filter(Boolean);

    // Com a conta opcional, os dados do cliente já vão na mensagem.
    const meusDados = [];
    if (cliente) {
      if (cliente.nome) meusDados.push(`Nome: ${cliente.nome}`);
      if (cliente.telefone) meusDados.push(`Telefone: ${cliente.telefone}`);
      if (cliente.endereco) meusDados.push(`Endereço para entrega: ${cliente.endereco}`);
    }

    return [
      `Olá, ${configFarmacia.nome}!`,
      "",
      "Gostaria de consultar os seguintes produtos:",
      "",
      ...linhas,
      "",
      "Gostaria de saber a disponibilidade e os valores.",
      ...(meusDados.length ? ["", "Meus dados:", ...meusDados] : [])
    ].join("\n");
  }

  function abrirGaveta() {
    renderGaveta();
    document.getElementById("gaveta-lista").classList.add("aberta");
    document.body.style.overflow = "hidden";
  }
  function fecharGaveta() {
    document.getElementById("gaveta-lista").classList.remove("aberta");
    document.body.style.overflow = "";
  }

  function atualizarBotoesAddNoDOM() {
    document.querySelectorAll("[data-add-lista]").forEach((btn) => {
      const id = Number(btn.dataset.addLista);
      const naLista = lerLista().some((i) => i.produtoId === id);
      btn.classList.toggle("na-lista", naLista);
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    // A lista da visita pode conter produtos de outra página.
    let contaAnterior = null;
    try { contaAnterior = sessionStorage.getItem(CHAVE_SINCRONIA); } catch {}
    if (contaAnterior && String(cliente?.id) !== contaAnterior) gravarLocal([]);
    const ausentes = lerLista().map(i => i.produtoId)
      .filter(id => Number.isSafeInteger(id) && !produtoPorId(id)).slice(0, ITENS_MAX);
    let carregada = true;
    if (ausentes.length) {
      try {
        const resposta = await fetch("/api/produtos/?ids=" + ausentes.join(","));
        if (!resposta.ok) throw new Error();
        catalogo.push(...await resposta.json());
      } catch {
        carregada = false;
      }
    }
    if (carregada) sincronizarComConta();
    atualizarContador();
    atualizarBotoesAddNoDOM();

    document.body.addEventListener("click", (e) => {
      const btnAdd = e.target.closest("[data-add-lista]");
      if (btnAdd) {
        e.preventDefault();
        adicionarProduto(Number(btnAdd.dataset.addLista));
        atualizarBotoesAddNoDOM();
        const original = btnAdd.textContent;
        btnAdd.textContent = "✓ Adicionado";
        setTimeout(() => (btnAdd.textContent = original), 1200);
      }
    });

    document.querySelectorAll("[data-abrir-lista]").forEach((b) => b.addEventListener("click", abrirGaveta));
    document.querySelectorAll("[data-fechar-lista]").forEach((b) => b.addEventListener("click", fecharGaveta));

    prepararOpcoesDeLimpeza();

    const btnEnviar = document.getElementById("botao-enviar-lista");
    if (btnEnviar) {
      btnEnviar.addEventListener("click", () => {
        if (totalItens() === 0 || !configFarmacia.whatsappConfigurado) return;
        verificarDistanciaEEnviar();
      });
    }
  });

  /**
   * Aviso SUAVE de distância antes de abrir o WhatsApp — não é um
   * bloqueio de verdade (isso não é tecnicamente possível: o WhatsApp
   * em si não passa pelo site, então qualquer pessoa com o número pode
   * mandar mensagem por fora). O objetivo aqui é só desencorajar envios
   * de gente muito longe, mostrando um aviso que ainda pode ser
   * ignorado.
   *
   * Sempre "falha aberto": se a pessoa negar a permissão de
   * localização, o navegador não suportar, ou a leitura demorar demais,
   * o envio segue normalmente sem nenhum aviso — nunca trava o cliente
   * de verdade por causa disso.
   */
  const RAIO_ALERTA_KM = 50;

  function distanciaKm(lat1, lon1, lat2, lon2) {
    const R = 6371; // raio da Terra em km
    const toRad = (g) => (g * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function abrirWhatsapp() {
    const numero = (configFarmacia.whatsapp || "").replace(/\D/g, "");
    const link = `https://wa.me/${numero}?text=${encodeURIComponent(montarMensagemWhatsapp())}`;
    window.open(link, "_blank", "noopener");
    // A mensagem já foi montada no link acima, então dá para esvaziar com segurança.
    if (deveEsvaziarAposEnviar()) limparLista();
  }

  function verificarDistanciaEEnviar() {
    const temCoordenadasDaLoja = typeof configFarmacia.lojaLat === "number" && typeof configFarmacia.lojaLng === "number";

    if (!temCoordenadasDaLoja || !("geolocation" in navigator)) {
      abrirWhatsapp();
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (posicao) => {
        const dist = distanciaKm(
          posicao.coords.latitude,
          posicao.coords.longitude,
          configFarmacia.lojaLat,
          configFarmacia.lojaLng
        );

        if (dist > RAIO_ALERTA_KM) {
          const continuar = window.confirm(
            `A Drogarias Farmarela atende Confresa/MT e região, e você parece estar a cerca de ${Math.round(dist)} km de distância.\n\n` +
              `Deseja enviar sua lista mesmo assim?`
          );
          if (continuar) abrirWhatsapp();
        } else {
          abrirWhatsapp();
        }
      },
      () => abrirWhatsapp(), // permissão negada, erro ou indisponível -> envia normalmente
      { timeout: 4000, maximumAge: 10 * 60 * 1000 }
    );
  }

  window.MinhaLista = { adicionarProduto, totalItens, atualizarBotoesAddNoDOM, limparLista };
})();
