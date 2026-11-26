# Project Migration Guide

## Scope and compatibility approach

The existing application already has useful package boundaries. The migration
will move implementation into `backend/app/` and keep thin compatibility
entrypoints at the current backend paths until all existing imports and
launch commands have been verified. This is especially important because the
current backend and its tests import packages such as `orchestrator`,
`knowledge_base`, and `sql` as top-level modules from the `backend` directory.

The pasted target tree contains a placeholder for a more detailed tree rather
than a complete tree. This guide uses the responsibility-specific locations
listed in the request and only creates directories when an implementation is
being migrated into them.

## Initial audit observations

- The project contains 110 backend Python source files and a React/Vite
  frontend with 22 JSX components/pages, JavaScript utilities, styles, and
  static assets. Generated `backend/.venv`, `frontend/node_modules`,
  `frontend/dist`, Python bytecode, and caches are excluded from migration.
- FastAPI bootstrap, service wiring, request models, and route handlers are
  currently combined in `backend/main.py`.
- The existing `backend/orchestrator`, `backend/llm`, `backend/sql`,
  `backend/validation`, `backend/visualization`, `backend/history`,
  `backend/schema`, and `backend/knowledge_base` packages already separate
  responsibilities and should be relocated with behavior preserved rather
  than rewritten.
- Large modules needing a separate, behavior-preserving split review include
  `backend/orchestrator/orchestrator.py`,
  `backend/business/knowledge.py`,
  `backend/business/filter_service.py`,
  `backend/services/analytics_service.py`,
  `backend/services/dashboard_report_service.py`, and
  `frontend/src/App.jsx`.
- `backend/database.py` resolves `.env` relative to its own file. If relocated,
  this path must continue to resolve to `backend/.env`; the `.env` file itself
  must remain untouched.
- Existing backend imports commonly use top-level package names. Preserve
  current entrypoints during migration and update import paths in a
  package-by-package change, validating after each change.
- Existing tests are a mixture of `unittest` cases and executable integration
  scripts. Some integration checks require live database/model services and
  must be distinguished from isolated tests.
- No backend dependency manifest was found in the project root or backend
  directory during the initial inventory. Keep the existing virtual
  environment and frontend dependencies; do not install or replace them as
  part of structural moves.
- The workspace-level verification spreadsheets and export scripts are outside
  the application directory. Preserve them in place unless a later, explicit
  migration moves them into the project.
- `.env` contents were intentionally not inspected. Preserve it as a local,
  ignored configuration file.

## Migration mapping

`Move recursively` means every existing file below that source directory is
accounted for; generated environments, caches, and build output are excluded.
Files are moved only after imports, runtime paths, and tests for their package
are ready. Current compatibility launchers are retained where needed.

