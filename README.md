<div align="center">
  <img src="docs/assets/logo.svg" alt="AgendaHub SaaS" width="320">
  <h3>Agendamento de serviços com experiência de produto e engenharia de software.</h3>
  <p>Projeto-vitrine full-stack, multiempresa, responsivo, testado e pronto para execução local ou deploy opcional.</p>

  <p>
    <img alt="Versão" src="https://img.shields.io/badge/versão-2.0.0-176b5b">
    <img alt="Python" src="https://img.shields.io/badge/Python-3.13-3776AB">
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.128-009688">
    <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-17-4169E1">
    <img alt="Testes" src="https://img.shields.io/badge/testes-automatizados-success">
    <img alt="Licença MIT" src="https://img.shields.io/badge/licença-MIT-black">
  </p>
</div>

---

![Dashboard do AgendaHub](docs/assets/dashboard.png)

## Por que este repositório existe

O **AgendaHub SaaS** foi construído principalmente como um **projeto de apresentação no GitHub**. Ele não depende de uma instância pública para ser compreendido ou avaliado:

- o README mostra o produto e as decisões técnicas;
- as imagens representam a interface real e foram renderizadas a partir dos próprios arquivos do projeto;
- `showcase/index.html` oferece uma demonstração visual interativa sem backend;
- a API, a interface, o banco e os testes estão completos no repositório;
- quem desejar pode executar localmente com SQLite ou Docker + PostgreSQL;
- deploy em nuvem continua possível, mas é opcional.

> O GitHub é a vitrine principal. A infraestrutura externa não é requisito para este projeto cumprir seu objetivo de portfólio.

## Navegação rápida

| Quero conhecer... | Onde acessar |
|---|---|
| apresentação visual | [`showcase/index.html`](showcase/index.html) |
| visão técnica | [`docs/architecture.md`](docs/architecture.md) |
| guia para avaliadores | [`docs/portfolio-guide.md`](docs/portfolio-guide.md) |
| banco de dados | [`docs/database.md`](docs/database.md) |
| exemplos de API | [`docs/api-examples.md`](docs/api-examples.md) |
| estratégia de testes | [`docs/testing.md`](docs/testing.md) |
| decisões arquiteturais | [`docs/adr/`](docs/adr/) |
| validação executada | [`VALIDATION_REPORT.md`](VALIDATION_REPORT.md) |

## Experiência do produto

### Painel administrativo

Gestão de serviços, profissionais, clientes e agendamentos em uma interface responsiva, com indicadores, distribuição de status e visão dos próximos sete dias.

<table>
  <tr>
    <td width="50%"><img src="docs/assets/login.png" alt="Tela de acesso do AgendaHub"></td>
    <td width="50%"><img src="docs/assets/dashboard.png" alt="Dashboard do AgendaHub"></td>
  </tr>
  <tr>
    <td align="center"><strong>Acesso demonstrativo por perfil</strong></td>
    <td align="center"><strong>Visão operacional e indicadores</strong></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/appointments.png" alt="Gestão de agendamentos"></td>
    <td width="50%"><img src="docs/assets/public-booking.png" alt="Página pública de agendamento"></td>
  </tr>
  <tr>
    <td align="center"><strong>Agenda, filtros e transições de status</strong></td>
    <td align="center"><strong>Reserva pública por serviço e profissional</strong></td>
  </tr>
</table>

### Perfis de acesso

| Perfil | Principais permissões |
|---|---|
| **Proprietário** | visão completa da empresa, serviços, equipe, clientes e agenda |
| **Administrador** | operação diária, cadastros e gerenciamento de atendimentos |
| **Profissional** | agenda própria e transições do atendimento |
| **Cliente** | consulta e gerenciamento de seus agendamentos |

## Capacidades implementadas

### Produto e negócio

