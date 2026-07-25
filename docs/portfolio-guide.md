# Guia para avaliação do projeto

Este repositório foi organizado para funcionar como **projeto-vitrine** e como aplicação executável.

## Avaliação em poucos minutos

1. Abra o `README.md` e veja as telas, capacidades e diagrama de arquitetura.
2. Acesse `showcase/index.html` ou o GitHub Pages para explorar a demonstração visual sem backend.
3. Consulte `docs/architecture.md` e os ADRs para entender as decisões técnicas.
4. Leia os testes de conflito, idempotência e isolamento em `tests/`.
5. Confira os workflows em `.github/workflows/`.

## O que o projeto demonstra

- modelagem de produto e experiência do usuário;
- arquitetura em camadas e separação de responsabilidades;
- autenticação, autorização por perfil e isolamento multiempresa;
- consistência transacional em um cenário concorrente;
- API documentada e respostas de erro previsíveis;
- testes automatizados e integração contínua;
- Docker, migrations e configuração por ambiente;
- documentação para manutenção e evolução.

## Modos de demonstração

| Modo | Precisa de backend? | Finalidade |
|---|---:|---|
| README + imagens | Não | leitura rápida no GitHub |
| Showcase estático | Não | navegação visual interativa |
| SQLite local | Sim, integrado | avaliação funcional sem PostgreSQL |
| Docker Compose | Sim | ambiente completo com PostgreSQL |
| Nuvem | Opcional | uso público ou demonstração online |

## Limites intencionais

A versão atual não envia mensagens reais nem processa pagamentos. O padrão Outbox registra os eventos necessários para integrar esses provedores depois, sem transformar credenciais externas em requisito para executar o projeto.
