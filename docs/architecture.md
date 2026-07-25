# Arquitetura

## Visão geral

O AgendaHub organiza as responsabilidades em camadas, mantendo regras de negócio independentes da interface web.

```mermaid
flowchart LR
    Browser[Frontend responsivo] --> API[FastAPI / Rotas]
    Swagger[Swagger e ReDoc] --> API
    API --> Application[Camada de aplicação]
    Application --> Domain[Domínio]
    Application --> Infrastructure[Infraestrutura]
    Infrastructure --> DB[(PostgreSQL)]
    Application --> Audit[(Audit logs)]
    Application --> Outbox[(Outbox events)]
```

## Camadas

### `app/domain`

Contém os conceitos estáveis do domínio, como perfis de usuário e estados do agendamento.

### `app/application`

Contém DTOs, validações e casos de uso. É onde ficam as regras de disponibilidade, transições de estado, idempotência, cancelamento e isolamento multiempresa.

### `app/infrastructure`

Contém mapeamentos SQLAlchemy, criação de conexão, suporte a PostgreSQL/SQLite e dados demonstrativos.

### `app/api`

Expõe endpoints, aplica autenticação/autorização e traduz resultados para HTTP.

### `app/core`

Centraliza configuração, assinatura JWT, hashing de senha, respostas de erro e middleware de segurança.

## Isolamento multiempresa

O access token contém os identificadores do usuário e da empresa. O usuário é carregado novamente do banco em cada requisição autenticada. As consultas de dados de negócio sempre incluem `tenant_id` do usuário autenticado.

O identificador de empresa enviado pelo cliente não é usado para autorizar recursos privados.

## Prevenção de dupla reserva

No PostgreSQL, a criação de agendamento bloqueia a linha do profissional durante a transação. Em seguida, verifica sobreposição com agendamentos ativos e bloqueios de agenda. Isso serializa reservas concorrentes para o mesmo profissional.

A regra de sobreposição é:

```text
inicio_novo < fim_existente AND fim_novo > inicio_existente
```

O intervalo configurado no serviço compõe `reserved_until_at`, evitando que outro atendimento comece antes do período de preparação terminar.

## Idempotência

A combinação abaixo é única:

```text
tenant_id + customer_id + idempotency_key
```

Quando a mesma requisição é repetida, a API devolve o agendamento já criado, em vez de duplicá-lo.

## Auditoria e Outbox

Mudanças relevantes geram `audit_logs`. Eventos destinados a integrações são gravados em `outbox_events` dentro da mesma transação dos dados principais. Isso evita o cenário em que o agendamento é confirmado, mas o evento de notificação é perdido.

## Frontend

A interface usa HTML, CSS e JavaScript sem dependências externas de runtime. Os arquivos são servidos pela própria API. Assim, há um único domínio, um único container e nenhuma etapa de build de frontend.
