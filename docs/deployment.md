# Deploy

## Requisitos

O destino precisa oferecer:

- execução de container Docker;
- variável `PORT` ou exposição da porta 8000;
- PostgreSQL;
- HTTPS no proxy do provedor;
- variáveis de ambiente protegidas.

## Variáveis mínimas de produção

```env
DATABASE_URL=postgresql://usuario:senha@host:5432/banco
JWT_SECRET=gere-um-segredo-longo-e-imprevisivel
ENVIRONMENT=production
AUTO_CREATE_DB=false
SEED_DEMO=false
CORS_ORIGINS=https://seu-dominio.com
```

O código aceita URLs iniciadas por `postgresql://` e as converte internamente para o driver Psycopg.

## Railway

1. Publique o repositório no GitHub.
2. Crie um novo projeto a partir do repositório.
3. Adicione PostgreSQL ao projeto.
4. Vincule a URL do banco a `DATABASE_URL`.
5. Configure `JWT_SECRET`, `ENVIRONMENT`, `SEED_DEMO` e `CORS_ORIGINS`.
6. Gere um domínio público.

O arquivo `railway.json` seleciona o Dockerfile e configura o health check.

## Render

1. Publique o repositório no GitHub.
2. Crie o Blueprint usando `render.yaml`.
3. Troque `https://SEU-DOMINIO` pela URL real em `CORS_ORIGINS`.
4. Confirme que `DATABASE_URL` veio do PostgreSQL criado pelo Blueprint.

## VPS ou servidor próprio

```bash
git clone <URL-DO-REPOSITORIO>
cd agendahub-saas
cp .env.example .env
# Edite senhas, segredo e domínio
docker compose up -d --build
```

Use um proxy reverso como Caddy, Nginx ou Traefik para HTTPS e domínio público.

## Checklist de produção

- alterar `JWT_SECRET`;
- usar senha forte do PostgreSQL;
- definir `SEED_DEMO=false` após a demonstração;
- limitar `CORS_ORIGINS` ao domínio real;
- manter HTTPS obrigatório;
- ativar backup automático do banco;
- monitorar `/api/health/ready`;
- coletar logs do container;
- revisar limites por IP para o volume esperado;
- criar um worker para processar Outbox caso notificações externas sejam habilitadas.
