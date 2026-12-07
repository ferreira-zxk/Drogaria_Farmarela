# Drogarias Farmarela

Catálogo da unidade de Confresa (MT), com conta opcional, ofertas por período e atendimento pelo WhatsApp. A página inicial, a barra lateral expansível, o carrossel, a gaveta Minha Lista, as ilustrações, as fontes locais e os estilos vêm do projeto Farmarela fornecido.

## Começar

Siga **SETUP.md** para instalar em Windows ou Docker Compose. Para conhecer o catálogo em uma base nova, rode `python manage.py carregar_exemplo`. O mostruário reproduz os 21 produtos fictícios do SQL original, com oito categorias, oito ofertas e três banners. O administrador é criado separadamente.

Para migrar dados reais, prepare **um banco de destino vazio** e siga a seção de migração do guia antes de criar usuários ou carregar o mostruário.

## Uso

- A página inicial fica em `/`. O catálogo permite filtrar por categoria, buscar pelo nome e abrir a ficha de cada produto.
- Minha Lista funciona durante a visita. Após o login, mescla as quantidades da visita com a lista da conta. A mensagem de consulta é preparada para o WhatsApp e o cliente decide enviá-la.
- O painel em `/admin/` permite operar catálogo, ofertas, banners e clientes. A conta principal administra operadores, configurações da loja e a trilha de atividades.
- A conta do cliente em `/minha-conta.php` reúne dados, preferências de marketing, senha, favoritos e exclusão. A terminação histórica dos endereços é roteada pelo Django.

## Organização

| Diretório | Responsabilidade |
|---|---|
| config | Configuração por ambiente, roteamento, WSGI, ASGI e cabeçalhos |
| catalogo | Produtos, categorias, preços, banners, loja, consultas públicas e importadores |
| contas | Autenticação Django, perfil, consentimento, favoritos, lista e retenção |
| painel | Interface administrativa Farmarela, validação de imagens, autorização e auditoria |
| templates e assets | Páginas em pt-BR, scripts, imagens, CSS e fontes do projeto |
| tests e scripts | Regressões Django, testes JavaScript da lista e roteiro automatizado de navegador |

As dependências de execução estão em `requirements.txt`. Node e Playwright são ferramentas opcionais de teste. Consulte **MIGRACAO.md**, **SEGURANCA.md**, **TESTES.md** e **ROADMAP.md** para decisões, verificações e pendências. As licenças dos recursos visuais estão em **LICENCAS-DE-TERCEIROS.md**.

