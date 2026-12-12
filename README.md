# PHP Modernization Analyzer

An MVP for analysing a PHP directory or Bitbucket repository for PHP 5.6 to PHP 8.x and MySQL 8.4 upgrade work. It records projects and scans, identifies high-confidence legacy patterns, groups findings by workflow, and presents an actionable report.

## Award submission evidence

- Agent operating instructions: [`AGENTS.md`](AGENTS.md)
- Delivery stages and model record: [`CODEX_EVIDENCE_PACK.md`](CODEX_EVIDENCE_PACK.md)
- Continuous verification: [GitHub Actions workflow](.github/workflows/verify.yml)
- Runnable release: follow [Run locally](#run-locally), then use `http://localhost:5173`.

## Included

- React dashboard for registering projects, launching scans, filtering findings, and reviewing workflow impact.
- FastAPI + PostgreSQL API with persisted projects, scans, findings, workflows, and refactor proposals.
- Safe local-directory scanner for PHP, SQL, Composer, and test configuration.
- Optional Bitbucket clone input. Private repository credentials are intentionally not stored; use a local checkout or a short-lived runtime credential in a production deployment.
- Detection for `mysql_*`, PHP 8 upgrade blockers, unsafe SQL interpolation, and selected MySQL 8.4 risks.
- PDF export for stakeholder review and an Excel tracker with filterable findings, refactor proposals, workflows, and editable ownership/status fields.

## Exports

Open a completed scan and use **Download PDF** for a shareable review report or **Export Excel tracker** for remediation tracking. The Excel workbook contains `Overview`, `Findings`, `Workflows`, and `Refactor plan` tabs. The `Findings` tab reserves `Owner`, `Status`, `Target date`, and `Notes` columns for delivery tracking.

## Operations and safe corrections

- Scans are queued in PostgreSQL and processed by the `worker` service, so work continues independently of API requests.
- Project creation, scan lifecycle events, exports, and correction bundles are stored in the audit log. Credential values and source text are never written to it.
- A Bitbucket token supplied at project creation is encrypted before storage. Set a unique `ENCRYPTION_KEY` in production; the Compose key is only for local development.
- Use **Create correction bundle** after a scan to write high-confidence syntax fixes to `safe-corrections/` and a `HUMAN_REVIEW.md` file for all behavior-sensitive findings.

## Extended PHP compatibility analysis

The worker now runs built-in PHP 7/8 upgrade checks and detects repository-local PHPStan or PHPCompatibility/PHPCS installations. When `vendor/bin/phpstan` or `vendor/bin/phpcs` exists, its diagnostics are captured as normal findings alongside the built-in analysis. Scans keep the repository read-only.

## Run locally

```powershell
docker compose up --build
```

Open `http://localhost:5173`. The API docs are at `http://localhost:8000/docs`.

To scan a local project when using Docker, enter a path that is available to the API container (for example `/workspace/sample-legacy-app`). The compose file mounts this repository as `/workspace`.

## Design notes

The MVP stores only metadata and scan outputs. It does not upload source files to an external service and defaults to read-only scans. Findings are evidence-linked by source path and line number. The scanner is intentionally conservative: it flags patterns for review instead of auto-changing source code.

## Next hardening steps

1. Run a PHP AST parser and PHPStan/Psalm compatibility rules instead of relying solely on pattern rules.
2. Add queue-backed scan workers, repository sandboxing, repository size limits, and signed Bitbucket OAuth flows.
3. Generate and run PHPUnit characterization tests in isolated containers.
4. Add user accounts, encrypted credential storage, RBAC, audit logs, and CI/SARIF export.

