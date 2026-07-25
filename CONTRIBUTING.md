# Contribuindo

1. Crie uma branch a partir de `main`.
2. Faça mudanças pequenas e acompanhadas de testes.
3. Execute `./scripts/check.sh`.
4. Não inclua `.env`, bancos locais, tokens ou credenciais.
5. Abra um pull request descrevendo problema, solução e testes executados.

## Padrões

- Python 3.13;
- formatação e lint com Ruff;
- regras de negócio na camada `application`;
- toda consulta privada deve filtrar pelo `tenant_id` do usuário autenticado;
- mudanças de schema devem incluir migration Alembic;
- novos endpoints devem aparecer no OpenAPI e ter testes.
