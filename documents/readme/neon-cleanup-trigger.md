# SecureNotes: Weekly Neon JWT Revocation Cleanup

## Purpose

**Source:** [jwtcleanup.ts](../../scripts/neon-trigger/jwtcleanup.ts)

SecureNotes uses short-lived JWT access tokens and stores the `jti` of revoked tokens in PostgreSQL. Once a token has expired, its revocation entry is no longer required because expiration is independently enforced by Flask-JWT-Extended. A weekly scheduled Neon Function removes these obsolete entries without relying on a running Flask container or Windows Task Scheduler.

The Neon PostgreSQL database currently consists of three tables.  The table `public.revoked_tokens` is created by the `init-db` script, ran by a manual docker command on a running container.  The API then connects to Neon and ensures the database is setup correctly. The script takes advantage of the features provided by SQLAcadamy's ORM to create tables based on class definitions written in Python.  It has a primary key and column with a default timestamp.  

![Neon in the Browser!](images/owasp-zap/neon-revoked-tokens.png)

## Preconditions

1. Confirm that the target Neon **project branch** is the branch used by SecureNotes. A local SQLite database is unaffected.
2. Confirm `public.revoked_tokens` includes an `expires_at` column populated with the original JWT expiration (UTC). Do not run the cleanup against the wrong database or before applying the schema migration.
3. Run this read-only check in the Neon SQL Editor:

```sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'revoked_tokens'
ORDER BY ordinal_position;
```

![Neon in the Browser!](images/owasp-zap/postman-neon-table.png)

## Source and dependencies

The companion `jwtcleanup.ts` file contains the scheduled function. Neon injects `DATABASE_URL` into the function environment. The function checks the trigger invocation header, deletes rows whose expiration is at or before `NOW() - interval 'week'`, and logs the number of rows deleted. The operation is idempotent, making trigger retries safe.

In PowerShell, from a directory where you want to keep the Neon function source:

```powershell
npm install -g neon@latest
neon link
npm install @neon/functions hono pg
npm install --save-dev @types/pg
neon functions deploy jwtcleanup --src .\jwtcleanup.ts
```

**Note:** `neon link` authenticates via a browser, resolves the project and branch, and may pull environment variables into a local .env file. Keep that file out of Git. `neon functions deploy` requires a function-supported Neon region. Check deployment status before creating the trigger.

## Weekly schedule

In the Neon Console, choose **Functions → jwtcleanup → ⋮ → Manage Triggers → Create trigger → Schedule**.

| Setting | Value |
| --- | --- |
| Trigger name | `weekly-jwt-cleanup` |
| Function | `jwtcleanup` |
| Function path | `/` |
| Cron (UTC) | `0 9 * * 1` |
| Frequency | Mondays at 09:00 UTC |

The equivalent Neon CLI command is:

```powershell
neon triggers create --function-slug jwtcleanup --name weekly-jwt-cleanup --cron '0 9 * * 1'
```

If using the Neon API, create with `POST /api/v2/projects/{project_id}/branches/{branch_id}/triggers` and this body:

```json
{
  "type": "schedule",
  "function_slug": "jwtcleanup",
  "name": "weekly-jwt-cleanup",
  "schedule": { "cron": "0 9 * * 1" },
  "function_path": "/",
  "enabled": true
}
```

The information returned should be similar to: 

```text
Trigger ID     trigger-9a75268b-0727-4c60-a6dd-559cde21bae6
Name           weekly-jwt-cleanup
Type           schedule
Function Slug  jwtcleanup
Function Path  /
Schedule       0 9 * * 1
Enabled        true
Inherited      false
Next Run At    2026-12-07T09:00:00.000000Z
```


## Verification

- In the Console, verify the function has deployed successfully and that the trigger has an expected `next_run_at`.
- Inspect the target branch's `revoked_tokens` table count before and after a scheduled run.
- After its first scheduled run, inspect Neon Function logs:

```powershell
neon logs query --source function --service-name neon-function/jwtcleanup
```

Expected log field: `event: jwt_revocation_cleanup`, with `scheduled_at` and a deletion count. A `deleted: 0` run is successful if there were no expired rows.

## Security and limitations

- This does **not** revoke JWTs; the Flask `/logout` endpoint and blocklist check still enforce revocation. This job only deletes records for **already-expired** JWTs.
- Deletion must target the exact Neon branch where revocation records are stored. A disposable local SQLite DAST database is separate.
- The cleanup function's POST handler does not use user JWT authentication. Instead, it verifies Neon's reserved trigger invocation header, following Neon guidance. The function's public URL is not intended for manual deletion requests.
- Weekly cleanup allows at most approximately seven days of expired entries to accumulate. 
- Verify that `expires_at` values correspond to the token's actual `exp` claim and that database timestamps are interpreted consistently in UTC.

## References

- https://neon.com/docs/compute/functions/triggers/schedule
- https://neon.com/docs/compute/functions/get-started
- https://neon.com/docs/compute/functions/deploy
- https://docs.sqlalchemy.org/en/20/core/pooling.html
