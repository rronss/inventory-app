# Runbook

What to do when Crate misbehaves. Crate is a stock system designed for a company where 50 to 100 people use it each
day, so the first goal is always to get it answering again, and the second is to find out why.

## What runs where

```
Internet -> Cloudflare DNS (DNS only) -> EC2: Caddy -> frontend (nginx) -> backend (FastAPI) -> RDS PostgreSQL (private)
                                                                                     \-> S3 (private): picture files
```

One server and one database, in `us-east-1`. There is no standby (RDS multi-AZ is off), so a server or database
failure means downtime until it is replaced. Everything is rebuilt from code: Terraform makes the resources and
Ansible puts the app on the server ([infrastructure/README.md](../infrastructure/README.md)).

## Is it up?

| Check | Healthy |
|---|---|
| `curl -s https://app.ronshitrit.com/api/auth/config` | JSON such as `{"turnstile_site_key":"","allow_signup":true}` (a public page of the backend, so the whole path answers) |
| `curl -s -o /dev/null -w '%{http_code}' https://app.ronshitrit.com/api/items` | `401` (the request went through to the backend, which wants a sign-in) |
| Admin > Operations in the app | Database `ok`, the version you expect, failed sign-ins low |

If these answer and the app is still slow or wrong, look at Admin > Operations first, then the logs below.

## Read the logs

Nobody logs in to the server with SSH: open a shell through Systems Manager (it needs the Session Manager plugin, as
in [infrastructure/README.md](../infrastructure/README.md)).

```bash
id=$(aws ec2 describe-instances --region us-east-1 \
  --filters Name=tag:Project,Values=crate Name=instance-state-name,Values=running \
  --query 'Reservations[0].Instances[0].InstanceId' --output text)
aws ssm start-session --region us-east-1 --target "$id"
```

Then, on the server:

```bash
sudo docker compose -f /opt/crate/compose.yml ps
sudo docker compose -f /opt/crate/compose.yml logs --tail 200 backend   # or frontend, or caddy
```

`backend` is FastAPI, `frontend` is nginx and `caddy` logs every request. Docker keeps the last 30 MB for each
container (`docker-compose.prod.yml`), so old lines are gone.

## The pipeline failed

The `triage` workflow runs when `ci` fails. It posts a diagnosis to Slack (`#demo-repo`): the category, the evidence
from the log and a next step. It only reads; it never fixes or reruns.

| Category in the diagnosis | Usual action |
|---|---|
| Real failure | Read the quoted lines and the commit diff it names. Fix the code or revert the commit. |
| Flaky test | Fix the test (make it deterministic). Rerun only to confirm. |
| Infrastructure | Check the endpoint or runner it names, then rerun the job. |
| Dependency / environment | Fix the pinned version or package name. |
| Needs human review | Open the run and read the log. The agent was not sure. |

Always check the evidence lines against the log before acting. Nothing is deployed unless `ci` passes on `main`.

## Deploy

```bash
infrastructure/deploy.sh
```

The `images` workflow publishes the images only after `ci` passes on `main`. Each commit has its own tag, and
`latest` is the newest. After a deploy, run the three checks above.

## Roll back

Use this when a release is bad and the fix will take longer than putting the old version back.

1. Find the last good commit: the commit hash before the bad one, on GitHub, or the version shown in Admin > Operations
   from before the release.
2. Run:

   ```bash
   infrastructure/rollback.sh <full 40-character commit hash>
   ```

3. Run the three checks in "Is it up?". The version in Admin > Operations must be the one you asked for.

**What it does.** It deploys the images tagged with that commit. If the tag does not exist, the pull fails before any
running container is stopped, so the app stays as it was.

**What it does not do.** It does not touch the database. The app only ever adds columns to the database
(`backend/app/upgrade.py`), so an earlier image can run against the current one. A change that removed or renamed data
would need a restore (below).

## Restore the database

RDS keeps automated backups for 7 days (`db_backup_days`). Restoring makes a **new** database from a point in time; it
does not overwrite the running one. This is a slow, careful job, not a quick fix:

1. In the AWS console, RDS, pick the database, Actions, Restore to point in time. Choose a moment before the damage.
2. Point the app at the new database through Terraform (change the database in code, `terraform plan`, read it,
   then apply) and redeploy.
3. Keep the damaged database until you are sure, then remove it.

## If an account or the server may be compromised

Do these in order. Do not rotate things at random: write down what you saw first.

1. **Look at what happened.** CloudTrail has recent AWS API calls. In the app, Admin > Users > (a person) > Activity
   shows what an account did.
2. **If it is one account, disable it.** Admin > Users > (the person) > Account > Disable account. It is signed out at
   once and cannot sign in until an admin enables it again.
3. **Sign everyone out.** Replace `SECRET_KEY` in Parameter Store (`/crate/SECRET_KEY`) and deploy. Sign-in tokens are
   signed with it, so every session ends at once.
4. **Change the admin password in the app** (Settings), not only in Parameter Store: the stored value only creates the
   first admin. A new password also ends the other sign-ins of that account.
5. **The database password** is managed by RDS in Secrets Manager. It rotates on its own only every 1000 days
   (`infrastructure/terraform/database.tf`), and can be rotated on demand. The server does not read it from there:
   the deploy writes it into the backend's settings file (`backend.env`), so after a rotation the app keeps using
   the old password, which the database refuses, until you run `infrastructure/deploy.sh` again. Rotate, then
   deploy straight away.
6. **Keep the evidence.** Take an EBS snapshot of the server before replacing it. Terraform can recreate it from a clean
   image at any time.

## Contacts and where things live

| What | Where |
|---|---|
| Code and pipeline | github.com/rronss/inventory-app |
| Failure diagnoses | Slack `#demo-repo`, from github.com/rronss/ci-triage-agent |
| Secrets | AWS Parameter Store under `/crate/` and GitHub repository secrets. Never in files. |
| DNS and bot check | Cloudflare |
