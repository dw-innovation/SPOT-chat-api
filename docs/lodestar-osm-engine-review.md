# Fixes in your three areas, for the review on Tuesday 1 Dec 2026

All the fixes below are on local branches called `lodestar`, in separate working copies next to the usual
checkouts of `kid2-spot-frontend`, `kid2-spot-osm-query-api` and `SPOT-osm2pgsql-docker`. Nothing has been
pushed to GitHub and nothing on these branches has touched any server. The frontend's `lodestar` branch is
built on `feat/spot-chat-api`, not on `main`, because that is where the chat feature lived; it has since taken in
all of `main` (your commits of 27 Nov included), so it is 0 commits behind both. Each line below: what was
wrong, the commits, and the test that fails before the fix and passes after it (where a line says
there is none, there is none). The tests run with
`pnpm test` (frontend), `pytest` against a local PostGIS (query API) and `pytest` (import).

## 1. Frontend (`kid2-spot-frontend`)

- **Dropped search objects and duplicate names** — a search that drops part of a request says which part and
  why; a second "bakery" is numbered so the search engine can tell them apart; an empty search no longer
  runs — ad1de5f, f9306a5, 8c6b999 — no unit test of their own (these three are the exceptions on this page).
- **Editor correctness** — the editor edits the rule or group you clicked, not whatever sits at that list
  position; AND/OR swaps in place; a download no longer disturbs the live map; distances read every unit the
  query API accepts; error dialogs show the real reason instead of raw text; map listeners are removed properly
  so they cannot pile up — 53e7c09, 9bb9bdc, 704535a, 3313276, 223440d, 6b20c7e, 64e5fab, 63bccf6, 0901b25 —
  tests: `spotQuery.test.ts`, `download.test.ts`, `units.test.ts`, `apiErrors.test.ts`, `sessions.test.ts`,
  `requestContext.test.ts`, `editorChecks.test.ts`, `mapListeners.test.ts`.
- **Map and results** — the area picker copes with a point-only place and keeps candidates apart; a cut search
  says how many results there were; every result set keeps its colour; a named result's map link opens a search
  for its name, not a bare pin; the results layer only redraws when it has to — 050c81f, fbc688e, 90883fa,
  8394aaa, fc86393 — tests: `geocoding.test.ts`, `results.test.ts`, `setColors.test.ts`, `mapLinks.test.ts`,
  `resultsLayer.test.ts`.
- **Accounts and safety rails** — user ids are a salted hash, not a 20-bit hash of a display name; one pooled
  database connection instead of three; a sent message can be resent; an unknown share link gives a clear
  "not found" page; a non-JSON body is a clean 400; every icon-only button has a label; responses carry the
  usual security headers; shared passwords are salted hashes compared in constant time — 4ae91a0, 8d8fc6b,
  2a6423d, b7eb185, 1a9024a, 037a2e1, 01fbdaf, 4064cad, 339b9ad — tests: `anonymizeUser.test.ts`,
  `mongoClient.test.ts`, `toggles.test.ts`, `shareLink.test.ts`, `requestBody.test.ts`, `iconButtons.test.ts`,
  `securityHeaders.test.ts`, `credentials.test.ts`.
- **Model-fault classification** — an "unknown model" 400 and a "couldn't read the model's answer" 422 are told
  apart instead of both looking like our bug — 7638041, 9574ece — test: `transformSentence.test.ts`.
- **What gets kept, and for how long** — error and session records cap their size and can expire after a set
  number of days; a request record no longer blocks the reply 30 s when the database is down — b0099bc,
  5aa66f0, 4378819, 6c20e7f, 732e85f, 07297d8, 5ed3024 — tests: `errorRecord.test.ts`, `errorReportSize.test.ts`,
  `requestLog.test.ts`, `lengthVectors.test.ts`, `retention.test.ts`, `requestLogWait.test.ts`.
