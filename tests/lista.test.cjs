const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function visita(cliente, local, anterior) {
  const dados = new Map([["farmarelaMinhaLista", JSON.stringify(local)]]);
  if (anterior) dados.set("farmarelaListaContaId", String(anterior));
  const eventos = {};
  const postagens = [];
  const botao = {addEventListener: (_, callback) => { eventos.enviar = callback; }};
  const window = {
    FARMARELA_CONFIG: {nome:"Farmarela", whatsapp:"556600000000", whatsappConfigurado:true},
    CATALOGO_PRODUTOS: [{id:1,nome:"Sabonete",precoNormal:6.5}],
    FARMARELA_CLIENTE: cliente,
    FarmarelaConta: {postJson: async (url, dados) => { postagens.push({url,dados}); }},
    addEventListener() {},
    open: destino => { eventos.url = new URL(destino); }
  };
  const document = {
    addEventListener: (evento, callback) => { eventos[evento] = callback; },
    getElementById: id => id === "botao-enviar-lista" ? botao : null,
    querySelectorAll: () => [],
    body: {addEventListener() {}}
  };
  const sessionStorage = {
    getItem: key => dados.get(key) || null,
    setItem: (key, valor) => dados.set(key,valor),
    removeItem: key => dados.delete(key)
  };
  const script = fs.readFileSync(path.join(__dirname,"../assets/js/minha-lista.js"),"utf8");
  vm.runInNewContext(script,{window,document,sessionStorage,navigator:{},clearTimeout,setTimeout});
  return {dados,eventos,postagens};
}

test("mescla quantidades e prepara a mensagem para o número da farmácia",async () => {
  const cliente = {id:8,nome:"Ana",telefone:"(66) 99999-0000",endereco:"Rua A",lista:[{produtoId:1,quantidade:1}]};
  const {eventos,postagens} = visita(cliente,[{produtoId:1,quantidade:3}]);
  await eventos.DOMContentLoaded();
  assert.equal(postagens[0].dados.itens[0].quantidade,3);
  eventos.enviar();
  assert.equal(eventos.url.origin,"https://wa.me");
  assert.equal(eventos.url.pathname,"/556600000000");
  assert.match(eventos.url.searchParams.get("text"),/Sabonete — 3 unidades/);
  assert.match(eventos.url.searchParams.get("text"),/Nome: Ana/);
});

test("descarta a lista de outra conta no mesmo dispositivo",async () => {
  const {eventos,dados} = visita({id:9,lista:[]},[{produtoId:1,quantidade:3}],8);
  await eventos.DOMContentLoaded();
  assert.deepEqual(JSON.parse(dados.get("farmarelaMinhaLista")),[]);
});

test("limpa os dados da conta após sair",async () => {
  const {eventos,dados} = visita(null,[{produtoId:1,quantidade:3}],8);
  await eventos.DOMContentLoaded();
  assert.equal(dados.has("farmarelaMinhaLista"),false);
});

