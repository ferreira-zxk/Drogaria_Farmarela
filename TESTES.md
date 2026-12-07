# Verificação da entrega

**Ambiente local:** Windows, Python 3.12.14, Django 5.2.20, Psycopg 3.3.9 e PostgreSQL 16.2. O catálogo de demonstração foi carregado em banco isolado. O projeto também iniciou com runserver e respondeu a requisições HTTP.

| Verificação executada | Resultado |
|---|---|
| manage.py migrate | Migrações de autenticação, catálogo, contas, sessões e painel aplicadas em PostgreSQL |
| manage.py makemigrations --check --dry-run | Nenhuma alteração de modelo pendente |
| manage.py check | Nenhum problema informado |
| manage.py check --deploy --fail-level WARNING | Nenhum problema informado com configurações de produção |
| manage.py test --keepdb --verbosity 2 | 16 testes aprovados, incluindo o teste de importação em esquema PostgreSQL isolado |
| node --test --test-isolation=none tests/lista.test.cjs | 3 testes aprovados para mesclagem, separação de contas e mensagem estruturada do WhatsApp |
| collectstatic --noinput | 47 arquivos estáticos coletados na primeira execução, com processamento WhiteNoise |
| pip-audit sobre as 13 distribuições resolvidas | Nenhuma vulnerabilidade conhecida reportada |
| Backup e restauração em banco separado | pg_dump e pg_restore concluídos. O banco restaurado continha os 21 produtos originais e o produto criado para testar a sequência |

## Cobertura funcional

A suíte verifica páginas públicas, busca por nome, filtro, produto inativo, vigência de oferta, cadastro com consentimento, login, perfil, troca e recuperação de senha, exclusão de conta, favoritos, quantidades e separação entre clientes. Também exerce CSRF, limitação de tentativas, acesso ao painel, criação e edição de produto, categoria, conflito de oferta, ativação de cliente, senha temporária, banner, configurações, exportação com aceite, descadastro e retenção.

O teste de upload enviou uma imagem PNG real, confirmou o resultado WebP e leu o arquivo servido pela aplicação. Um conteúdo inválido foi recusado. O teste de importação exercitou simulação, aplicação, vínculos de cliente, bloqueio de destino ocupado e substituição da credencial administrativa de demonstração.

## Navegação e integração externa

No navegador integrado, a página inicial exibiu os slides, cartões com preços em BRL, fontes locais, categorias, serviços e localização. Foi possível recusar o mapa, adicionar um produto à lista e aumentar sua quantidade para dois. O botão de envio ficou disponível. Em viewport de 390 × 844, o menu móvel abriu e levou ao catálogo. A largura de conteúdo medida foi 375 px dentro dos 390 px disponíveis.

O teste JavaScript interceptou a chamada de abertura do WhatsApp e validou o destinatário e o texto sem enviar uma mensagem. A recuperação por e-mail foi exercitada com o backend de e-mail de teste e um token real do Django.

## Validações externas pendentes

O Windows restringiu a criação de processos do Chrome/Playwright independente. A inspeção no navegador integrado e os testes JavaScript foram executados separadamente. O roteiro scripts/verificar_navegacao.py acompanha o projeto para repetição em outro host. Não houve comparação visual pixel a pixel com um servidor PHP.

Docker não estava instalado. O build Linux, a execução do Compose, o workflow no GitHub, o deploy Render, a persistência após redeploy, o SMTP da unidade e a entrega de uma conversa no WhatsApp não foram executados. O teste usado para entrega preservou o banco isolado com --keepdb porque o PostgreSQL empacotado neste Windows recusou o sinal de checkpoint usado para remover o primeiro banco de testes.

