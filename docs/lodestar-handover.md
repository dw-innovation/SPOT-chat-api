# Lodestar: handover per repository

All branches are called `lodestar`, have no upstream set, and nothing in them has been pushed. Commit
counts below are "ahead of" the branch's own base, read with read-only git commands
(`git rev-list --count <base>..HEAD`) on 29 Nov 2026.

## Spot-Chatbot (this repository)

- Changed: the chat API's own safety checks and guard, fail-fast timeouts and disk limits, the one-shot
  and chat benchmarking glue, the privacy and governance drafts, and the full set of measurements that
  back this plan.
- Ahead of `origin/main`: 175 commits with session 38's (16 of them from the bundle plan). First `c3febbd`; last code commit `59b448c` (the umbrella's `apis/chatapi` pointer).
- Tests: `uv run --no-project --python 3.13 --with pytest --with httpx --with-requirements
  requirements.txt --with-requirements requirements-api.txt python -m pytest -q -p no:cacheprovider`.
- Team decides: SG-M3 (the guard may block in production), the governance drafts of decision P (provider
  and processor agreements, DPIA, minimum age, owner, the DPO's views), and whether a stronger model is
  worth the cost (the model comparison of session 37).

## kid2-spot (the umbrella)

- Changed: the deployment compose (service tokens, closed ports, Elasticsearch security), the submodule
  pointers, and the server-side runbook (`docs/server-hardening.md`).
- Ahead of `origin/main`: 48 commits (with session 38's merge of the 28 Nov submodule sync and the pointer commit). First `428e479`, last `f4dea32`.
- Tests: `e2e/tests` (pytest, run from the worktree root; needs the other worktrees as siblings for the
  e2e compose) plus `docker compose config -q` on the deployment compose.
- Team decides: how to roll server hardening into production (server-hardening.md's steps), and whether
  the plan files in `docs/` go along on a push (session 38's push checklist question).

## kid2-spot-central-nlp-api

- Changed: the model's retries and timeouts, fail-fast error codes, request logging and its disk limit,
  the `createdAt` backfill script, service-token checks, and the conversion fixes (cluster keys, YAML
  repair, operators, same-name objects).
- Ahead of `origin/main`: 71 commits. First `92f1a03`, last `0f11275`.
- Tests: `uv run --no-project --python 3.12 --with pytest --with-requirements requirements.txt python -m
  pytest -q -p no:cacheprovider tests`.
- Team decides: NLP24 (how long request records are kept; the TTL stays unset/optional), the agreement's
  wording for stored text (session 21), and self-harm text never being stored (decision Q).

## kid2-spot-datageneration (legacy, decision C)

- Changed: official benchmark fixes and the gold review proposal; otherwise frozen in place since the tag
  list and bundle sheet moved to the tag search (session 23a). The Report proposes archiving it once the
  team agrees.
- Ahead of `origin/main`: 19 commits. First `2cc263e`, last `da89d0f`.
- Tests: `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 uv run --no-project --python 3.11 --with pytest-timeout
  --with 'httpx<0.28' --with-requirements datageneration/requirements.txt python -m pytest -q -p
  no:cacheprovider --continue-on-collection-errors --timeout 120`.
- Team decides: decision C (archive this repository), and RM pkg3 (the two gold rows needing a decision:
  row 113's "at least" distance, row 63's "either A or B").

## kid2-spot-osm-query-api

- Changed: the names index (`sql/speed.sql`), the opening-hours function, service-token checks, fail-fast
  database error codes, `RELATION_MEMBERS`, and a long list of query correctness fixes (area caps,
  comparisons, distance parsing, exceptions).
- Ahead of `origin/main`: 60 commits. First `8d897d4`, last `267e37d`.
- Tests: the DB-backed suite (pytest against the local PostGIS; `psycopg2-binary` swapped in on this host):
  `uv run --no-project --python 3.11 --with pytest --with psycopg2-binary==2.9.7 --with-requirements
  <(grep -v '^psycopg2==' requirements.txt) python -m pytest -q`.
- Team decides: CAP-routes/RELATION_MEMBERS (keep `both` or switch to `relation`, and the index and
  contract work that switch would need), and the "1.000 m" / "1,100 km" locale reading (session 11).

## kid2-spot-osm-tag-search-api

- Changed: the one master tag list (932 bundles after the new list, 9,318 index rows), its CI checks, the
  atomic reindex-then-alias-swap, the S1 scoring and no-match threshold, service-token and Elasticsearch
  security.
- Ahead of `origin/main`: 30 commits. First `54ab617`, last `78b54b6`.
- Tests: `uv run --no-project --python 3.11 --with pytest --with-requirements requirements.txt python -m
  pytest -q -p no:cacheprovider tests`.
- Team decides: TagList-chat-props (the new bundle rows' property names), TS1/TS4 (the S1 scoring and the
  no-match threshold), TS2/S2 (the multilingual model), and TS3 (the bundle sheet's home, already settled
  by the user as decision B).

## SPOT-osm2pgsql-docker (the import)

- Changed: the loader's Lua script, `sql/speed.sql` (the copy run after import), a version stamp per
  loader file, and the contract checks (`spotdb.py check`) that another importer would need to pass.
- Ahead of `origin/main`: 11 commits. First `85eac28`, last `4e5b18d`.
- Tests: plain `pytest` (loader tests; 18 passed at M8/M9).
- Team decides: which importer production actually uses, and which tables/views, tag column type,
  geometry columns and indexes production relies on (the open question for the frontend developer's page).

## kid2-spot-frontend (based on `origin/feat/spot-chat-api`, not `main`)

- Changed: the request/error logging and its disk limit, the consent and privacy flow, share-link expiry,
  sign-in limits, fail-fast timeouts, the chat and one-shot UI fixes, and the new frontend-side settings
  (`REQUEST_LOG`, `GEOCODER`, `SESSION_TTL_DAYS`, `EMAIL_ALLOWED_DOMAINS`, `SIGN_IN_LIMIT`).
- Ahead of `origin/feat/spot-chat-api`: 82 commits. First `82caeac`, last `673ab49`. (It also holds the 4 commits of
  `origin/main` that `feat/spot-chat-api` lacked, among them the `next`/React security upgrade: merged in session 20;
  `origin/main..lodestar` is 95 ahead, 0 behind.)
- Tests: typecheck, lint, `pnpm test` (vitest), `next build`, run in the pinned `node:22.21.1` Docker image
  (see session 1's exact `docker run` command for the cache mounts).
- Team decides: FE2 (share links need no sign-in to open), FE9 (the pilot's `EMAIL_ALLOWED_DOMAINS` list),
  FE33/INF38/INF29 (the agreement wording and consent flow), and the agreement to store user text
  (decision I, already settled by the user).

## kid2-spot-analytics

- Changed: the XLSX export fix (broken since 16 Sep 2026), excluding monitor traffic from exports and
  counts, and the disk-limit/README notes (no store of its own beyond what it reads from the frontend's
  database).
- Ahead of `origin/main`: 8 commits. First `a941e7f`, last `0bacb4b`.
- Tests: `pnpm test` (vitest, 20 tests, run in the Node 22 image since the host's Node is too old) and
  `pnpm check`.
- Team decides: how status and analytics are combined on one page (decision O), and whether the
  `/analytics` base path or a separate subdomain is used (the session picked one and wrote why; the team
  can revisit).

## SPOT-osm-editor (session 23a)

- Changed: reads the tag search's master list instead of its own copy, and a login requirement
  (`EDITOR_PASSWORD`) for its pull-request routes.
- Ahead of `origin/main`: 3 commits. First `126c988`, last `de49f3e`.
- Tests: `pnpm test` (vitest, 18-20 tests depending on the commit).
- Team decides: TS7/TagList-editor (how edits to the tag list flow through the editor), and setting
  `EDITOR_PASSWORD` before its routes go live (left open at M8).

## kid2-spot-benchmark (new, local only, no remote)

- Changed: everything — this repository did not exist before Lodestar. It holds the e2e and official
  benchmark harness moved from `kid2-spot` and `kid2-spot-datageneration`, the monitor and dashboard
  (session 23b), the demo deployment and its guide, and every measurement run referenced by this plan.
- All commits (no base to compare against): 214 commits. First `62820f5`, last `f84e640`.
- Tests: `./bench offline` (free, no hub) for everything; `uv run --no-project --python 3.13 --with
  pytest --with jsonschema python -m pytest -q -p no:cacheprovider e2e/tests spotbench/tests` and the
  official benchmark's own suite (`HF_HUB_OFFLINE=1 uv run --no-project --python 3.11 --with
  pytest==8.0.0 --with-requirements benchmarking/requirements.txt python -m pytest -q -p
  no:cacheprovider ...`); `./bench quick`/`./bench full` for hub-backed measurement runs.
- Team decides: creating this repository on GitHub (the user's word — it has no remote until then), and
  the monitor's deployment on the VM (decision G, the user's own step, including the alert target and the
  90-day token renewal).
