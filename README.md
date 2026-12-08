# nutri-agent-engine

Backend engine for a WhatsApp-first AI nutrition assistant built and operated in production for about a year (~100 users) together with a co-builder friend.

Combines stateful **LangGraph** agents (persisted in PostgreSQL), **`pgvector` RAG** over the Brazilian TACO nutrition database, and a **PuLP linear-programming meal optimizer** behind a FastAPI + WhatsApp Business Cloud API backend.

> **Note:** This repository is a cleaned, de-branded archival export of the backend from a now-closed product we built and ran in 2024–2025 (secrets, internal infrastructure identifiers, and brand assets have been removed).

---

## Architecture

```mermaid
flowchart LR
    WA["WhatsApp Business Cloud API\n(Text, Meal Photos, Audio)"] --> API["FastAPI Gateway\n(app/routes/messages.py)"]
    API --> Service["FoodAssistantService\n(Timezone + Event Bus)"]
    Service --> LG["LangGraph NutriAgent\n(Error-Aware Tool Router)"]
    LG <--> Ckpt[("PostgreSQL\nLangGraph Checkpoints")]
    LG <--> Mem["Summary / Memory Agent\n(Long-Term, Short-Term & Active Edit Recall)"]
    LG --> Tools["Food & Meal Tools\n(Log, Edit, Delete, Daily Summary, Reactions)"]
    Tools <--> RAG[("PostgreSQL + pgvector\nBrazilian TACO Embeddings")]
    API --> Diet["Meal Plan Pipeline\n(CrewAI + PuLP Linear Programming)"]
    LG --> Obs["Langfuse Observability"]
```

---

## Key Engineering Highlights

- **Stateful Multi-Turn Agent (`app/agents/nutri_agent.py`):**
  - Built on **LangGraph** (`StateGraph`, `ToolNode`) with PostgreSQL checkpoint persistence (`langgraph-checkpoint-postgres`).
  - Custom `error_aware_tool_router` supporting direct-to-user responses (`should_return_result_to_user`), multi-step internal reasoning loops, and structured retry/graceful-degradation paths on tool validation errors.
  - Handles meal photos (multimodal estimation), natural-language meal logging, contextual edits (*"add juice to my last meal"*), and timezone-aware UTC storage (`app/core/timezone_utils.py`).
- **Two-Layer Context & Memory Separation (`app/agents/summary_assistant/`):**
  - Dedicated memory manager tracks long-term preferences, short-term conversational state, and active meal-edit IDs while keeping operational nutritional totals strictly grounded in database tool calls.
- **Hybrid RAG + Mathematical Optimization (`app/services/diet_calculator_service.py`, `embeddings/`):**
  - Food lookup combines **OpenAI `text-embedding-3-small`** embeddings stored in **`pgvector`** with fuzzy matching (`rapidfuzz`) over the Brazilian TACO nutritional dataset.
  - Macro-constrained meal plan generation pairs **CrewAI** food classification/bounds with **PuLP linear programming** so calorie and macronutrient targets are solved mathematically rather than guessed by an LLM.
- **Production SaaS Plumbing:**
  - Official **WhatsApp Business Cloud API** webhook verification, media download, and emoji reactions (`app/clients/whatsapp.py`, `app/schemas/whatsapp.py`).
  - Async **SQLAlchemy + Alembic** migrations, **Stripe** subscriptions, **AWS SES** transactional email, **PostHog** analytics, **Langfuse** tracing, and **Docker / AWS ECS** deployment workflow.

---

## Project Structure

```text
app/
├── agents/
│   ├── nutri_agent.py            # Main LangGraph agent + error-aware router
│   ├── nutritionist_assistant/   # System prompts & persona templates
│   ├── summary_assistant/        # Memory & conversation continuity manager
│   ├── meal_plan_assistant/      # Meal planning tools & food search
│   └── shared/                   # Food CRUD/RAG tools & error handling
├── clients/                      # WhatsApp Graph API, AWS SES, Stripe, PostHog
├── core/                         # Pydantic settings, async DB, timezone utils
├── routes/                       # Auth, patients, WhatsApp webhooks, payments
├── services/                     # Food assistant orchestration, PuLP diet solver, email
└── alembic/                      # Async PostgreSQL + pgvector migrations
embeddings/                       # TACO dataset cleaning, embedding & DB loader scripts
tests/                            # Pytest timezone fixtures & WhatsApp API test harness
```

---

## Local Setup

1. Copy the environment template and fill in your keys:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL (`pgvector`) and the FastAPI server with Docker Compose:
   ```bash
   docker compose up --build
   ```
3. Run database migrations:
   ```bash
   cd app && alembic upgrade head
   ```
4. *(Optional)* Load the TACO food embeddings into `pgvector`:
   ```bash
   DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres \
     python embeddings/scripts/load_food_db.py embeddings/processed/taco_clean_embedded.csv
   ```
5. Run tests:
   ```bash
   pytest tests/test_timezone_utils.py
   ```

---

## Credits

Co-built with a friend and co-builder who partnered on the product, frontend web dashboard, and initial infrastructure while we operated the service together in 2024–2025.
