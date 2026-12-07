# Instalação e operação

## Windows e Visual Studio Code

Instale Python 3.12 ou 3.13 e PostgreSQL 16 com as ferramentas de linha de comando. Abra no VS Code a pasta que contém `manage.py`. Use uma conta PostgreSQL própria para a aplicação. Para criá-la em uma instalação local nova, abra um terminal com os binários do PostgreSQL no PATH.

```powershell
createuser -U postgres --pwprompt farmarela
createdb -U postgres -O farmarela farmarela
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Insira a chave gerada em SECRET_KEY no arquivo local .env e configure DATABASE_URL com a senha da conta PostgreSQL. Caracteres especiais na senha da URL precisam de codificação percentual. Se a política do PowerShell impedir a ativação, use diretamente `.\.venv\Scripts\python.exe` nos comandos. No VS Code, escolha esse executável em **Python → Select Interpreter**.

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py carregar_exemplo
python manage.py runserver
```

A sequência acima inicia uma instalação demonstrativa. Abra http://127.0.0.1:8000/ e http://127.0.0.1:8000/admin/. Para um catálogo novo de produção, omita o carregamento de exemplo. Para migrar uma instalação existente, execute a importação logo após `migrate`.

## Docker Compose

Preencha .env. Use em POSTGRES_PASSWORD uma senha aleatória longa composta de caracteres seguros para URLs (por exemplo, gerada com `secrets.token_urlsafe(32)`). Dentro do Compose, o endereço do banco é o serviço db. O volume dados guarda PostgreSQL e o volume imagens guarda os uploads.

```powershell
docker compose build
docker compose up -d db
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py createsuperuser
docker compose run --rm web python manage.py carregar_exemplo
docker compose up -d web
docker compose logs web
```

O acesso local usa a porta 8000. `docker compose stop` encerra os serviços e preserva os volumes.

## Importação de dados existentes

1. Identifique o fuso usado para gravar os campos TIMESTAMP da origem. Uma instalação PHP hospedada em UTC e uma instalação local em America/Cuiaba exigem parâmetros diferentes.
2. Faça backup do banco e dos arquivos de mídia. Reserve uma cópia para ensaio. No corte definitivo, pause alterações no legado antes da cópia final.
3. Aponte DATABASE_URL para um banco PostgreSQL novo e rode `python manage.py migrate`. Defina LEGACY_DATABASE_URL no .env com uma credencial de **leitura** do esquema legado no search_path. Os dois bancos podem estar em servidores diferentes.
4. Configure MEDIA_ROOT, valide e copie o diretório de uploads. Os SVGs e a logo originais já estão no pacote. A cópia mantém o caminho relativo, valida extensão e conteúdo e verifica por hash arquivos existentes.
5. Simule a importação, confira os totais e aplique. O exemplo abaixo usa UTC. Substitua-o pelo fuso confirmado na primeira etapa.

```powershell
python manage.py copiar_midias "C:\copia-farmarela\public\uploads"
python manage.py copiar_midias "C:\copia-farmarela\public\uploads" --aplicar
python manage.py importar_legado --fuso UTC
python manage.py importar_legado --fuso UTC --aplicar
python manage.py check
```

O importador bloqueia alterações concorrentes nas tabelas de destino, lê um snapshot consistente e interrompe ao encontrar mídia ausente, referência inválida, conflito de unicidade ou destino ocupado. Corrija a cópia de ensaio e repita. A simulação reverte os registros. Sequências PostgreSQL podem avançar mesmo em uma simulação. IDs de categorias, produtos, ofertas e banners são preservados. IDs de clientes e operadores do legado ficam em legado_id, separados por tipo de conta. A lista e os favoritos apontam para os novos IDs internos corretos.

Se o legado usava uma chave externa para links de descadastro, forneça o valor anterior em LEGACY_APP_SECRET. O importador também preserva a antiga chave quando ela existia na tabela de configurações. Sessões antigas exigem novo login. O hash da credencial administrativa pública do SQL de demonstração é invalidado. Defina uma nova senha localmente com `python manage.py changepassword NOME_DO_OPERADOR`. Hashes bcrypt válidos são atualizados no login. Para outro formato, use recuperação por e-mail ou o fluxo administrativo de senha temporária.

Antes de liberar o tráfego, compare totais, preços, vigências, imagens de produtos, consentimentos, favoritos e quantidades em contas autorizadas para homologação. Retire a credencial de leitura de LEGACY_DATABASE_URL após o corte.

## Backup pelo painel (recomendado no Render gratuito)

O banco gratuito do Render não tem backup e é apagado 30 dias depois de criado (mais 14 de carência). Por isso o próprio site gera a cópia:

1. Entre no painel com o administrador principal e abra **Configurações › Backup do site**.
2. Clique em **Baixar backup**. Vem um arquivo `farmarela-backup-AAAA-MM-DD-HHMM.json.gz` com produtos, ofertas, banners, configurações, imagens enviadas, clientes, listas, favoritos, administradores e histórico.
3. Guarde fora do computador do dia a dia (ex.: pasta privada no Google Drive). O arquivo tem dados pessoais dos clientes e os hashes das senhas: não compartilhe.

