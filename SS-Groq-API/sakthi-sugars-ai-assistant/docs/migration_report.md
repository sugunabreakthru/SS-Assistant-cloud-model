# Migration Report

## Status

**Audit and migration plan created; structural implementation is in progress.**
The API, database connections, and schema services have initial homes under
`backend/app/`; compatibility entrypoints remain in place while the rest of
the application is migrated.

## Original structure

- `backend/main.py` is the compatibility FastAPI entrypoint. The application
  setup and route handlers are now in `backend/app/api/application.py`, while
  request models are in `backend/app/api/schemas.py`.
- The API, database connection, and schema implementations have been moved
  under `backend/app/`; compatibility modules remain at their original paths.
  Other backend capabilities are still separated into top-level
  `business/`, `history/`, `knowledge_base/`, `llm/`, `orchestrator/`,
  `schema/`, `services/`, `sql/`, `validation/`, and `visualization/`
  packages.
- Backend tests and diagnostic scripts are located at the backend root and in
  `backend/scripts/`.
- The frontend is a Vite application with a large `src/App.jsx`, a
  `components/` directory, chart and clarification subdirectories, `utils/`,
  styles, and assets.
- Root documentation includes `README.md`; the cane harvest calculation guide
  has moved to `docs/business_logic/`.

## Initial audit and mapping

The project inventory found 110 backend Python source files and 22 frontend
JSX files, plus frontend JavaScript, CSS, configuration, documentation, and
assets. Generated environments and build/dependency directories are not
included in the migration. The detailed responsibility mapping, target paths,
compatibility plan, and verification gates are in
[`development/migration_guide.md`](development/migration_guide.md).

The migration must account for the existing top-level Python imports used by
application modules and tests. Existing startup paths should remain available
through compatibility launchers until all callers are migrated. Database
configuration currently resolves `.env` relative to `backend/database.py`;
that behavior must be retained if the module moves.

## Changes made

- Added the initial migration guide and path/responsibility mapping.
- Introduced `backend/app/` as the new package namespace; moved the FastAPI
  application module to `app/api/application.py`, extracted its Pydantic
  request models to `app/api/schemas.py`, and retained `main.py` as the
  existing `uvicorn main:app` compatibility entrypoint.
- Moved the database connection implementation to `app/database/connections.py`
  and retained `database.py` as a compatibility export module. The `.env`
  lookup remains anchored to the backend directory.
- Replaced machine-specific Excel metadata and verification workbook paths
  with backend/project-relative paths and the user's home directory, with
  environment overrides. Updated the Excel inspection scripts to consume the
  shared metadata path.
- Replaced machine-specific external workbook paths in the recovery test and
  Excel export utility with configurable cross-platform paths.
- Added focused tests for relative and absolute Excel metadata path resolution.
- No business calculations, SQL, database schemas, or frontend appearance
  have been changed. Remaining backend packages, frontend modules, tests,
  scripts, and documentation still need their planned migration.
- `.env`, `.venv`, `node_modules`, build output, and workspace-level
  verification spreadsheets remain untouched.

## Baseline verification

- Frontend production build: **passed** with the existing Vite setup. Vite
  emitted its existing large-chunk advisory.
- Frontend lint: **not run successfully** because the `oxlint` executable is
  not available in the existing frontend installation.
- Backend pytest collection: **not available** because `pytest` is not
  installed in the existing backend environment.
- Backend unittest discovery: **38 tests ran; 37 passed and 1 import-time
  error**. The failing module is `test_all_dynamic_services.py`; it executes
  live integration checks during import and fails an existing schema-context
  assertion about Excel remarks. The discovery run also executed live,
  read-only database checks and is not an isolated unit-test run.
- No full application migration is claimed. The initial focused path tests
  exposed a missing compatibility export for `_resolve_excel_path`; the
  wrapper was corrected and both focused tests now pass. Imports through new
  and legacy API, database, and schema paths succeeded, the relocated offline
  schema JSON loaded through both schema imports, and the moved Python modules
  compiled.
- Some endpoint tests write to configured verification workbooks through the
  existing recorder. Those workbooks may have been modified during earlier
  test runs; they were not cleaned up or rolled back.
- Moved the cane harvest calculation guide into `docs/business_logic/` and
  updated its source references to remain valid from the new location.

## Files split, merged, archived, or retained

The FastAPI application, request schemas, database connection implementation,
and schema services have been moved into `backend/app/`, with original import
paths retained as compatibility wrappers. The initial mapping proposes
splitting oversized modules only after their call sites and behavior are
verified. No duplicates have been removed; similar-looking report or SQL
implementations are not considered duplicates without evidence.

## Configuration and dependencies

- No dependency manifest changes are planned.
- The current virtual environment and frontend `node_modules` are preserved.
- The local `.env` is intentionally excluded from inspection and remains at
  its existing path.
- No user-specific paths or credentials are added to source or documentation.

## Known issues and outstanding verification

- The supplied architecture text contains a placeholder where the complete
  target directory tree was expected. The migration guide follows the
  responsibility-specific directories stated in that text and avoids
  creating optional empty modules.
- Backend imports, API startup, live database connectivity, PostgreSQL
  persistence, and LLM calls must be rechecked after migration.
- Full regression testing requires a test runner or compatible existing test
  commands; live data/model-dependent tests must be reported separately.
- Cross-platform startup scripts were not present in the initial application
  file inventory and need verification against the actual launch workflows.
