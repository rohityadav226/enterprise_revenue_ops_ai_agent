# NexusFlow: Enterprise Revenue Operations AI Agent

<p align="center">
  <strong>An AI-powered Revenue Operations assistant for B2B SaaS teams</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue?logo=python" />
  <img src="https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi" />
  <img src="https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql" />
  <img src="https://img.shields.io/badge/LangGraph-Orchestration-purple" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-orange" />
</p>

---

## Overview

NexusFlow is an enterprise-oriented Applied AI project built around a fictional B2B SaaS company. It provides a natural-language interface to Revenue Operations data and internal business knowledge.

The application combines deterministic analytics services, LLM-based intent and filter extraction, Retrieval-Augmented Generation (RAG), and stateful LangGraph workflows. It is designed to provide grounded answers while keeping database access, document retrieval, and tool execution permission-controlled.

The core design principle is that the LLM does not receive unrestricted database access. It selects from predefined business capabilities, while application services validate inputs, enforce access controls, execute queries, and construct responses.

## Implemented Capabilities

### Revenue Operations analytics

The agent can answer questions using controlled analytics services for:

- Pipeline overview, including open and weighted pipeline.
- Pipeline distribution by sales stage.
- Bookings across reporting periods.
- Account summaries and account filters.
- Win-rate analysis by salesperson.
- Salesperson performance against configured sales targets.

Analytics results are generated from PostgreSQL business records. The application uses deterministic response formatting for supported analytics outputs rather than relying on the LLM to calculate business metrics.

### Natural-language interaction

- Intent classification for analytics, knowledge, hybrid, general, unsupported, destructive, and direct-SQL requests.
- Structured extraction of supported filters from natural-language questions.
- Resolution of salesperson and product names to database identifiers.
- Explicit API-supplied filters take precedence over extracted filters.
- Clarification when required information is missing, such as an exact sales-target reporting period.
- Follow-up question contextualization using conversation history.

### Enterprise knowledge retrieval

- Document parsing and chunking.
- Embedding generation through the configured OpenAI provider.
- Vector similarity retrieval with pgvector.
- Document metadata and classification-aware access controls.
- Grounded answers with source references.
- Hybrid workflows that combine analytics results with retrieved company knowledge.
- RAG evaluation utilities and an evaluation dataset.

### Stateful conversations

- LangGraph state management for multi-step analytics and RAG workflows.
- Conversation thread identifiers.
- PostgreSQL-backed LangGraph checkpoint persistence.
- Conversation history retrieval through an authenticated API endpoint.
- Follow-up questions that can preserve relevant prior context and analytics filters.

### Backend and security foundation

- Modular FastAPI application.
- PostgreSQL database with SQLAlchemy models and Alembic migrations.
- JWT authentication and role-based access control.
- Password hashing with Argon2.
- Validated request and response schemas.
- Controlled analytics tool execution instead of arbitrary SQL execution.
- Unit, API, and PostgreSQL integration tests.

## Architecture

```text
                         User
                          |
                          v
                    FastAPI API
                          |
               Authentication and RBAC
                          |
                          v
                  LangGraph Workflow
                          |
       +------------------+-------------------+
       |                  |                   |
       v                  v                   v
  Contextualize       Classify Intent    Extract Filters
       |                  |                   |
       +------------------+-------------------+
                          |
                 Route by Request Type
                          |
            +-------------+-------------+
            |                           |
            v                           v
     Analytics Services             RAG Retrieval
            |                           |
            v                           v
       PostgreSQL                  pgvector
            |                           |
            +-------------+-------------+
                          |
                          v
               Grounded Response Builder
                          |
                          v
                 Persist Conversation
```

Analytics-only questions use the relevant deterministic business service. Knowledge-only questions use document retrieval and grounded answer generation. Hybrid questions combine both paths. Unsupported, destructive, and direct-SQL requests are handled through separate controlled routes.

## Technology Stack

| Area | Technologies |
|---|---|
| API and backend | Python, FastAPI, Pydantic, Uvicorn |
| Database | PostgreSQL, SQLAlchemy, Psycopg, Alembic |
| Authentication | JWT, Argon2, role-based access control |
| LLM integration | OpenAI API, structured outputs, function/tool calling |
| Agent orchestration | LangGraph, LangChain Core |
| RAG | Embeddings, pgvector, document chunking, retrieval, citations |
| Conversation persistence | LangGraph PostgreSQL checkpointer |
| Testing | pytest, pytest-asyncio, HTTPX |

