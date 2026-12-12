# Codex Evidence Pack

This file is the submission-facing record for the PHP Modernization Analyzer. It is deliberately checked into source control so reviewers can compare it with the commit history and CI logs.

## Product and release evidence

| Requirement | Evidence |
| --- | --- |
| Public GitHub repository | Publish this repository and retain its full Git history. The publishing checklist is below. |
| Agent instructions | [`AGENTS.md`](AGENTS.md) defines operating boundaries, safety rules, verification, and release steps. |
| Runnable release | `docker compose up --build`, then open `http://localhost:5173`. API health: `http://localhost:8000/health`. |
| Automated verification | [`.github/workflows/verify.yml`](.github/workflows/verify.yml) runs the backend tests and frontend production build on pushes and pull requests. |
| Product evidence | [`README.md`](README.md) describes supported inputs, scanner behavior, exports, and local operation. |

## Codex delivery stages

| Stage | Work product | Model / actor | Evidence location | Status |
| --- | --- | --- | --- | --- |
| 1. Scope and repository review | Requirements and runnable-stack audit | Codex (GPT-5) | This pack; `README.md`; Compose configuration | Complete |
| 2. Agent governance | Repository-specific instructions and safety boundaries | Codex (GPT-5) | `AGENTS.md` | Complete |
| 3. Release evidence | CI verification and award submission documentation | Codex (GPT-5) | `.github/workflows/verify.yml`; this file | Complete |
| 4. Public release | GitHub visibility, release tag, and optional deployment | Repository owner | GitHub commit/release URL and live URL, once published | Owner action required |

## Verification record

Run these from the repository root for a release candidate. Record the date, commit SHA, environment, and outcome in the GitHub Release notes or a pull-request comment.

```powershell
python -m unittest discover -s backend/tests -v
Set-Location frontend; npm ci; npm run build
Set-Location ..
docker compose up --build
Invoke-RestMethod http://localhost:8000/health
```

Expected health result:

```json
{"status":"ok"}
```

## Publishing checklist

1. Create an empty **public** GitHub repository.
2. Push this repository's full history to it. Do not squash the setup, verification, or release-evidence commits.
3. Enable GitHub Actions and confirm the **Verify** workflow passes.
4. Create a versioned GitHub Release and include the commit SHA, test/build results, and this evidence-pack link in its notes.
5. Add either a deployed URL or the Compose run command to the release notes. If deploying, replace this entry with the exact URL and deployment date.

## Boundaries and provenance

- Codex was used for the repository-review, governance, and evidence-pack stages shown above.
- The pack distinguishes completed local deliverables from GitHub publication and deployment, which require repository-owner authorization.
- Scanner findings remain review inputs; they are not claims that an automated correction is safe to deploy without validation.
