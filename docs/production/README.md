# Production screenshots

Taken on 2026-11-29, after a deployment to AWS (Terraform and Ansible) with the domain at Cloudflare.

| File | What it shows |
|---|---|
| `01-live-app.jpg` | The live app at https://app.ronshitrit.com, served over HTTPS. |
| `02-live-checks.png` | The runbook's "Is it up?" checks against the live app: the backend answers, sign-in is required, the Operations endpoint is for admins only, and the certificate. |
| `03-pipeline-green-release.jpg` | The pipeline for the release: `ci` passed, `images` published the image, `triage` correctly skipped (it only runs on failure). |
| `04-pipeline-planted-failures.jpg` | Four changes with one planted problem each, which failed the pipeline (2026-11-26). |
| `05-triage-diagnosis-1.jpg`, `06-triage-diagnosis-2.jpg` | The agent's four diagnoses in Slack for those failures: two by rules, two by the model using the commit diff. |
| `07-rollback-drill.png` | A rollback on the live server. The earlier release has no Operations page, so `/api/ops` goes from 401 to 404 after rolling back, and to 401 again after rolling forward. |
| `08-runbook.jpg` | The runbook, [docs/runbook.md](../runbook.md). |
| `09-local-inventory.jpg`, `10-local-operations.jpg` | The signed-in app and the admin Operations page. **Taken on a local run of the same release (commit `d7fc96e`) with test data**, not on the live server: signing in to the live admin account is done by its owner. The counts are from test activity. |