- **Chat's own query building** — colour names read the way the tag search does ("grey"/"gray" are one); the
  first turn no longer runs an empty map search; the search box wraps correctly across the date line; the chat
  draws the area it actually searched — 4e16b10, 7dc5668, d2ff767, 70f0757 — tests: `chatColours.test.ts`,
  `chatFirstAnswer.test.ts`, `mapBounds.test.ts`, `searchArea.test.ts`.
- **Service-to-service calls** — calls to the NLP, chat, tag search and query API carry a short-lived signed
  token instead of the user's own session token — 44f2e78, 176825b — tests: `proxyServiceToken.test.ts`,
  `serviceToken.test.ts`, `healthServiceToken.test.ts`.
- **Sign-in and consent** — sign-in is rate-limited per account; the AI notice and the consent to store what was
  typed are asked before the first message, and a self-harm message never has its text stored even with
  consent; analytics starts off; area lookups go through our own server, not the browser calling Nominatim
  directly — eaf098c, 1f3022f, e0b34bf, 2a31ba3, 0815447, 727cb6c, 24c6a60 — tests: `signInLimit.test.ts`,
  `logConsent.test.ts`, `helpCard.test.ts`, `privacyDefaults.test.ts`, `areaLookup.test.ts`,
  `consentLooseEnds.test.ts`.
- **Fail fast and a disk cap** — a call to any backend service times out instead of hanging; every store that
  keeps records has a size cap, oldest deleted first — 2456fb3, a437c32, d2e6a6d — tests: `diskLimit.test.ts`,
  `failFast.test.ts`, `leftovers27a.test.ts`.
- **Newer chat features** — flexible search areas (circle, band, several places), the panel remembering what a
  search found, "A or B" and "meets/crosses" as relations, finer spatial terms (part of an area, direction,
  minimum distance, biggest/nearest) — 53d0bef, 2ed1784, 571f508, 4e6c356 — tests: `flexibleAreas.test.ts`,
  `chatResult.test.ts`, `shapesCapC6C12.test.ts`, `finerTermsCapC8C14.test.ts`.
- **Map attribution, Street View, share-link expiry** — attribution shows on every base layer again; Street
  View loads only while open; share links expire after a set number of days — f16ebe8, 5228471, 8cb67a0 —
  test: `shareLinkExpiry.test.ts` (other two: see commit).
- **"Show my position", "show me X", result density, close-match buttons, a line on what SPOT cannot do, undo
  as a feedback signal** — 2c0622b, c5a68ba, 7b5ed88 — tests: `notices35a.test.ts`, `interface36.test.ts`.

## 2. Query API (`kid2-spot-osm-query-api`)

- **Honest errors instead of a bare 500** — a query the service cannot run now says why (a 400 with a reason),
  schema checks run before the code that assumes they passed — 7949555, c78f9a4, da03a7d, 3fd9393 — tests:
  `test_validate_order_qa11.py`, `test_schema_gaps_qa11.py`, `test_errors_qa3.py`.
- **Distances, heights and other numbers** — one parser reads "1,100 m", "0,2 km", feet-and-inches and a decimal
  comma consistently, and refuses a travel time or a negative with a clear reason instead of guessing —
  c60eb61, f5130cf, 57230ec — tests: `test_lengths_qa1.py`, `test_distances_qa2.py`, `test_comparisons_qa9.py`.
- **Names, "any", "contains" and clusters** — a presence check ("has a height") no longer breaks on the unit
  check; names in any script compare correctly (a Cyrillic name no longer matches a Latin one); "contains" keeps
  its direction; a cluster of mixed tags is one row, not several — 24be77d, 0fddcc3, 498b284, e698c66, 888be64 —
  tests: `test_values_qa20.py`, `test_names_capbug1.py`, `test_contains_capbug4.py`, `test_clusters_capbug3.py`.