| Existing path | Responsibility | Planned target | Action |
|---|---|---|---|
| `backend/main.py` | FastAPI app construction, service wiring, schemas, API routes | `backend/app/api/` (`application.py`, route modules, schemas) | Split by API responsibility; retain `backend/main.py` as the supported launcher |
| `backend/database.py` | SQL Server/PostgreSQL engine setup and environment loading | `backend/app/database/` and `backend/app/core/config.py` | Separate configuration and connection creation; retain compatible exports |
| `backend/business/filter_service.py` | Dynamic domain filters and selection options | `backend/app/business/` and `backend/app/services/` | Separate filter-domain rules from service orchestration after call-site review |
| `backend/business/knowledge.py` | Domain matching, terms, and recovery/supply knowledge | `backend/app/business/` and `backend/app/knowledge_base/` | Split by responsibility without changing any rule or calculation |
| `backend/history/**/*.py` | Conversation persistence and state | `backend/app/history/` and `backend/app/repositories/` | Relocate; preserve legacy imports during transition |
| `backend/llm/**/*.py` | Qwen, S1, Whisper clients and request metrics | `backend/app/llm/` | Relocate as a package; preserve provider configuration |
| `backend/orchestrator/**/*.py` | Query governance, understanding, and AI request orchestration | `backend/app/pipeline/` | Relocate and split pipeline stages only where behavior can be verified |
| `backend/knowledge_base/**/*.py` | Retriever, registry, table metadata, relationships, and business rules | `backend/app/knowledge_base/` | Relocate the full package; preserve all metadata and rule text |
| `backend/schema/**/*.py`, `backend/schema/live_schema.json` | Live/excel schema discovery and schema snapshot | `backend/app/schema/` | Relocate together and update data-file path resolution |
| `backend/services/analytics_service.py` | Executive analytics data and calculations | `backend/app/services/analytics/` and repositories/business modules | Split only after identifying shared SQL/calculation behavior |
| `backend/services/dashboard_report_service.py` | Dashboard, cane review/harvest, and area reporting | `backend/app/services/dashboard/` and repositories/business modules | Split report orchestration from queries while preserving outputs |
| Other `backend/services/**/*.py` | Availability, spelling, and title services | `backend/app/services/` or `backend/app/utilities/` | Relocate according to actual responsibility |
| `backend/sql/**/*.py` | SQL generation, execution, and answer formatting | `backend/app/sql/` and `backend/app/pipeline/` | Relocate; separate prompt ownership from query execution as verified |
| `backend/validation/**/*.py` | Read-only SQL validation | `backend/app/validation/` | Relocate unchanged; retain security tests |
| `backend/visualization/**/*.py` | Chart selection and serialization | `backend/app/visualization/` | Relocate unchanged |
| `backend/verification_recorder.py` | Verification workbook recording | `backend/app/utilities/` or `scripts/verification/` | Inspect call sites and file destinations before moving |
| `backend/cli_chat.py` | Local chat CLI entrypoint | `backend/app/cli.py` | Relocate with a compatibility launcher |
| `backend/test_*.py` | Backend unit, integration, and regression tests | `backend/app/tests/{unit,integration,regression,api,knowledge_base,verification}/` | Preserve every test and group by behavior; retain the ability to discover/run them |
| `backend/scripts/**/*.py` | Diagnostics, inspection, and one-off verification utilities | `scripts/maintenance/`, `scripts/verification/`, `scripts/export/`, or `scripts/migration/` | Classify each script by contents before moving; preserve potentially useful diagnostics |
| `backend/.env`, `backend/.env.example`, `.gitignore` files | Local config template and ignore rules | Keep at current locations | Preserve; never publish or print secret values |
| `frontend/src/App.jsx` | Application state, chat coordination, and view composition | `frontend/src/app/` plus `frontend/src/services/` and hooks | Extract API/state responsibilities incrementally; preserve visuals and behavior |
| `frontend/src/components/ClarificationFilter/**` | Clarification UI | `frontend/src/features/chat/components/` | Relocate and update imports |
| `frontend/src/components/charts/**` | Chart and table presentation | `frontend/src/components/charts/` | Retain unless a verified feature boundary justifies a move |
| `frontend/src/components/{ChatInput,ChatMessage,SuggestionCards}.jsx` | Chat UI | `frontend/src/features/chat/components/` | Relocate and update imports |
| `frontend/src/components/{Header,Sidebar}.jsx` | Shared application layout | `frontend/src/layout/` | Relocate and update imports |
| `frontend/src/components/{AnalyticsView,DashboardView,DashboardCaneHarvestTables,DashboardCaneReviewTables,DashboardReportCharts}.jsx` | Dashboard and analytics UI | `frontend/src/features/dashboard/` | Group by existing report responsibility without redesign |
| `frontend/src/components/{LoginPage,SettingsModal,SakthiLogo}.jsx` | Authentication, settings, and common UI | `frontend/src/pages/` or `frontend/src/components/common/` | Relocate only after confirming imports and shared use |
| `frontend/src/utils/apiConfig.js` | API URL/configuration | `frontend/src/services/api/` | Move API configuration away from generic utilities |
| `frontend/src/utils/{analyticsPdf,dashboardPdf,spellingCorrector,titleGenerator}.js` | Export and reusable text utilities | `frontend/src/services/exports/` and `frontend/src/utils/` | Classify each implementation and update imports |
| `frontend/src/{App.css,index.css}` | Global application styles | `frontend/src/styles/` | Relocate without style edits |
| `frontend/src/main.jsx`, `frontend/index.html`, `frontend/public/**`, `frontend/src/assets/**` | Frontend bootstrap and static assets | Keep in Vite-compatible locations | Preserve Vite entry and asset URLs |
| `frontend/package.json`, lockfile, Vite/lint config | Frontend dependency/build configuration | Keep under `frontend/` | Do not change dependencies unless required by a verified migration issue |
| `README.md`, `CANE_HARVEST_REPORT_CALCULATIONS.md` | Project setup and domain calculation documentation | `README.md`, `docs/business_logic/` | Keep root README; relocate calculation guide and update links after implementation |
| Workspace-level `export_views.py`, verification scripts, and `.xlsx` files | Export/verification artifacts outside the application root | Preserve in place or move to `scripts/` / `docs/verification/` only with path updates | Do not delete or silently move external artifacts |

## Required migration order

1. Keep the current launch and test commands working; add baseline checks.
2. Introduce `backend/app/` packages and move one dependency group at a time.
3. Keep the `.env` location, schema data, and verification outputs compatible.
4. Move tests alongside their subject only after an import-compatible test run.
5. Restructure frontend source directories and update imports without changing
   styles or component behavior.
6. Move scripts and documentation after their relative paths are corrected.
7. Remove compatibility shims only in a separately verified follow-up.

## Safety and verification gates

- Do not move `.env`, `.venv`, `node_modules`, `dist`, generated caches, or
  verification workbooks as part of application source moves.
- Do not consolidate SQL or business calculations based on similar names
  alone; compare their callers, selected columns, filters, and outputs first.
- Keep each migration package runnable from both the backend directory and
  supported Windows/macOS startup workflows.
- Use mocked/unit tests for isolated behavior. Live SQL Server, PostgreSQL,
  and model-service checks are integration tests and must be explicitly
  reported as such.
- Run backend import/API checks and the frontend production build after each
  package group; record unresolved integration requirements rather than
  claiming they passed.
