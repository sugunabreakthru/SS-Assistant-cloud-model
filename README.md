# Sakthi Sugars AI Assistant

An intelligent, conversational Business Intelligence (BI) assistant built for **Sakthi Sugars Limited**. It allows plant managers, field officers, and executives to query live Cane Management System (CMS) and factory crushing databases using natural language in English and Tamil (via voice or text), generating accurate SQL queries, verified numerical calculations, interactive data tables, and synchronized visual analytics.

---

## Architecture Overview

```mermaid
flowchart TD
    User([User: Web Chat / Voice]) --> UI[React 19 + Vite Frontend]
    UI -->|REST / Voice Audio| API[FastAPI Backend :8000]
    
    subgraph Voice Pipeline
        API --> Whisper[Groq Whisper-large-v3]
        Whisper --> VoiceGate[Deterministic Transcript Gate]
        VoiceGate --> S1[Hugging Face S1-mini Domain Normalizer]
    end

    subgraph Intelligence & SQL Engine
        S1 --> Orch[AI Orchestrator]
        API --> Orch
        Orch --> Gate[Deterministic Query Governance / Recheck]
        Gate -->|Supported and available| QuUnd[Question Understanding & Context Resolver]
        Gate -->|Out of scope / unavailable| Direct[Controlled Response]
        QuUnd --> FilterSvc[Dynamic Filter Resolution Service]
        FilterSvc --> SchemaSvc[Live Schema Discovery & Scoring]
        SchemaSvc --> SQLGen[Qwen3 / Groq SQL Generator]
        SQLGen --> SQLVal[Strict Read-Only SQL Validator]
        SQLVal --> SQLExec[SQL Server Executor]
        SQLExec --> Ground[Deterministic Result Grounding]
    end

    subgraph Database Layer
        SQLExec -->|ODBC Driver 17| MSSQL[(MS SQL Server: MIS_AI\n172.16.10.30:1435)]
        Orch -->|Audit & State| PG[(PostgreSQL: ssl_mis_ai\nPort 8012)]
    end

    subgraph Response Assembly
        SQLExec --> AnsGen[Answer Generator + Exact Math Engine]
        SQLExec --> ChartSel[Apache ECharts Selector]
        AnsGen --> UI
        ChartSel --> UI
    end
```

For the detailed cane harvest calculations, see
[CANE_HARVEST_REPORT_CALCULATIONS.md](docs/business_logic/CANE_HARVEST_REPORT_CALCULATIONS.md).

---

## Key Features

1. **Natural Language to Single-Table SQL**:
   - Directly converts plain business questions into optimized Microsoft SQL Server queries.
   - **Single-Table Priority**: Uses the direct authoritative table (e.g. `dbo.MIS_CMS_Registration` or `dbo.mis_cms_weighment`) without generating unnecessary joins across unrelated dimensions.
   - Prevents conflating administrative entities (Unit, Division, Section, Village).

2. **Pre-LLM Query Governance**:
   - Normalizes common retrieval verbs and no-verb queries into a canonical business query object.
   - Classifies out-of-domain, unsupported-business, ambiguous, invalid, and no-data requests before Qwen/S1.
   - Checks requested years against cached, database-derived date, financial-year, and season coverage.
   - Logs request IDs, gate decisions, LLM calls/latency, SQL time, and total latency.

3. **Context-Aware Dynamic Filters & Clarification**:
   - Detects ambiguous or high-level questions (e.g., *"Show cane crushing by division"*) and presents database-driven selection pills (All Divisions, Unit 1, Unit 2, Unit 4, or specific operating divisions).
   - Allows follow-up refinement (e.g., *"Now show only Bhavani division"*, *"Compare with 2024 season"*) while preserving existing context.

4. **Strict Read-Only Security Validator**:
   - Enforces `SELECT`-only SQL, approved tables, columns, schemas, and verified relationships.
   - Applies a database query timeout and caps returned rows.

5. **Deterministic Result Grounding**:
   - Answers and table summaries are formatted from returned SQL rows and verified calculations; no answer-generation LLM can add unsupported explanations.
   - Empty results receive a direct no-matching-data response.

6. **Rich Interactive Visualizations & Data Tables**:
   - Dynamically selects the best chart type (Bar, Line, Stacked Bar, Pie/Donut) powered by **Apache ECharts**.
   - Interactive data table component supporting live keyword search, column sorting, pagination, and one-click export to CSV / Excel.

7. **Multilingual Voice Recognition**:
   - Speech-to-text pipeline using Groq Whisper `whisper-large-v3`.
   - Domain-specific entity normalization powered by Hugging Face `superwhisper/s1-mini` only after the transcript passes the deterministic gate.

