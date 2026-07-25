# ADR 001 — Monólito modular como arquitetura inicial

## Status

Aceito.

## Contexto

O produto precisa demonstrar regras de negócio, API, interface, persistência, testes e deploy sem impor uma operação distribuída desnecessária.

## Decisão

Utilizar um monólito modular em FastAPI, com diretórios separados para API, aplicação, domínio, infraestrutura e frontend integrado.

## Consequências

- inicialização e deploy mais simples;
- transações locais e consistentes;
- menor custo cognitivo para avaliação do portfólio;
- possibilidade de extrair workers ou serviços somente quando houver necessidade real.
