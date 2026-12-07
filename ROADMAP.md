# Estado da migração

## Entregue

Catálogo, ofertas, filtros, busca, páginas institucionais, componentes originais, conta opcional, Minha Lista e WhatsApp em Django. Painel Farmarela com catálogo, clientes, operadores, configurações e auditoria. Importador PostgreSQL com simulação, validação de mídia e compatibilidade com hashes bcrypt. Configuração de desenvolvimento, Docker Compose, Blueprint Render, GitHub Actions e documentação operacional.

## Homologação da unidade

| Etapa | Evidência de conclusão |
|---|---|
| Restaurar cópia recente do legado e importar no destino de homologação | Totais conciliados, mídia conferida e amostra de contas autorizadas com consentimento, favoritos e lista corretos |
| Validar o deploy Linux no provedor | Build bem-sucedido, verificação HTTPS e health check, imagem de teste preservada após reinício e redeploy |
| Testar fluxos externos | E-mail entregue pelo SMTP real, recuperação concluída, número e texto do WhatsApp confirmados pela farmácia |
| Validar operação | Responsável aprova aparência e fluxos em aparelhos da unidade, aprova a ativação da retenção diária e revisa níveis de acesso, horários, dados comerciais e política de retenção |
| Realizar corte | Backup restaurável, janela de gravação encerrada no legado, importação final reconciliada e procedimento de retorno disponível |

A carga efetiva em produção depende de um dump e das mídias reais. O ZIP original continha o esquema e o mostruário de referência. Datas e preços fictícios do comando carregar_exemplo servem à demonstração. Use a base real para a publicação.

