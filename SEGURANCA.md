# Revisão de segurança

**Escopo.** Revisão de código, configuração, dependências e testes de controles da aplicação entregue. O ambiente de execução usou dados de referência e contas de teste.

| Superfície | Controle e evidência |
|---|---|
| Credencial administrativa de demonstração | A instalação exige criar o primeiro acesso. O importador reconhece o hash publicado na origem e o substitui por uma senha aleatória desconhecida. O teste de migração verifica essa regra |
| Autenticação e recuperação | Hashes PBKDF2 para novas senhas, compatibilidade bcrypt PHP, renovação de sessão, bloqueios no banco e tokens de recuperação com expiração. Testes cobrem senha, recuperação e limite de tentativas |
| Acesso a objetos e permissões | Lista e favoritos derivam o proprietário da sessão. O painel verifica equipe e papel por rota. Campos editáveis são explícitos. Testes exercitam acesso anônimo, separação entre clientes e restrições do principal |
| CSRF, HTML e navegação | Middleware CSRF, token guardado na sessão, templates com escape automático e json_script para dados. JavaScript de busca e lista cria nós DOM. URLs externas exigem HTTPS e os redirecionamentos de login são validados |
| Consultas e integridade | ORM e parâmetros, chaves estrangeiras, preços decimais, limites de quantidade, unicidade e operações transacionais. A importação monta identificadores SQL com psycopg.sql.Identifier e usa leitura consistente |
| Imagens | O painel limita bytes e pixels, decodifica JPEG, PNG ou WebP e grava uma imagem WebP com nome gerado. Mídia tem rota restrita, tipos permitidos e cabeçalho nosniff. SVGs originais são recursos estáticos |
| Dados pessoais | Sessão HTTP-only, páginas privadas sem cache compartilhado, retenção agendada e logs administrativos sem senhas, tokens, conteúdo de listas ou e-mails. Exportação protege células CSV interpretáveis como fórmulas |
| Produção | DEBUG desativado, cookies Secure, HTTPS, HSTS, proteção de frames e CSP com scripts locais. A CSP admite estilos inline usados pelo layout original. O mapa de terceiro carrega após a escolha do visitante |
| Dependências | As 13 distribuições de execução resolvidas no Windows foram consultadas pelo pip-audit. A consulta retornou “No known vulnerabilities found”. O resultado corresponde às versões e à base consultadas nessa execução |

**Limites da verificação.** A revisão não incluiu auditoria independente, teste de carga distribuído, varredura da imagem Linux ou avaliação da infraestrutura da farmácia. O limite por IP usa o endereço observado pelo servidor. No proxy de produção, valide o comportamento de clientes com IP compartilhado e configure limites de borda conforme a topologia. A recuperação e o cadastro apresentam respostas genéricas. O teste de cadastro verifica o mesmo redirecionamento para um endereço novo e para seu recadastro.

**Operação.** Controle o acesso a dumps, SMTP, disco e variáveis de ambiente. O contador de tentativas e a auditoria administrativa têm finalidades diferentes. A retenção automática implementada cobre as categorias descritas no relato de migração. Revise os prazos de logs do provedor, backups e trilha administrativa com o responsável da unidade. Um disco persistente exige backup e ensaio de restauração.