- **Map areas and geometry** — a search area is wrapped correctly across the date line, measured on the globe
  rather than a flat box, and a GeoJSON shape sent as the area is read correctly; a relation's own ids no longer
  clash — 42a05e7, 9a57abc, a1b04d1, 27b8e95, 0dd0d4c, e790af4, d704647 — tests: `test_aliases_qa12.py`,
  `test_dateline_qa10.py`, `test_box_qa14.py`, `test_projection_qa15.py`, `test_feature_area_qa17.py`.
- **A query over a point that was never looked up, and distance to a wide object** — a clear message instead of a
  stack trace; an option to measure a distance from a line's edge, not its centre (useful for a wide river) —
  9412d3d, 5aba59c — tests: `test_area_errors_tf.py`, `test_edge_distance_tf.py`.
- **Timeouts and the connection pool** — a query that runs out of time is a 504, not a 408; a dead database
  connection is replaced and checked, and a down database answers 503 instead of a plain 500 —
  16fbc39, 7fdc05e, 3b92b81, e479cb5 — tests: `test_timeout_qa16.py`, `test_connections_qa18.py`,
  `test_db_down_503.py`.
- **Response shape, docs, container hardening and dependencies** — a lighter answer option that skips
  re-sending the area's full outline; the README names the real settings and routes; every route but `/health`
  needs a signed token, the pool only opens after that check; the image runs as a non-root user with a working
  health check; Flask, Werkzeug, gunicorn and others raised past known advisories; a tests workflow runs on
  every pull request — c35cf92, 37fc14f, 52df226, 5f684e0, 23f17da, 846e04f, 3622e42, eaf104e, 00d294d,
  dec51fd, 7bfb473, 890219b — tests: `test_nwr_cte_qa22.py`, `test_response_area_qa21.py`, `test_docs_qa25.py`,
  `test_service_auth_fe1.py`, `test_pool_start_inf11.py`, `test_image_inf21_inf26.py`.
- **Speed work** — a token index for exact tag matches, trigram indexes for "contains" and names, temporary
  tables for relation searches under one time limit, a stale index detected and rebuilt instead of silently
  dropping rows, a correct fallback when temporary tables are refused — f026b96, e84630a, be2783e, ba0885d,
  d1df88f, 77a988b — tests: `test_speed_cap_speed.py`, `test_leftovers_27a.py`.
- **A relation and its own member way both matching a search** — an option (`RELATION_MEMBERS=relation`) to keep
  only the relation; off everywhere for now (see "Open questions") — 1e55748, 6a07827 — test:
  `test_relation_members_routes.py`.
- **Flexible areas and opening hours** — a circle, a band along a line, several areas at once; counting objects
  in a large area before refusing it; "open now" / "open Sunday 14:30" read from `opening_hours` — 6c03288,
  bd25545, 4206e59, 914fef1, 3743e05 — tests: `test_areas_cap_c3.py`, `test_wide_box_cap_c6.py`,
  `test_opening_hours_cap_c4.py`.
- **Names in any script, "meets/crosses", finer spatial terms** — alt names and translated names are searched
  too; two objects that meet or cross each other; a part of an area, a direction, "at least/most N", biggest or
  nearest — bf62e91, a39bb52, 267e37d — tests: `test_names_cap_c5.py`, `test_intersects_cap_c6.py`,
  `test_finer_terms_cap_c8_c14.py`.

## 3. Import and database (`SPOT-osm2pgsql-docker` worktree = our own loader of session 25, plus the speed SQL)

This is **not** the production importer (see "Open questions"). It is a loader we built from scratch in
`kid2-spot-benchmark/stack/loader/` because we did not know which importer production actually uses; it lives
in the benchmark repository, not in this worktree, but follows the same contract this worktree's database view
does, and the two share `sql/speed.sql` byte for byte.

- **Multipolygons, routes and open ways** — one `process_relation` so multipolygons and routes both import; an
  open way (not a closed loop) comes in as a line, not dropped — 3925b08, fe83015 — test:
  `tests/test_import.py` (extended).
