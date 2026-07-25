# ADR 002 — Multi-tenancy por coluna e contexto autenticado

## Status

Aceito.

## Contexto

Empresas diferentes utilizam a mesma aplicação e não podem acessar dados umas das outras.

## Decisão

Adicionar `tenant_id` às entidades de negócio e obter o tenant pelo usuário autenticado. Consultas internas sempre filtram pelo tenant. Rotas públicas usam um `slug` controlado e retornam somente dados permitidos.

## Consequências

- modelagem simples para um projeto SaaS de pequeno e médio porte;
- testes explícitos de isolamento;
- necessidade de manter o filtro de tenant como regra obrigatória em novos casos de uso.