- SaaS multiempresa com isolamento por `tenant_id`;
- cadastro da empresa e do proprietário;
- serviços com duração, intervalo, preço e janela de cancelamento;
- profissionais com expediente semanal e associação N:N a serviços;
- bloqueios, folgas e indisponibilidades;
- clientes e histórico de agendamentos;
- página pública de reserva;
- consulta de horários disponíveis;
- agendamentos pendentes, confirmados, concluídos, cancelados e ausência;
- dashboard operacional e filtros;
- dados fictícios ricos para avaliação imediata.

### Regras robustas

- validação de expediente, duração e intervalo;
- verificação de vínculo entre profissional e serviço;
- bloqueio pessimista no PostgreSQL;
- transação atômica para reserva, auditoria e Outbox;
- prevenção de dois agendamentos para o mesmo profissional e período;
- idempotência para repetição segura da requisição;
- transições de status controladas;
- rollback e resposta `409 Conflict` em disputa de horário.

### Segurança

- JWT com access token de curta duração;
- refresh token rotativo e revogável;
- senha com `scrypt`, salt aleatório e comparação segura;
- RBAC por perfil;
- separação de dados entre empresas;
- rate limiting geral e específico para autenticação;
- CORS configurável;
- cabeçalhos de segurança;
- variáveis sensíveis fora do repositório;
- respostas de erro no padrão Problem Details com `traceId`;
- CodeQL e Dependabot configurados no GitHub.

## Arquitetura

```mermaid
flowchart LR
    UI[Frontend responsivo] --> API[FastAPI Controllers]
    API --> APP[Application Services]
    APP --> DOMAIN[Domain Rules]
    APP --> INFRA[Infrastructure]
    INFRA --> DB[(PostgreSQL / SQLite)]
    APP --> AUDIT[(Audit Logs)]
    APP --> OUTBOX[(Outbox Events)]

    subgraph Multiempresa
      TENANT[Tenant Context]
      RBAC[Role-Based Access]
    end

    API --> TENANT
    TENANT --> APP
    RBAC --> APP
```

```text
app/
├── api/                 # rotas, autenticação e dependências HTTP
├── application/         # casos de uso, DTOs e orquestração
├── core/                # configuração, segurança, erros e middleware
├── domain/              # estados e conceitos centrais
├── infrastructure/      # SQLAlchemy, banco, modelos e seed
└── static/              # frontend integrado

alembic/                 # migrations versionadas
tests/                   # testes automatizados
showcase/                # demonstração estática para GitHub Pages
docs/                    # arquitetura, ADRs, banco, testes e deploy
scripts/                 # execução e validação
.github/                  # CI, Pages, CodeQL, Dependabot e templates
```

A escolha por **monólito modular** mantém o projeto simples de executar e avaliar, enquanto as camadas deixam explícitos os limites entre HTTP, casos de uso, regras e persistência. Consulte o [ADR 001](docs/adr/001-monolith-first.md).

## Demonstração sem publicar a aplicação

Abra `showcase/index.html` diretamente no navegador. Essa experiência:

- funciona somente com HTML, CSS e JavaScript;
- usa dados fictícios;
- permite navegar entre dashboard, agenda, serviços e profissionais;
- não envia informações nem exige banco de dados;
- pode ser publicada pelo workflow `GitHub Pages Showcase` usando apenas recursos do GitHub.

Detalhes: [`docs/github-pages.md`](docs/github-pages.md).

## Executar funcionalmente sem Docker

O modo local usa SQLite e não exige PostgreSQL.

```bash
python -m venv .venv
```

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
$env:DATABASE_URL = "sqlite:///./agendahub.db"
$env:AUTO_CREATE_DB = "true"
$env:SEED_DEMO = "true"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Também é possível executar:

```powershell
.\scripts\demo.ps1
```

### Linux ou macOS

```bash
./scripts/demo.sh
```

Acesse:

| Recurso | Endereço local |
|---|---|
| aplicação | `http://localhost:8000` |
| página pública | `http://localhost:8000/agendar/clinica-demo` |
| Swagger | `http://localhost:8000/docs` |
| ReDoc | `http://localhost:8000/redoc` |
| health check | `http://localhost:8000/api/health/ready` |