- **A closed way is only a polygon when its tags say so** — a closed footpath, for instance, stays a line —
  0163319 — test: `tests/test_import.py`.
- **The database view and its indexes are checked-in SQL**, not built by hand on the server, and the image's
  default command creates the view and expands its own settings — 7800902, 914897b, acf1433, 98665fe —
  tests: `tests/test_import.py` (extended), `tests/test_dockerfile_qa23.py`.
- **osm2pgsql 2.x, and the image's base pinned by digest** — so a rebuild cannot silently pick up a newer,
  different osm2pgsql — 85eac28 — test: `tests/test_import.py`.
- **The speed SQL** — the token index for exact matches and the trigram indexes for names, run once after every
  import, with a stamp that catches a stale index and rebuilds it — 4e33a13, 314f203, 4e5b18d — tests:
  `tests/test_import.py` (extended), `tests/test_speed_sql_27a.py`.

## What you already fixed yourself

- In the query API: your distance-filter fix and dependency bump (replacing `before_first_request`) landed on
  `main` on 27 Nov and duplicated four of our own fixes — the number/distance parsing and error fixes above
  (QA1, QA2, QA3, QA9) and the dependency/pool-start fixes (INF11, QA19). We merged your commits in, kept our
  version where the two overlapped (it already covered everything yours did, plus more), and did not keep any
  test of yours (none came with your commits).
- In the frontend: shrinking the layer icons (800 px down to about 96 px, roughly 2.7 MB less for the three icons together),
  switching to a plain `<img>` instead of `next/image`, and dropping the direct `sharp` dependency. This was
  new, not a duplicate, and we merged it in as is.

## Findings we dropped as wrong

- **`sharp` "listed but not imported"**: an early review called it an unused dependency. You were right that
  this was superficial: `next` loads it for its image handling. Your commit dropped the direct listing; it stays
  resolved through `next`, and our override only pins it to a patched version.
- The sessions marked no other finding as wrong, but several early findings were written from reading the code
  without running it. If any fix above repairs something that was not broken, say so on Tuesday and it is
  dropped from the branch (one commit per item, so each can be reverted alone).

## Open questions only you can answer

- **Which importer does production actually run?** Not this `SPOT-osm2pgsql-docker` repository as far as we can
  tell — we built our own loader (session 25) against an assumed full-tag, no-filter import instead.
- **Which tables or views does production rely on, and do they match the query API's `TABLE_VIEW` contract?**
  One row per object, `tags` as `jsonb`, `geom` in SRID 4326, GiST on the geometry, GIN on the tags — is that
  what production has, same column names, types, geometry columns and indexes? Where does it differ?
- **How should the loader's contract (session 25, `kid2-spot-benchmark/stack/loader/README.md`, "The contract")
  change to fit production?** We also added `planet_members` (relation membership) and `spot_loader_notes` (why
  an object got no row or another geometry) outside that contract — keep either, or does production already
  have an equivalent?
- **Does production's database have the speed SQL run on it?** `sql/speed.sql` (names and tag-token indexes)
  and `sql/opening_hours.sql` (the "open now" function), both in the query API repository. Without them,
  searches fall back to slower plain SQL, and "open now" answers a 400 until a role with the right privilege
  runs `opening_hours.sql` once.
- **Should `RELATION_MEMBERS=relation` (keep only the relation, not its matching member ways) ever be turned
  on?** Off everywhere now: it needs `planet_members` (only our loader writes it), is slow without an index on
  its relation column, and gives the wrong answer for "X contains Y". If production's importer has no
  equivalent, this cannot be turned on there without a change on your side.
- **Does production's database ever run as a read replica, or under a role without TEMP privilege?** Our
  relation-search speed work needs temporary tables; a role without them gets a plain SQL fallback, untested
  against a real read replica.
- **Should the frontend's chat conversion stop failing the whole search ("No OSM tags found") when one name has
  no good tag-search match**, and instead drop just that part with a warning, as the one-shot path does?
