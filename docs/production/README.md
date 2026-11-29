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
| `09-live-inventory.jpg`, `10-live-item-stock.jpg` | The signed-in live app: the item list with a low-stock item flagged, and one item after a stock-out of 12 and a stock-in of 30. The three items are demo items added for these screenshots. |
| `11-live-operations.jpg` | Admin > Operations on the live server: database ok, the running release (`2e23b1c`), uptime, and the counts for the last 24 hours. The counts come from the demo activity above. |
