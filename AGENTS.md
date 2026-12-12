# AGENTS.md

## Project purpose

PHP Modernization Analyzer identifies PHP 5.6-to-PHP 8.x and MySQL 8.4 upgrade risks, then produces reviewable remediation outputs. Preserve its conservative, evidence-linked approach: scans must be read-only unless a user explicitly requests an approved correction bundle.

## Working agreement

- Keep application changes scoped to `backend/` or `frontend/`; do not modify `vendor/`.
- Do not commit secrets, tokens, scanned customer source, database volumes, generated correction bundles, or local `.env` files.
- Treat Bitbucket credentials as sensitive. Never log, display, or include their plaintext values in tests or documentation.
- Add or update tests for scanner rules and API behavior. Prefer deterministic fixtures over real repositories.
- Run the checks in `README.md` before submitting a change and report any check that could not be run.
- Keep public-facing documentation accurate. Do not claim a hosted URL, production deployment, or a model result that cannot be evidenced.

## Release checklist

1. Run backend tests and the frontend production build.
2. Start the Compose stack and verify `GET /health` returns `{"status":"ok"}`.
3. Update `CODEX_EVIDENCE_PACK.md` with the delivery stage, model/agent, commands run, and result.
4. Commit the release-ready state, create a GitHub release, and attach or link the evidence pack.

## Useful commands

```powershell
python -m unittest discover -s backend/tests -v
docker compose up --build
Invoke-RestMethod http://localhost:8000/health
Set-Location frontend; npm ci; npm run build
```
