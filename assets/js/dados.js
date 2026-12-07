const dados = id => JSON.parse(document.getElementById(id).textContent);
window.CATALOGO_PRODUTOS = dados("catalogo");
window.FARMARELA_CONFIG = dados("config");
window.FARMARELA_CLIENTE = dados("cliente");
window.FARMARELA_VOLTAR = location.pathname + location.search;
