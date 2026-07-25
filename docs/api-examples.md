# Exemplos de API

## Login

```http
POST /api/auth/login
Content-Type: application/json

{
  "tenant_slug": "clinica-demo",
  "email": "owner@demo.com",
  "password": "Demo@123"
}
```

## Criar serviço

```http
POST /api/services
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "name": "Consulta especializada",
  "description": "Atendimento demonstrativo",
  "duration_minutes": 60,
  "buffer_minutes": 15,
  "price_cents": 18000,
  "cancellation_window_hours": 24
}
```

## Consultar disponibilidade

```http
GET /api/appointments/availability?professional_id=<uuid>&service_id=<uuid>&date=2026-07-29
Authorization: Bearer <access_token>
```

## Criar agendamento com idempotência

```http
POST /api/appointments
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "professional_id": "<uuid>",
  "service_id": "<uuid>",
  "customer_id": "<uuid>",
  "start_at": "2026-07-29T09:00:00-03:00",
  "notes": "Primeiro atendimento",
  "idempotency_key": "portfolio-example-0001"
}
```

Uma repetição com a mesma chave retorna o mesmo recurso. Uma tentativa para o mesmo profissional e horário com outra chave retorna `409 Conflict`.
