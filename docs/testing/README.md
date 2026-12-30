# Session CRUD simulation and API verification

**SOURCE FACT** — The exercise uses simulated data only. The [PDF report](reports/Session-CRUD-and-API-Testing.pdf) covers the 25 December 2026 Postman run and the separate 26 December browser checks on implementation `e05b06f`. Download [the Postman HTML](reports/results.html) and open it in a browser for individual assertions. The [JSON results](reports/results.json) and [database evidence](reports/persistence.json) are also available.

See the [30 December regression report](reports/e2e-2026-12-30.md) for the follow-up checks.

## Run the dashboard demonstration

1. With the [backend](../../backend/README.md) and both databases running, start the [dashboard](../../frontend/README.md) and sign in as ADMIN.
2. Select **CRUD simulation** in the sidebar. Keep seed 42 to reproduce the sample. The seed controls simulated values. The server assigns a unique demo ID on every creation.
3. For an automatic run, confirm deletion of this demo session and select **Run CRUD simulation**. For a manual run, use **Next step** for each action and confirm before Delete.
4. Compare the original and updated notes. Look for HTTP 201, 200, 200, 200, 204 and finally 404. That last read verifies deletion. Select **New simulation** to start again.

If a step fails, check the error and database health before retrying. Reopen the page in the same tab to resume an interrupted session. Do not use the dataset reset to clean up one session. Operators can read sessions but cannot run the demo. See the [session contract](../api/API_CONTRACT.md#session-crud-simulation) for validation and linked-record safeguards.

## Repeat the integration test

Use PowerShell at the repository root with Docker Desktop running Linux containers, free loopback port 18080, and the [Postman CLI](https://learning.postman.com/docs/postman-cli/postman-cli-installation/) on PATH. The verified CLI version was 1.104.0. The first run may download images and build the backend.

```powershell
.\scripts\run_api_tests.ps1
```

To reuse a compatible project image as in the recorded run, specify `-BackendImage ph-dbms-backend:latest`. To use a portable CLI, supply `-Postman` with its executable path. The runner mounts the current backend and simulator code read-only.

The script starts a uniquely named [Compose project](../../docker-compose.test.yml) with temporary MySQL and MongoDB storage. It stages the create-only portion of the baseline SQL and adapts the MongoDB shell binding in temporary copies. It generates disposable credentials, checks both database connections, and runs the [collection](../../postman/PH-DBMS.postman_collection.json) with the [environment template](../../postman/PH-DBMS.postman_environment.json). The template intentionally contains no passwords. Keep the collection on the isolated target. It creates a dataset and updates a simulated event.

The script prints a unique ignored `tmp/run-*` directory and tears down its own stack on exit. Inspect the exit code and the three output files. Retain only reviewed, sanitized evidence. The test leaves cloud reporting and Gemini disabled.

## Test plan and acceptance criteria

| Cases | Evidence required |
| --- | --- |
| 01–09 | Both database checks succeed, valid logins return the right roles, and invalid or unauthorized requests fail. |
| 10–14 | The empty stack rejects an unconfirmed reset and persists the small seed-42 dataset. |
| 15–23 | Read back both versions of the same session, reject unsafe deletes, then verify deletion and original counts. |
| 24–30 | Reject invalid writes, operator writes and attempts to change a seeded session. |
| 31–40 | Read related records from both stores, resolve a simulated event and inspect the registries. |
| 41–48 | Check analytics, Gemini approval denial, audit history, logout and token revocation. |

The recorded run completed 48 requests and passed 105 assertions with zero failures or skips. The [persistence check](../../scripts/check_persistence.py) independently compared stored identifiers and provenance against regenerated fixtures. Expected denials are successful checks. The run does not measure concurrent load or exercise a live Gemini response.
