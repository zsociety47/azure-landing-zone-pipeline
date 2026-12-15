# Agent instructions (every tool reads this first)

This repo is the Azure landing zone lab (Jira KAN-40). Zeon decides; each tool does one job.

## Start and stop
- At the start of a session, read `.handoff/HANDOFF.md`. It is kept on the local machine only (the folder is git-ignored).
- Before you stop, update **Now** and add a **Log** entry (newest first): what you did, files changed, commands run, git state, next step. Do not edit another tool's entries.

## Who does what
- **Grok Build** writes bigger new code, one small task per file group, with the limits written in the task file.
- **Claude** reviews, researches, runs checks, makes small fixes and keeps the docs and handoff current.
- **Zeon** holds the commit, the push, every Terraform apply and every Azure change.

## Hard rules
- Do not apply anything to Azure, commit or push without Zeon's yes. Avoid unnecessary Azure costs.
- Never write secrets into any file (including the handoff). The alert email is a sensitive variable.
- Public repo: PR checks never sign in to Azure, never use `pull_request_target`, print only "address: action" for plans and never upload a plan file.
- The apply job needs the `platform-apply` environment, re-plans and stops if its list differs from the plan job's.
- Pin GitHub Actions to the commit hashes in the task file.
- Do not edit `docs/DESIGN.md` without showing Zeon the wording first.

## Checks (run before saying a change is ready)
- `scripts/check.sh` (format, validate with `-backend=false` on both roots, TFLint).
- Do not run `terraform apply`, `az` or `gh` unless Zeon asked.

## Where things are
- Design decisions: `docs/DESIGN.md`. Hard-to-change items: `docs/HARD-TO-CHANGE.md`. Stage 2 steps: `docs/runbook-stage-2.md`.
- Cross-check records (Gemini, DeepSeek): `crosscheck/`.