---

## Cane Management System (CMS) Schema

The system connects to **Microsoft SQL Server (`MIS_AI`)** containing 12 primary tables:

| Table Name | Primary Purpose & Key Columns |
| :--- | :--- |
| `dbo.MIS_CMS_Registration` | **Authoritative Farmer & Plot Registration Table**<br>Contains: `RyotM_UID` (Farmer UID), `PlotM_UID`, `location_cd` (Unit), `division`, `divcd`, `section`, `sectcd`, `village`, `vil_cd`, `taluk`, `Extent` (Acres), `varietyname`, `dateofplantratoon`, `PlantRatoon` ('P'/'R'), `harvester_flag`. |
| `dbo.mis_cms_weighment` | **Factory Weighbridge Cane Crushing & Supply**<br>Contains: `NetWeight` (Tonnes), `wgt_season` (Crushing Season), `WeighmentDate`, `Location_cd`, `division`, `section`, `village`, `ryotno`, `vehicleno`, `vehtype`. |
| `dbo.MIS_CMS_Plotwise_Supply` | **Plot-level Harvest & Crushing Deliveries**<br>Contains: `PlotNo`, `RyotNo`, `Crushed_Qty`, `Supply_Date`, `VarietyCode`. |
| `dbo.MIS_CMS_FARMER_COUNT_DATA1` | **Daily Aggregate Farmer Statistics & Closing Area**<br>Contains: `closing_nos` (Active/Closing Farmers), `closing_extent` (Closing Area), `discontinued_nos`, `rep_date`, `location_cd`. |
| `dbo.MIS_CMS_CRUSHING_REVIEW_DATA1` | **Operational Crushing Review**<br>Contains: Daily/to-date crushing targets, actuals, balance standing crop extent (`Bal_extent`). |
| `dbo.MIS_CMS_Variety_Performance` | **Sugarcane Variety Yield & Quality Records**<br>Contains: Cane variety code, yield per acre, recovery rates, sucrose %. |
| `dbo.MIS_CMS_Loan_Ledger` / `Recovery` | **Farmer Agricultural Input Loans & Subsidy Deductions** |

### Factory Unit Code Hierarchy (`location_cd`)
- **Unit 1 (`'SNR'`)**: Sakthinagar Branch (Appakudal, Erode District, TN)
- **Unit 2 (`'SGA'`)**: Sivaganga Branch (Padamathur, Sivaganga District, TN)
- **Unit 4 (`'MOD'`)**: Modakurichi Branch (Modakurichi, Erode District, TN)

---

## Project Structure

```text
sakthi-sugars-ai-assistant/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── application.py            # FastAPI app and route composition
│   │   │   └── schemas.py                # API request models
│   │   ├── database/
│   │   │   └── connections.py            # SQLAlchemy connection factories
│   │   └── schema/
│   │       ├── live_schema.json          # Offline schema snapshot
│   │       ├── schema_service.py         # Live schema discovery and scoring
│   │       └── excel_metadata_service.py # Excel-backed schema metadata
│   ├── main.py                           # Compatibility FastAPI entry point
│   ├── database.py                       # Compatibility database exports
│   ├── business/
│   │   ├── filter_service.py              # Dynamic business filter resolver & options
│   │   └── knowledge.py                   # Domain routing rules & business glossary
│   ├── history/
│   │   ├── chat_history.py                # PostgreSQL chat history persistence
│   │   └── conversation_state.py          # Multi-turn state manager
│   ├── llm/
│   │   ├── qwen_service.py                # Groq-compatible chat completions client
│   │   ├── request_metrics.py              # Per-request LLM call and latency tracking
│   │   ├── s1_service.py                  # Hugging Face S1 voice normalizer
│   │   └── whisper_service.py             # Audio transcription service
│   ├── orchestrator/
│   │   ├── orchestrator.py                # Central query pipeline & diagnostics
│   │   ├── query_governance.py             # Normalization, scope, intent, pre-LLM routing
│   │   └── question_understanding.py      # Intent classifier & context rewriter
│   ├── services/
│   │   └── data_availability.py            # Cached database-derived coverage lookup
│   ├── schema/
│   │   ├── schema_service.py              # Compatibility schema exports
│   │   └── excel_metadata_service.py      # Compatibility metadata exports
│   ├── sql/
│   │   ├── answer_generator.py            # Deterministic, row-grounded answer formatter
│   │   ├── executor.py                    # Timed, row-capped SQL Server query executor
│   │   └── generator.py                   # Single-table SQL generation prompt engine
│   ├── validation/
│   │   └── sql_validator.py               # Read-only AST security validator
│   ├── visualization/
│   │   └── chart_selector.py              # ECharts configuration generator
│   ├── test files/
│   │   ├── test_dynamic_business_filters.py   # 12-scenario filter test suite
│   │   ├── test_query_governance.py           # Pre-LLM governance and SQL safety tests
│   │   ├── test_regression_all.py             # Comprehensive system regression suite
│   │   └── test_historical_recovery_rate.py   # Recovery rate domain tests
│   └── .env                               # Environment variables & credentials
│
└── frontend/
    ├── src/
    │   ├── components/                    # Chat, Chart, Table, and Voice components
    │   ├── App.jsx                        # Main React application
    │   └── main.jsx                       # Application entry point
    ├── package.json                       # Node dependencies
    └── vite.config.js                     # Vite build configuration
```

