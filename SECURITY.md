# Política de segurança

## Versões suportadas

A versão principal atual recebe correções de segurança.

## Relato responsável

Não publique vulnerabilidades em issues abertas. Envie o relato de forma privada ao mantenedor do repositório, incluindo impacto, passos de reprodução e sugestão de correção quando possível.

## Proteções implementadas

- hashing de senha com `scrypt` e salt aleatório;
- JWT assinado, com emissor e expiração;
- refresh tokens aleatórios armazenados somente como hash;
- rotação e revogação de refresh token;
- autorização por perfis;
- isolamento multiempresa no servidor;
- validação Pydantic;
- consultas SQL parametrizadas pelo SQLAlchemy;
- rate limiting em memória;
- CORS restritivo configurável;
- cabeçalhos de segurança;
- respostas genéricas para erros internos;
- `traceId` para investigação sem expor stack trace;
- secrets fora do repositório.

## Antes de produção

- substitua `JWT_SECRET`;
- não use as senhas demonstrativas;
- defina `SEED_DEMO=false`;
- restrinja `CORS_ORIGINS`;
- utilize HTTPS;
- armazene secrets no painel do provedor;
- configure backups e retenção de logs;
- substitua o rate limiter em memória por Redis ao usar múltiplas réplicas.
