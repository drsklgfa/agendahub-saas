# Relatório de validação — AgendaHub SaaS 2.0.0

Data da validação final: **25 de julho de 2026**.

## Objetivo da versão

Esta edição foi preparada prioritariamente como **projeto-vitrine para GitHub**. O repositório se sustenta sozinho como apresentação técnica e visual, sem exigir hospedagem externa:

- README ilustrado e navegável;
- demonstração estática em `showcase/`, sem backend ou banco;
- aplicação funcional completa para execução local;
- Docker e PostgreSQL para ambiente mais próximo de produção;
- documentação de arquitetura, banco, testes, deploy e decisões técnicas;
- CI, GitHub Pages, CodeQL, Dependabot e templates de colaboração.

## Resultado consolidado

| Verificação | Resultado |
|---|---|
| compilação dos módulos Python | aprovada |
| sintaxe dos JavaScripts | aprovada |
| integridade estrutural do repositório | aprovada |
| testes automatizados | **14 aprovados, 0 falhas** |
| cobertura do backend | **84,83%** |
| mínimo obrigatório de cobertura | 75% |
| migrations SQLite | upgrade, downgrade e novo upgrade aprovados |
| execução real com Uvicorn | aprovada |
| smoke test HTTP | aprovado |
| arquivos JSON, YAML e scripts shell | aprovados |
| pacote ZIP | conferido após a geração |

## Testes automatizados

A suíte cobre, entre outros pontos:

- registro de empresa e proprietário;
- login, access token, refresh rotativo e logout;
- hashing e verificação segura de senha;
- permissões por perfil;
- isolamento entre empresas;
- serviços, profissionais, clientes e agenda;
- consulta pública de disponibilidade;
- criação, cancelamento e transições de agendamento;
- idempotência;
- conflito de horário e rollback;
- privacidade dos dados públicos;
- health checks e endpoints da plataforma;
- integridade da demonstração estática;
- consistência do seed demonstrativo.

Comando executado:

```bash
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=75 -q
```

Resultado: **14 passed** e cobertura total de **84,83%**.

## Banco de dados e execução

O ciclo de migrations foi validado com SQLite:

1. `alembic upgrade head`;
2. `alembic downgrade base`;
3. `alembic upgrade head` novamente.

A aplicação também foi iniciada com Uvicorn e dados fictícios. Foram verificados por HTTP:

- readiness health check;
- login do proprietário;
- resumo do dashboard;
- dados públicos da empresa;
- serviços e profissionais demonstrativos;
- clientes fictícios;
- agendamentos passados e futuros em diferentes estados.

O seed final contém **4 serviços, 2 profissionais, 5 clientes e 10 agendamentos fictícios**, permitindo que a interface seja avaliada sem preparação manual de dados.

## Vitrine estática

A pasta `showcase/` foi validada sem dependências externas. Ela contém HTML, CSS e JavaScript próprios e pode:

- ser aberta diretamente no navegador;
- permanecer apenas como conteúdo do repositório;
- ser publicada opcionalmente pelo workflow de GitHub Pages;
- demonstrar dashboard, agenda, serviços e profissionais sem expor ou persistir dados.

As imagens em `docs/assets/` foram renderizadas a partir dos próprios arquivos visuais do projeto e incluídas no README.

## Qualidade do repositório

Foram verificados:

- ausência dos marcadores proibidos definidos em `scripts/validate_repo.py`;
- coleção Postman com JSON válido;
- workflows e arquivos YAML analisáveis;
- scripts shell com sintaxe válida;
- JavaScript da aplicação e do showcase com `node --check`;
- módulos Python com `compileall`;
- arquivos essenciais, screenshots, documentação e automações presentes.

O workflow `CI` mantém as verificações de Ruff (`check` e `format --check`) em cada push ou pull request. A repetição local dessa ferramenta específica não foi possível na última rodada porque o gateway do registro de pacotes retornou HTTP 503 ao tentar obter o executável. As demais verificações, incluindo os 14 testes e a cobertura, foram concluídas localmente. O CI continuará sendo a verificação independente de lint e formatação no GitHub.

## Limites honestos

O ambiente utilizado não disponibilizava Docker Engine, portanto o `docker build` não foi executado localmente nesta rodada. Foram validados separadamente o Dockerfile, o Compose, os scripts de entrada, as dependências, as migrations e a execução real da aplicação. O workflow de CI contém uma etapa de build da imagem em runner Linux.

Nenhum software pode ter funcionamento literalmente garantido em qualquer computador, porque portas ocupadas, permissões, versões do Docker, rede e variáveis de ambiente podem variar. Para os modos documentados, o repositório foi revisado e as verificações disponíveis acima terminaram sem falhas, com as ressalvas explícitas sobre Ruff local e Docker Engine.