## Repository Structure

```text
.
├── app/
│   ├── agents/          # Intent classification and LangGraph workflows
│   ├── data/            # Knowledge-base source and evaluation data
│   ├── models/          # SQLAlchemy database models
│   ├── prompts/         # LLM and agent prompts
│   ├── routers/         # FastAPI endpoints
│   ├── schemas/         # Pydantic schemas
│   ├── scripts/         # Data, RAG, and development utilities
│   ├── services/        # Analytics, LLM, and RAG services
│   ├── database.py
│   └── main.py
├── migrations/          # Alembic migrations
├── tests/               # Unit, API, and integration tests
├── .env.example
├── alembic.ini
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 or newer.
- PostgreSQL with the pgvector extension available.
- An OpenAI API key.

### 1. Clone the repository

```bash
git clone https://github.com/rohityadav226/enterprise_revenue_ops_ai_agent.git
cd enterprise_revenue_ops_ai_agent
```

### 2. Create and activate a virtual environment

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and set the values for your environment. The application requires database credentials, a JWT signing secret, and an OpenAI API key.

Example:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/enterprise_ai
OPENAI_API_KEY=your_openai_api_key

JWT_SECRET_KEY=replace_with_a_long_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Optional. The application uses its configured default when omitted.
OPENAI_MODEL=your_supported_model

# Required only for PostgreSQL integration tests.
TEST_DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/enterprise_ai_test
```

Use a separate database for integration tests. The integration test fixture checks that the database name ends with `_test`. Never use a development or production database as `TEST_DATABASE_URL`.

Do not commit `.env`, API keys, database passwords, or production signing secrets.

### 5. Apply database migrations

```bash
alembic upgrade head
```

### 6. Seed the RevOps sample data

```bash
python -m app.seed_revops
```

Run the seed command only against a development database.

### 7. Start the API

```bash
uvicorn app.main:app --reload
```

The API documentation is available at:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

The application lifespan initializes the OpenAI provider and PostgreSQL-backed LangGraph checkpointer. Ensure the database and required environment variables are configured before starting the API.

## Running Tests

Run the complete suite:

```bash
python -m pytest -q
```

The standard test configuration uses an isolated SQLite database for applicable unit and API tests. PostgreSQL integration tests require `TEST_DATABASE_URL` pointing to a dedicated database whose name ends with `_test`.

The latest local test run reported **197 passed**.

## Current Development Status

The project follows a structured 60-day practical engineering roadmap.

| Phase | Scope | Status |
|---|---|---|
| Backend foundation | FastAPI, PostgreSQL, SQLAlchemy, migrations, authentication, RBAC | Completed |
| RevOps analytics | Business models, analytics services, integration and performance tests | Completed |
| LLM integration | Async provider, structured output, function/tool calling | Completed |
| RAG | Document processing, embeddings, pgvector retrieval, access controls, grounded answers, evaluation | Completed |
| Agent orchestration | LangGraph routing, analytics/RAG workflows, hybrid requests, contextualization, filter extraction | Completed through Day 40 |
| Conversation state | Thread identifiers, PostgreSQL checkpointing, conversation-history retrieval | Completed through Day 40 |
| Human-in-the-loop | Propose operational actions and require authorized approval before execution | Next phase |
| MCP and production | MCP integration, evaluation hardening, Docker, AWS deployment, observability, CI/CD | Planned |

## Next Development Milestone

The next milestone is a human-in-the-loop approval workflow. The agent will be able to prepare proposed sales follow-up activities, but proposals must remain pending until an authorized user explicitly approves them. The approval endpoint, not the LLM tool-calling loop, will control the eventual database write.

## Engineering Principles

- Keep business calculations in deterministic application services.
- Expose only allowlisted tools to the LLM.
- Never provide unrestricted SQL execution to the model.
- Treat retrieved documents as untrusted input and enforce document access controls.
- Ground knowledge answers in retrieved evidence and source references.
- Preserve conversation state with explicit thread ownership and authorization.
- Require human approval before consequential write operations.
- Test failure paths, permissions, and integration behavior, not only happy paths.

---

**Project:** NexusFlow Enterprise Revenue Operations AI Agent  
**Domain:** Applied AI, Agentic AI, RAG, and Enterprise Automation  
**Current checkpoint:** Day 40 completed  
**Latest reported test result:** 197 passing