The backend restructuring is in progress: migrated implementations live under
`backend/app/`, while existing top-level packages remain available for
compatibility. See [the migration report](docs/migration_report.md) for status.

---

## Getting Started

### 1. Prerequisites
- **Python**: Version 3.11+
- **Node.js**: Version 18+ and `npm`
- **ODBC Driver**: [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) installed on the host machine.
- Network access to the Sakthi Sugars internal office network (or corporate VPN) for `172.16.10.30:1435`.

### 2. Backend Setup

1. Open a terminal in `backend`:
   ```powershell
   cd backend
   ```
2. Activate the virtual environment:
   ```powershell
   .venv\Scripts\activate
   ```
3. Configure the `.env` file with your credentials:
   ```env
   # Microsoft SQL Server (Read-only Cane Management System)
   DB_SERVER=172.16.10.30
   DB_PORT=1435
   DB_DATABASE=MIS_AI
   DB_DRIVER=ODBC Driver 17 for SQL Server
   DB_TRUSTED_CONNECTION=no
   DB_USER=your_db_username
   DB_PASSWORD=your_db_password

   # Groq LLM API (OPENROUTER_* variable names are retained for compatibility)
   OPENROUTER_API_KEY=gsk_your_groq_api_key
   OPENROUTER_BASE_URL=https://api.groq.com/openai/v1
   OPENROUTER_MODEL=qwen/qwen3.8-27b
   OPENROUTER_MAX_TOKENS=3000

   # PostgreSQL Chat History
   POSTGRES_HOST=localhost
   POSTGRES_PORT=8012
   POSTGRES_DB=ssl_mis_ai
   POSTGRES_USER=ssl_app
   POSTGRES_PASSWORD=your_pg_password
   POSTGRES_SCHEMA=ssl_ai2
   ```
4. Start the FastAPI backend server:
   ```powershell
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```
   The backend API will be available at `http://localhost:8000`. Swagger documentation is at `http://localhost:8000/docs`.

### 3. Frontend Setup

1. Open a new terminal in `frontend`:
   ```powershell
   cd frontend
   ```
2. Install dependencies:
   ```powershell
   npm install
   ```
3. Start the development server:
   ```powershell
   npm run dev
   ```
   The application will be accessible at `http://localhost:5173`.

---

## API Endpoints Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check reporting service status and active LLM model. |
| `GET` | `/api/db/health` | Verifies connectivity to Microsoft SQL Server and PostgreSQL. |
| `POST` | `/api/chat` | Main conversational BI endpoint (handles question understanding, SQL generation, execution, mathematical summarization, and ECharts generation). |
| `GET` | `/api/filters/divisions` | Returns database-verified operating divisions grouped by factory unit. |
| `GET` | `/api/filters/seasons` | Returns available sugarcane crushing seasons. |
| `GET` | `/api/filters/financial-years` | Returns available financial years. |
| `POST` | `/api/sql/validate` | Validates a SQL statement against read-only security rules. |
| `POST` | `/api/voice/transcribe` | Transcribes audio bytes to text via Groq Whisper. |
| `POST` | `/api/voice/normalize` | Normalizes transcribed voice text into domain terminology via S1. |

---

## Running Test Suites

Run the automated test suites using the backend virtual environment:

- **Dynamic Business Filters (12 Scenarios)**:
  ```powershell
  .venv\Scripts\python.exe "test files\test_dynamic_business_filters.py"
  ```
- **Historical Recovery Rate Domain Tests**:
  ```powershell
  .venv\Scripts\python.exe "test files\test_historical_recovery_rate.py"
  ```
- **End-to-End Regression Suite**:
  ```powershell
  .venv\Scripts\python.exe "test files\test_regression_all.py"
  ```

---

## License & Confidentiality

Internal software property of **Sakthi Sugars Limited**. All rights reserved. Contains proprietary agricultural business logic, database schemas, and factory reporting structures.

