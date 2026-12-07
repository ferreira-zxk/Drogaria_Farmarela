# Relatório de migração

## Origem e plano executado

A referência é farmarela-site.zip. O diretório public reunia páginas PHP, três APIs JSON, o painel, CSS, JavaScript, imagens, fontes e pastas de uploads. app/includes implementava consultas PDO, autenticação, componentes, retenção e regras de cliente. O ZIP continha o esquema PostgreSQL, um esquema MySQL anterior e cinco scripts históricos. O Dockerfile, o entrypoint e o virtual host originais iniciavam PHP com Apache. Os arquivos de documentação misturavam instruções para as duas gerações de banco.

O trabalho começou pelo inventário de rotas, dados, permissões, visual e hospedagem. Seguiram-se modelos e migrações Django, autenticação e importação, integração de templates e scripts, painel, testes e empacotamento. A referência para tipos e relações foi farmarela_postgres.sql. O SQL de demonstração contém um administrador público e produtos fictícios. Os diretórios de uploads do ZIP continham apenas arquivos de controle.

## Correspondência de dados

| Origem PostgreSQL | Destino e regra |
|---|---|
| categorias | Categoria mantém a chave textual, emoji e ordem |
| produtos | Produto mantém ID, FK de categoria, descrição, preço decimal, imagem, flags e datas |
| ofertas | Oferta mantém ID, FK, preço, intervalo inclusivo, status e criação |
| banners | Banner mantém ID, ordem, tema, conteúdo, imagem e destino |
| configuracoes | Configuracao guarda os pares chave/valor, inclusive os necessários à compatibilidade de descadastro |
| usuarios e clientes | Pessoa distingue equipe e clientes, armazena o ID legado por tipo e preserva ativação, consentimento, datas e marketing |
| cliente_lista_itens e cliente_favoritos | Item e Favorito reconstroem os vínculos pelo mapa de clientes e pelos IDs de produto. Há unicidade por pessoa/produto |
| tentativas_login | Tentativa converte identificadores em HMAC e aplica as janelas de bloqueio do novo sistema |
| Histórico administrativo | Atividade inicia no Django e registra operador, ação, tipo e chave do objeto |

A importação usa tabelas Django novas. Ela recusa um destino povoado. Produtos e ofertas inválidos, referências faltantes e colisões interrompem a transação para que o operador possa corrigir a cópia de origem. Campos de texto opcionais nulos passam a strings vazias nos modelos que usam essa convenção.

## Comportamento e aparência

- As URLs públicas e administrativas históricas continuam disponíveis. O Django resolve o sufixo .php. As sessões são renovadas pela autenticação Django. Depois do cadastro, a pessoa entra com e-mail e senha. A resposta de cadastro é idêntica quando o e-mail já existe.
- Os templates do catálogo, da página inicial, da página de produto, de serviços, de localização, das categorias e das páginas institucionais derivam do HTML do projeto. O painel usa sua folha de estilos original. Os formulários administrativos e de conta foram reconstruídos com validação no servidor.
- A consulta calcula o preço vigente na data local. A busca limita o resultado rápido e a listagem completa tem paginação. As fichas consultam a categoria e a oferta sem uma consulta adicional por cartão.
- A gaveta reutiliza o script da Farmarela. A página entrega os produtos exibidos e os da lista da conta. Itens que vieram de uma visita a outra página são consultados por ID em lote. O texto enviado inclui produtos, quantidades e, se houver login, os dados do cliente. A abertura do WhatsApp permanece sob controle do visitante.
- A exportação de marketing inclui apenas contas ativas com consentimento e oferece descadastro assinado. O painel permite desativar contas e emitir senha temporária, exibida na resposta ao operador. O site também oferece recuperação por e-mail.
- O painel reserva contas administrativas, configurações e leitura da auditoria ao principal. A equipe operacional gerencia catálogo, clientes, consentimentos exportáveis e ofertas. A exclusão da própria conta administrativa e a edição de outro principal são bloqueadas.
- A retenção passou de uma chamada disparada pela navegação para um comando agendável. O cron do Render começa em modo de simulação diária. A unidade pode ativar a execução após o ensaio. Datas e horas usam America/Cuiaba, e a interface usa pt-BR e R$.

## Ensaio e corte

O ensaio restaurou o SQL original em PostgreSQL e adicionou uma conta sintética com lista e favorito. A simulação foi revertida. A aplicação preservou as referências mesmo com o mesmo ID legado para o cliente e o administrador. O cliente autenticou com bcrypt PHP, passou a PBKDF2 e um produto novo recebeu um ID posterior ao maior importado. Um dump desse destino foi restaurado em um terceiro banco. Consulte SETUP.md para reproduzir o procedimento com a base da unidade.

