# Lodestar: the server runbook

Every change below needs the live database, a server, or hosting (Vercel). Nothing here has been run
against the production server; everything was tried on the local stack only, except the demo and its
monitor on the private server (the user's own step, decision H). Do the steps in order, in a maintenance
window: the frontend and the backend services change together.

For the full step-by-step (secrets, files, proxy, rollback), see `kid2-spot/docs/server-hardening.md`.
This runbook only orders the pieces and adds the items that document does not cover.

## 1. Service tokens, closed ports, Elasticsearch login

- What: every service but `/health` now checks a signed service token (`SERVICE_TOKEN_SECRET`); every
  port binds to `127.0.0.1` behind a reverse proxy; Elasticsearch runs with security on
  (`ELASTIC_PASSWORD` / the tag search's `SEARCH_ENGINE_PASSWORD`). Steps and secrets:
  `kid2-spot/docs/server-hardening.md`.
- Do not carry over `AUTH_ENABLED=false` or `SERVICE_AUTH=off` from an older env file onto the new one;
  `grep -E 'AUTH_ENABLED|SERVICE_AUTH' env/*.env` must print nothing or only `true`/`on`.
- Check: every route but `/health` of each service answers 401 without a token and not 401 with one;
  Elasticsearch's `_cluster/health` answers 401 without its password and 200 with it; from outside the
  server, a port scan of the services' ports (as in the server's `.env`) shows them closed or filtered.
- Rollback: old `.env` back, `SERVICE_AUTH=off` everywhere, restart; fix the cause the same day
  (server-hardening.md, "Rolling back").

## 2. Tag search reindex (one tag list, 9,318 rows)

- What: the tag search's `datasets/SPOT_OSM-tag-bundles.csv` is now the single master (833 to 9,318
  rows after the new bundle list). The first reindex by the new script builds a versioned index and
  swaps the alias `manual_mapping_v5` onto it in one atomic step (the old concrete index is deleted in
  that step).
- Check: `/health` is 200 with the new row count; a few known names resolve to the expected bundle.
- Rollback: none once the old index is deleted by the swap. To go back to the old script, the alias
  must be removed first, then the old index rebuilt from scratch.

## 3. Query API names index (`sql/speed.sql`)

- What: `sql/speed.sql` builds `spot_name_text` (a trigram index) and the other speed indexes; about
  51 s on 5 million rows here. Needed again on production because the names index predates the current
  tag list and matching (team row "Names in any script", session 30).
- Check: the loader's stamp in `spot_loader` matches the current file (`spot_loader.loader_version`);
  a names search ("starts with", `alt_name`) returns without a full scan.
- Caution: the one-time `REINDEX` inside `speed.sql` locks searches for about 2 minutes on data the size
  of `osm_full` (5 million rows): run it in the maintenance window, not during traffic.
- Rollback: `NAME_MATCH=auto` falls back to reading the key `name` alone without the index.

## 4. Query API opening-hours function (`sql/opening_hours.sql`)

- What: `spot_open_at` (used for "open now" / "open Sunday 14:30") is normally installed by the query
  API itself (`OPENING_HOURS=auto`), but production's database role is read-only, so it cannot create
  the function.
- Who: the DBA runs `psql -f sql/opening_hours.sql` once, directly on the production database.
- Check: until it is run, such a search answers 400 `openingHoursUnavailable` naming the file; after
  the run, the same search succeeds.
- Rollback: none needed; dropping the function just returns the service to the 400 above.

## 5. NLP `createdAt` backfill and disk limits

- What: `app/backfill_created_at.py [--apply]` fills `createdAt` from `timestamp` on NLP request records
  written before the field existed, so `NLP_RECORD_TTL_DAYS` and the disk limit (`LOG_DISK_LIMIT`,
  pruned at most every `LOG_PRUNE_INTERVAL_SECONDS`) can find and age them. Session 23's disk limits
  apply the same way to the frontend's `requests`, `errors`, `sessions`, `feedback`, `consents`,
  `signin_attempts`.
- Check: run the script first without `--apply` (it only counts and prints one JSON object), confirm
  the count looks right, then run it with `--apply`; it only touches records that have no `createdAt`,
  so it is safe to run again.
