# Testes e qualidade

## Comando único

```bash
./scripts/check.sh
```

## Verificações executadas

- compilação de todos os módulos Python;
- análise sintática do JavaScript do navegador com Node;
- lint Ruff;
- conferência de formatação Ruff;
- criação completa do banco por migração;
- reversão de todas as migrações;
- recriação do banco;
- testes automatizados;
- relatório de cobertura com mínimo obrigatório de 75%.

## Cenários cobertos

- hashing com salt aleatório e verificação de senha;
- cadastro de empresa e proprietário;
- login correto e inválido;
- rotação, reutilização proibida e revogação de refresh token;
- erros Problem Details e validações;
- permissões por perfil;
- cadastro público de cliente;
- isolamento entre empresas;
- criação de serviço e profissional;
- disponibilidade;
- criação e repetição idempotente de agendamento;
- conflito de horário;
- cancelamento e liberação do horário;
- transições de status válidas e inválidas;
- privacidade da resposta pública;
- bloqueio da criação incorreta de profissional pelo endpoint genérico;
- carregamento da interface, OpenAPI e health checks.

## CI

O workflow `.github/workflows/ci.yml` usa PostgreSQL como service container. Ele valida as migrações no PostgreSQL, executa os testes e monta a imagem Docker a cada push ou pull request.