Faça um backup por semana e sempre antes de recriar o banco.

**Restaurar** (num banco novo, já com `migrate` aplicado). Isto apaga os dados atuais do banco de destino e põe os do arquivo; se algo der errado no meio, nada muda:

```powershell
python manage.py restaurar_backup farmarela-backup-AAAA-MM-DD-HHMM.json.gz --confirmar
```

Para restaurar no Render a partir do seu computador, use a **External Database URL** do banco novo em `DATABASE_URL` e libere temporariamente o seu IP em **Networking › Access Control** do banco. Remova o IP depois.

## Backup, restauração e retorno ao legado

Use o pg_dump da versão do servidor ou mais recente. Grave os backups fora da pasta do projeto, em armazenamento protegido. Em PowerShell, `-f` preserva o formato binário do arquivo.

```powershell
pg_dump -Fc -h SERVIDOR -U USUARIO -d BANCO -f farmarela-backup.dump
pg_restore --list farmarela-backup.dump
createdb -h SERVIDOR -U ADMIN -O USUARIO farmarela_restaurada
pg_restore --exit-on-error --single-transaction --no-owner -h SERVIDOR -U USUARIO -d farmarela_restaurada farmarela-backup.dump
```

Copie também MEDIA_ROOT, preserve a estrutura e registre a data do backup junto à versão do código e às configurações necessárias. Teste com DATABASE_URL apontando ao banco restaurado e MEDIA_ROOT à cópia de mídia. Mantenha o legado disponível em leitura durante a homologação. Antes de redirecionar o tráfego de volta após novas gravações no Django, suspenda alterações e reconcilie os registros feitos depois do corte.

## Publicar no Render gratuito

1. Extraia o ZIP e envie o conteúdo para um repositório no GitHub. Deixe `render.yaml`, `Dockerfile` e `manage.py` na raiz.
2. No painel do Render, abra **New → Blueprint**, conecte o repositório e confira os dois recursos do plano **Free** (serviço web e PostgreSQL). É preciso ter a vaga do banco gratuito disponível no workspace.
3. No campo `SECRET_KEY`, informe uma chave privada e mantenha-a nos próximos deploys. Você pode gerar uma localmente com `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Clique em **Deploy Blueprint**.
4. Aguarde o serviço ficar **Live** e abra o endereço público indicado pelo Render. O primeiro início aplica as migrações e carrega o catálogo de demonstração no banco vazio. Revise preços, ofertas e contatos antes de divulgar.
5. Para criar o primeiro administrador, configure `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL` e `DJANGO_SUPERUSER_PASSWORD` em **Environment** do serviço web e aplique a alteração com um deploy. Após confirmar o acesso, remova a senha das variáveis de ambiente.
6. Para enviar e-mails de recuperação, configure `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` e `DEFAULT_FROM_EMAIL` com um provedor que aceite STARTTLS na porta 2525. O Blueprint já configura essa porta. Os links usam o endereço público gerado pelo Render. Para usar um domínio próprio, cadastre-o no Render e configure `PUBLIC_BASE_URL` (origem HTTPS), `ALLOWED_HOSTS` (hostname) e `CSRF_TRUSTED_ORIGINS` (origem HTTPS).

O serviço gratuito entra em repouso após 15 minutos sem tráfego. A primeira visita seguinte pode demorar. O PostgreSQL gratuito expira após 30 dias. Exporte os dados antes desse prazo para preservar contas, alterações no catálogo e imagens enviadas pelo painel. Essas imagens ocupam espaço no banco de 1 GB. As imagens do catálogo de demonstração acompanham o código.

Confira /health/ e `python manage.py check --deploy` com ENVIRONMENT=production, depois teste login, senha, envio de e-mail e lista com o número oficial. O número e o endereço presentes no mostruário vêm do SQL fornecido. Confirme-os com a unidade.

## Manutenção e testes

A retenção remove contas de clientes sem acesso há 24 meses, itens de lista inalterados há 12 meses e contadores antigos de login. O plano gratuito não agenda essa tarefa. O comando `python manage.py retencao` simula a limpeza. A opção `--aplicar` efetiva a exclusão após revisão e autorização.

```powershell
python manage.py retencao
python manage.py retencao --aplicar
python manage.py clearsessions
python manage.py check
python manage.py test
node --test tests/lista.test.cjs
```

Os testes Django usam um banco de teste. Use um usuário de desenvolvimento autorizado a criar esse banco ou configure TEST_DATABASE_NAME com o nome de uma base exclusivamente de testes e use `--keepdb`. O teste de importação cria um esquema temporário no próprio banco de testes a partir de tests/fixtures/legado.sql. Para a navegação automatizada, instale Playwright em um ambiente de testes, rode `python -m playwright install chromium`, inicie o site com os dados originais de exemplo e execute `python scripts/verificar_navegacao.py`. TEST_BASE_URL e CHROME_PATH são opcionais.


A configuração usa a série 5.2 LTS e a especificação de Blueprint do provedor. [Versões do Django](https://www.djangoproject.com/download/) · [Blueprint do Render](https://render.com/docs/blueprint-spec) · [Discos persistentes](https://render.com/docs/disks)