- Rollback: none needed (the script never deletes data); `LOG_DISK_LIMIT` unset returns to no cap.

## 6. Frontend environment settings (Vercel)

Set or confirm these on production's hosting settings (names exactly as the code reads them):

- `REQUEST_LOG` — the code's default is `consent` (text kept only for users who agreed); the
  `.env.example` sets `meta` (never text); `full` keeps text for everyone (local stack only), `off` writes
  nothing. Set it explicitly, as the team decides.
- `SESSION_TTL_DAYS` — share-link expiry, 30 by default, `keep` for no expiry.
- `EMAIL_ALLOWED_DOMAINS` — who may sign in; `*` by default (every address). The pilot's list is the
  team's to set.
- `SIGN_IN_LIMIT` — tries per account per 15 minutes, default 10.
- `GEOCODER` — set to `nominatim` so "show me X" and pin-drop go through Nominatim via the app's own
  server (`NOMINATIM_API`) instead of needing a MapTiler key.
- Matomo (analytics consent) is reset to off for everyone at this deploy; each user switches it on again
  themselves (FE3) — this is expected, not a fault.
- Any setting whose junk value is a 500 per cold start rather than a refused deploy on Vercel
  (`UPSTREAM_TIMEOUT_MS`, `TAG_SEARCH_TIMEOUT_MS`, the `*_TTL_DAYS` settings, `LOG_DISK_LIMIT`): check the
  values are well-formed numbers/sizes before deploying, since Vercel will not catch a bad one at build
  time.
- Check: `/api/health?deep=1` is 200 after deploy; a sign-in and a search succeed; the demo/test accounts
  still work within `EMAIL_ALLOWED_DOMAINS`.
- Rollback: redeploy the previous environment values (Vercel keeps the deployment history).

## 7. `PROMPT_FILE` must not point under the old mount

- What: production's server `.env` must not set `PROMPT_FILE` to a path under the old `./volumes/data`
  mount (found in the M3 review). The NLP finds its prompt without `PROMPT_FILE` now (NLP19); if it is
  still set, point it at the new location or unset it.
- Check: the NLP's `/health` shows `prompt.file` and `prompt.sha256`; confirm the path is not under
  `./volumes/data`.
- Rollback: unset `PROMPT_FILE` to fall back to the built-in default.

## 8. Analytics app deploy

- What: the analytics app's XLSX export has been broken since 16 September 2026 (long outlines); the fix
  is already on its `lodestar` branch (kid2-spot-analytics). The export stays broken in production until
  that branch is deployed.
- Check: after deploy, export a report with a long outline and confirm it opens without error.
- Rollback: redeploy the previous analytics build if the new one misbehaves; the frontend and the
  database are unaffected either way (analytics only reads).

## 9. Monitor on the VM (decision G, the user's own step)

- What: `./bench monitor` watches the live services and runs an hourly canary; the setup guide is in
  `kid2-spot-benchmark` (README, "The monitor"). This is deployed by the user, not by a push from the
  team's repositories.
- Mint the token: `SERVICE_TOKEN_SECRET=<secret> python3 app/service_auth.py mint --sub monitor --scope
  monitor --days 90` (read-only scope `monitor`). Renew before it expires — every 90 days.
- Cost: the canary as configured (hourly, both paths) runs about USD 17.7 a month; `MONITOR_CANARY_INTERVAL`
  can widen the interval to cut this.
- Alert target: an alert channel (webhook or email) needs to be given before alerts turn on
  (`MONITOR_ALERT_WEBHOOK`); until then alerts stay off.
- Check: the dashboard (behind its own Basic Auth) shows every service green and the canary passing;
  stopping one service on purpose turns it red and fires one alert once a target is set.
- Rollback: stop the monitor's container; it only reads, so nothing else is affected.

## 10. `RELATION_MEMBERS` stays `both`

- What: no change needed. Production's query API should keep `RELATION_MEMBERS=both` (today's default
  and behaviour): switching to `relation` needs an index on `planet_members.relation_id` that production
  does not have yet, and only our own loader fills `planet_members` at all.
- Check: confirm the setting is unset or `both` after any env file refresh.
- Rollback: not applicable — this is the step to not take yet.
