# Banco de dados

O ambiente de produção usa PostgreSQL. SQLite é suportado para desenvolvimento rápido e testes isolados.

## Diagrama

```mermaid
erDiagram
    TENANTS ||--o{ USERS : possui
    TENANTS ||--o{ SERVICES : possui
    TENANTS ||--o{ PROFESSIONAL_PROFILES : possui
    TENANTS ||--o{ APPOINTMENTS : possui
    USERS ||--o| PROFESSIONAL_PROFILES : perfil
    PROFESSIONAL_PROFILES ||--o{ PROFESSIONAL_SERVICES : realiza
    SERVICES ||--o{ PROFESSIONAL_SERVICES : atribuido
    PROFESSIONAL_PROFILES ||--o{ WORKING_HOURS : expediente
    PROFESSIONAL_PROFILES ||--o{ SCHEDULE_BLOCKS : bloqueios
    USERS ||--o{ APPOINTMENTS : cliente
    PROFESSIONAL_PROFILES ||--o{ APPOINTMENTS : atende
    SERVICES ||--o{ APPOINTMENTS : servico
    USERS ||--o{ REFRESH_TOKENS : tokens
    TENANTS ||--o{ AUDIT_LOGS : auditoria
    TENANTS ||--o{ OUTBOX_EVENTS : eventos
```

## Tabelas

- `tenants`: empresas e fuso horário;
- `users`: usuários e perfil de acesso;
- `refresh_tokens`: hashes dos tokens de renovação e cadeia de rotação;
- `services`: catálogo, duração, intervalo, preço e política de cancelamento;
- `professional_profiles`: dados profissionais;
- `professional_services`: relação N:N entre profissional e serviço;
- `working_hours`: intervalos semanais de expediente;
- `schedule_blocks`: folgas, férias e bloqueios pontuais;
- `appointments`: reservas, estados e idempotência;
- `audit_logs`: histórico de ações;
- `outbox_events`: eventos pendentes/processados para integrações.

## Integridade

O banco aplica, entre outras, estas restrições:

- slug de empresa único;
- e-mail único dentro da empresa;
- nome de serviço único dentro da empresa;
- duração positiva e preço não negativo;
- fim de expediente posterior ao início;
- fim de bloqueio posterior ao início;
- fim de agendamento posterior ao início;
- fim da reserva maior ou igual ao fim do atendimento;
- idempotência única por empresa e cliente.

## Migrações

```bash
alembic upgrade head
alembic downgrade -1
alembic current
alembic history
```

O container executa `alembic upgrade head` automaticamente antes da aplicação.