## Executar ambiente completo com Docker

```bash
cp .env.example .env

docker compose up --build
```

O Compose inicia:

- aplicação FastAPI e frontend integrado;
- PostgreSQL 17;
- migrations Alembic antes da API;
- health checks;
- volume persistente.

Para encerrar:

```bash
docker compose down
```

## Contas demonstrativas

Empresa: `clinica-demo`

| Perfil | E-mail | Senha |
|---|---|---|
| Proprietário | `owner@demo.com` | `Demo@123` |
| Administrador | `admin@demo.com` | `Demo@123` |
| Profissional | `professional@demo.com` | `Demo@123` |
| Cliente | `customer@demo.com` | `Demo@123` |

Essas credenciais e todos os registros do seed são exclusivamente fictícios.

## API

### Autenticação

- `POST /api/auth/register-tenant`
- `POST /api/auth/login`
- `POST /api/auth/refresh`
- `POST /api/auth/logout`
- `GET /api/auth/me`

### Gestão

- `/api/users`
- `/api/services`
- `/api/professionals`
- `/api/professionals/{id}/working-hours`
- `/api/professionals/{id}/blocks`
- `/api/appointments`
- `/api/dashboard/summary`

### Público

- `GET /api/public/{tenant_slug}`
- `GET /api/public/{tenant_slug}/availability`
- `POST /api/public/{tenant_slug}/customers`

Veja requisições completas em [`docs/api-examples.md`](docs/api-examples.md) e na coleção [`AgendaHub.postman_collection.json`](AgendaHub.postman_collection.json).

## Qualidade e validação

O workflow de CI executa:

1. instalação limpa das dependências;
2. compilação dos módulos Python;
3. validação dos JavaScripts da aplicação e do showcase;
4. verificação de integridade do repositório;
5. lint e formatação;
6. ciclo `upgrade → downgrade → upgrade` das migrations no PostgreSQL;
7. testes automatizados e cobertura;
8. build da imagem Docker.

Execução local completa:

```bash
./scripts/check.sh
```

No PowerShell:

```powershell
.\scripts\validate.ps1
```

Os cenários incluem:

- registro, login, refresh rotativo e logout;
- validação e erros padronizados;
- permissões por perfil;
- isolamento entre empresas;
- criação e cancelamento de agendamento;
- idempotência;
- conflito transacional;
- transições válidas e inválidas;
- privacidade da página pública;
- health checks, métricas e ativos do frontend;
- integridade do showcase de portfólio.

Resultados conferidos estão em [`VALIDATION_REPORT.md`](VALIDATION_REPORT.md).

## Automação no GitHub

| Workflow / recurso | Função |
|---|---|
| `CI` | testes, migrations, lint, cobertura e Docker build |
| `GitHub Pages Showcase` | publica somente a demonstração estática |
| `CodeQL` | análise de segurança de Python e JavaScript |
| `Dependabot` | atualizações mensais de Python e GitHub Actions |
| templates | padronização de issues e pull requests |

## Deploy opcional

A aplicação não precisa ser publicada para servir como projeto de portfólio. Caso seja necessário transformá-la em uma demonstração pública ou produto utilizável, o repositório contém:

- `Dockerfile`;
- `compose.yaml`;
- `railway.json`;
- `render.yaml`;
- migrations;
- health checks;
- documentação em [`docs/deployment.md`](docs/deployment.md).

## Evolução possível

A tabela `outbox_events` já registra eventos de criação e cancelamento na mesma transação do agendamento. Uma evolução pode adicionar workers para:

- e-mail transacional;
- WhatsApp ou SMS;
- lembretes e confirmação automática;
- webhooks;
- pagamentos;
- sincronização com calendários externos.

Essas integrações não foram usadas como dependência obrigatória para preservar uma instalação simples e reproduzível.

## Licença

Distribuído sob licença MIT. Consulte [`LICENSE`](LICENSE).
