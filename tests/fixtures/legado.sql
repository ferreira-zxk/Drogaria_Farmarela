-- Referência PostgreSQL original, destinada ao esquema temporário dos testes.
CREATE TABLE IF NOT EXISTS usuarios (
  id SERIAL PRIMARY KEY,
  usuario VARCHAR(60) NOT NULL UNIQUE,
  senha_hash VARCHAR(255) NOT NULL,
  nome VARCHAR(120) NOT NULL,
  ativo SMALLINT NOT NULL DEFAULT 1,

  principal SMALLINT NOT NULL DEFAULT 0,

  deve_trocar_senha SMALLINT NOT NULL DEFAULT 0,
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tentativas_login (
  identificador VARCHAR(191) PRIMARY KEY, 
  tentativas INT NOT NULL DEFAULT 0,
  bloqueado_ate TIMESTAMP NULL,
  atualizado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE FUNCTION farmarela_atualizar_timestamp() RETURNS TRIGGER AS $$
BEGIN
  NEW.atualizado_em = CURRENT_TIMESTAMP;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_tentativas_login_atualizado_em ON tentativas_login;
CREATE TRIGGER trg_tentativas_login_atualizado_em
  BEFORE UPDATE ON tentativas_login
  FOR EACH ROW EXECUTE FUNCTION farmarela_atualizar_timestamp();

CREATE TABLE IF NOT EXISTS categorias (
  id VARCHAR(40) PRIMARY KEY,
  nome VARCHAR(80) NOT NULL,
  emoji VARCHAR(8) NOT NULL DEFAULT '💊',
  ordem INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS produtos (
  id SERIAL PRIMARY KEY,
  nome VARCHAR(180) NOT NULL,
  categoria_id VARCHAR(40) NOT NULL,
  descricao TEXT NULL,
  imagem VARCHAR(255) NOT NULL DEFAULT 'assets/img/produtos/sem-foto.svg',
  preco_normal DECIMAL(10,2) NOT NULL,
  destaque SMALLINT NOT NULL DEFAULT 0,
  ativo SMALLINT NOT NULL DEFAULT 1,
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  atualizado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_produto_categoria FOREIGN KEY (categoria_id) REFERENCES categorias(id)
    ON UPDATE CASCADE ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_produtos_categoria ON produtos (categoria_id);
CREATE INDEX IF NOT EXISTS idx_produtos_destaque ON produtos (destaque);
CREATE INDEX IF NOT EXISTS idx_produtos_ativo ON produtos (ativo);

DROP TRIGGER IF EXISTS trg_produtos_atualizado_em ON produtos;
CREATE TRIGGER trg_produtos_atualizado_em
  BEFORE UPDATE ON produtos
  FOR EACH ROW EXECUTE FUNCTION farmarela_atualizar_timestamp();

CREATE TABLE IF NOT EXISTS ofertas (
  id SERIAL PRIMARY KEY,
  produto_id INT NOT NULL,
  preco_promocional DECIMAL(10,2) NOT NULL,
  data_inicio DATE NOT NULL,
  data_fim DATE NOT NULL,
  status VARCHAR(10) NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'inativo')),
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_oferta_produto FOREIGN KEY (produto_id) REFERENCES produtos(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT chk_datas_oferta CHECK (data_fim >= data_inicio)
);
CREATE INDEX IF NOT EXISTS idx_ofertas_produto ON ofertas (produto_id);
CREATE INDEX IF NOT EXISTS idx_ofertas_vigencia ON ofertas (status, data_inicio, data_fim);

CREATE TABLE IF NOT EXISTS banners (
  id SERIAL PRIMARY KEY,
  titulo VARCHAR(150) NOT NULL,
  descricao VARCHAR(255) NULL,
  texto_botao VARCHAR(60) NOT NULL DEFAULT 'Ver ofertas',
  link VARCHAR(255) NOT NULL DEFAULT '#ofertas',
  cor VARCHAR(10) NOT NULL DEFAULT 'azul' CHECK (cor IN ('azul', 'vermelho', 'amarelo')),
  imagem VARCHAR(255) NULL,
  ordem INT NOT NULL DEFAULT 0,
  status VARCHAR(10) NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'inativo'))
);

CREATE TABLE IF NOT EXISTS clientes (
  id SERIAL PRIMARY KEY,
  nome VARCHAR(120) NOT NULL,
  email VARCHAR(180) NOT NULL UNIQUE,
  senha_hash VARCHAR(255) NOT NULL,
  telefone VARCHAR(20) NULL,
  endereco VARCHAR(255) NULL,
  ativo SMALLINT NOT NULL DEFAULT 1,

  deve_trocar_senha SMALLINT NOT NULL DEFAULT 0,
  consentimento_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

  termos_aceitos_em TIMESTAMP NULL,

  aceita_marketing SMALLINT NOT NULL DEFAULT 0,
  marketing_atualizado_em TIMESTAMP NULL,

  ultimo_acesso_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_email_minusculo CHECK (email = LOWER(email))
);

CREATE TABLE IF NOT EXISTS cliente_lista_itens (
  cliente_id INT NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
  produto_id INT NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  quantidade INT NOT NULL CHECK (quantidade BETWEEN 1 AND 99),
  atualizado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (cliente_id, produto_id)
);

CREATE TABLE IF NOT EXISTS cliente_favoritos (
  cliente_id INT NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
  produto_id INT NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (cliente_id, produto_id)
);

CREATE TABLE IF NOT EXISTS configuracoes (
  chave VARCHAR(60) PRIMARY KEY,
  valor TEXT NULL
);

INSERT INTO configuracoes (chave, valor) VALUES
  ('nome_farmacia', 'Drogarias Farmarela'),
  ('endereco', 'Avenida Centro Oeste, nº 173, Centro, Confresa – MT, CEP 78652-000'),
  ('horario', 'Todos os dias, das 07h às 22h'),
  ('whatsapp', '5566984600349'),
  ('whatsapp_configurado', '1'),
  ('telefone', '(66) 8427-7552'),
  ('instagram', 'https://www.instagram.com/drogariafarmarelacfs?igsi=MTQ4YWcxZWQybnVqeg=='),
  ('facebook', ''),
  ('mapa_embed', 'https://www.google.com/maps?q=Avenida+Centro+Oeste+173+Confresa+MT&output=embed'),
  ('logo_customizada', ''),
  ('loja_latitude', '-10.6515535'),
  ('loja_longitude', '-51.5699197'),
  ('cnpj', '01.432.582/0001-48'),
  ('razao_social', 'Drogaria Cristo Rei Ltda'),
  ('email_privacidade', ''),
  ('limpeza_ultima_execucao', ''),
  ('limpeza_ultimo_resultado', '')
ON CONFLICT (chave) DO NOTHING;

INSERT INTO usuarios (usuario, senha_hash, nome, principal, deve_trocar_senha) VALUES
  ('admin', '$2y$10$rQaggHy4Kp6.bkpMKi7TUuCIr2VWP7hEqSUroEkV/rfbtCbIFtnWy', 'Administrador', 1, 1)
ON CONFLICT (usuario) DO NOTHING;

INSERT INTO categorias (id, nome, emoji, ordem) VALUES
  ('higiene', 'Higiene Pessoal', '🧴', 1),
  ('beleza', 'Beleza & Perfumaria', '💄', 2),
  ('cabelos', 'Cabelos', '💇', 3),
  ('bebes', 'Bebês', '👶', 4),
  ('bucal', 'Higiene Bucal', '🦷', 5),
  ('cuidados', 'Cuidados Pessoais', '🌸', 6),
  ('vitaminas', 'Vitaminas & Suplementos', '💪', 7),
  ('medicamentos', 'Medicamentos', '💊', 8)
ON CONFLICT (id) DO UPDATE SET nome = EXCLUDED.nome;

INSERT INTO produtos (nome, categoria_id, descricao, imagem, preco_normal, destaque) VALUES
('Shampoo X 350ml', 'higiene', 'Limpeza suave para uso diário.', 'assets/img/produtos/shampoo-x.svg', 29.90, 1),
('Sabonete Y Hidratante (un.)', 'higiene', 'Hidratação profunda para a pele.', 'assets/img/produtos/sabonete-y.svg', 6.50, 0),
('Desodorante Z Roll-on 50ml', 'higiene', 'Proteção de longa duração.', 'assets/img/produtos/desodorante-z.svg', 15.90, 1),
('Álcool em Gel 70% 500ml', 'higiene', 'Higienização eficaz das mãos.', 'assets/img/produtos/alcool-gel.svg', 18.50, 0),
('Perfume Floral 100ml', 'beleza', 'Fragrância suave e marcante.', 'assets/img/produtos/perfume-floral.svg', 89.90, 1),
('Batom Matte Vermelho', 'beleza', 'Cor intensa e longa duração.', 'assets/img/produtos/batom.svg', 24.90, 0),
('Creme Hidratante Facial 60g', 'beleza', 'Hidratação e maciez para o rosto.', 'assets/img/produtos/creme-hidratante.svg', 34.90, 1),
('Protetor Solar FPS 60 120g', 'beleza', 'Alta proteção UVA/UVB.', 'assets/img/produtos/protetor-solar.svg', 69.90, 0),
('Condicionador Nutritivo 350ml', 'cabelos', 'Nutrição e brilho para os fios.', 'assets/img/produtos/condicionador.svg', 27.90, 0),
('Óleo Capilar Reparador 60ml', 'cabelos', 'Reparação das pontas duplas.', 'assets/img/produtos/oleo-capilar.svg', 32.90, 1),
('Escova para Cabelo', 'cabelos', 'Cerdas macias, desembaraça fácil.', 'assets/img/produtos/escova-cabelo.svg', 19.90, 0),
('Fralda Recém-Nascido (pacote)', 'bebes', 'Toque macio e alta absorção.', 'assets/img/produtos/fralda-rn.svg', 44.90, 1),
('Lenço Umedecido (96 un.)', 'bebes', 'Limpeza suave para a pele do bebê.', 'assets/img/produtos/lenco-umedecido.svg', 16.90, 0),
('Pomada para Assaduras 45g', 'bebes', 'Alívio e proteção da pele sensível.', 'assets/img/produtos/pomada-assadura.svg', 22.90, 0),
('Escova Dental Macia', 'bucal', 'Limpeza eficaz e delicada com a gengiva.', 'assets/img/produtos/escova-dental.svg', 8.90, 0),
('Fio Dental 50m', 'bucal', 'Remove resíduos entre os dentes.', 'assets/img/produtos/fio-dental.svg', 7.50, 0),
('Enxaguante Bucal 500ml', 'bucal', 'Hálito fresco por mais tempo.', 'assets/img/produtos/enxaguante-bucal.svg', 19.90, 1),
('Vitamina C 1g Efervescente', 'vitaminas', 'Reforço para a imunidade.', 'assets/img/produtos/vitamina-c.svg', 24.90, 1),
('Ômega 3 1000mg (60 cáps.)', 'vitaminas', 'Suporte cardiovascular e cognitivo.', 'assets/img/produtos/omega3.svg', 79.90, 0),
('Analgésico Comum (cx.)', 'medicamentos', 'Alívio de dores leves a moderadas.', 'assets/img/produtos/analgesico.svg', 12.90, 0),
('Medidor de Pressão Digital', 'medicamentos', 'Aferição rápida e precisa em casa.', 'assets/img/produtos/medidor-pressao.svg', 179.90, 1);

INSERT INTO ofertas (produto_id, preco_promocional, data_inicio, data_fim, status) VALUES
(1, 19.90, CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE + INTERVAL '3 days', 'ativo'),
(3, 11.90, CURRENT_DATE - INTERVAL '1 days', CURRENT_DATE + INTERVAL '2 days', 'ativo'),
(4, 12.90, CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE + INTERVAL '1 days', 'ativo'),
(8, 49.90, CURRENT_DATE - INTERVAL '1 days', CURRENT_DATE + INTERVAL '4 days', 'ativo'),
(12, 34.90, CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE + INTERVAL '2 days', 'ativo'),
(18, 16.90, CURRENT_DATE - INTERVAL '1 days', CURRENT_DATE + INTERVAL '3 days', 'ativo'),
(21, 149.90, CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE + INTERVAL '5 days', 'ativo'),

(9, 21.90, CURRENT_DATE + INTERVAL '5 days', CURRENT_DATE + INTERVAL '10 days', 'ativo');

INSERT INTO banners (titulo, descricao, texto_botao, link, cor, ordem, status) VALUES
('OFERTAS DO DIA', 'Economize todos os dias na Drogarias Farmarela.', 'Ver ofertas', '#ofertas', 'azul', 1, 'ativo'),
('SEMANA DE OFERTAS', 'Produtos selecionados com preços especiais.', 'Ver produtos', '#destaques', 'vermelho', 2, 'ativo'),
('CUIDE DE VOCÊ', 'Qualidade, cuidado e praticidade para sua família.', 'Conhecer categorias', '#categorias', 'amarelo', 3, 'ativo');
