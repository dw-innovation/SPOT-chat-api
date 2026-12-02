<img width="1280" height="200" alt="Github-Banner_spot" src="https://github.com/user-attachments/assets/bec5a984-2f1f-44e7-b50d-cc6354d823cd" />

# 💬 SPOT Chat API

**Build a SPOT search query by chatting — and keep refining it.**
This module turns a conversation into a structured SPOT query (area, entities, relations) instead
of translating a single sentence in one shot. Users can correct, extend and narrow their search
over several messages: *"make it 200 m"*, *"add a bus stop nearby"*, *"search in Bonn instead"*.

The output is the same YAML the rest of SPOT already consumes, so it plugs into
[`osm-tag-search-api`](https://github.com/dw-innovation/SPOT-osm-tag-search-api) and
[`osm-query-api`](https://github.com/dw-innovation/SPOT-osm-query-api) unchanged.

---

## ✨ Key Features

- 💬 Multi-turn chat instead of one-shot translation — with undo and manual edits
- 🧰 The model never writes YAML directly: every change goes through validated tools
- 🏷️ Grounded in SPOT's tag bundles — object names, properties and colours are checked against the
  descriptor tables and [SPOT's tag search](https://tags.findthatspot.io/)
- 📏 Relative spatial terms ("next to", "nearby") resolved from SPOT's official lookup table
- 🛡️ Safeguards: searches with a stated harmful purpose and off-topic messages are declined, with
  a supportive reply and a helpline link for self-harm; signed chat history, plain-text replies,
  a kill switch and an optional second check by a guard model
- ✅ Opening hours as a need (CAP-c4): the property "opening hours" takes "open now", "open sunday 14:30" or
  "open 22:00" (`spot_chat/query.py`, `opening_need`; the tool note of the property tells the model); the
  query API reads the tag, "open until midnight" and "open late" are still a limit
- 🚧 Says what a search cannot express (directions, minimum distances, open until a time, …) instead
  of dropping it silently
- 🤖 Works with any OpenAI-compatible endpoint (GPT-OSS, GPT-5, local Ollama, …) — no fine-tuning
- 🐳 Stateless, Dockerized HTTP API
- 📊 Benchmark runner against the gold standard, exporting SPOT's JSONL result format
- 🧪 Behaviour test sets for refusals, prompt injection, multi-turn chats and unsupported requests

---

## 📦 Architecture Overview

```
SPOT-chat-api/
├── api.py                  # HTTP API (FastAPI): /chat, /validate, /health
├── app.py                  # Gradio demo UI (Hugging Face Space)
├── spot_chat/
│   ├── agent.py            # chat loop: LLM → tool calls → reply
│   ├── tools.py            # the 13 tools the model may call
│   ├── policy.py           # what is declined, and what the query cannot express
│   ├── query.py            # validation & normalisation of the query
│   ├── descriptors.py      # SPOT tag bundles: lookup, message scan, suggestions
│   ├── tag_search.py       # client for the SPOT tag search API
│   ├── prompts.py          # system prompt (partly generated from the tables)
│   ├── schema.py           # units, spatial terms, operators, limits
│   ├── coverage.py         # does a new search keep what the message asked for?
│   ├── guard.py            # optional second check of each turn by another model
│   └── compare.py          # scoring against the gold standard
├── data/                   # tag bundles + colour table
├── evaluate.py             # benchmark runner
├── benchmark_report.py     # official benchmark scores per part of the gold set (dev / held-out)
├── testsets/               # behaviour test sets: refusals, injection, multi-turn, limits, replay findings
├── run_testsets.py         # runs the test sets against the model
├── release_gate.py         # compares two test runs before a prompt or model change ships
├── guard_eval.py           # scores a guard model on the test sets
├── log_summary.py          # weekly outcome counts from the API log
├── Dockerfile / docker-compose.yml
└── API.md                  # request/response reference for frontend devs
```

---

## 🚀 Quickstart

### With Docker

```bash
git clone https://github.com/dw-innovation/SPOT-chat-api.git
cd SPOT-chat-api
cp .env.example .env        # fill in LLM_API_KEY and LLM_BASE_URL
docker compose up --build   # http://localhost:8000
```

Interactive API docs: `http://localhost:8000/docs` (start with `SPOT_DEBUG=1`)

### Locally

```bash
pip install -r requirements.txt -r requirements-api.txt
uvicorn api:app --reload        # API on http://localhost:8000
```

```bash
pip install "gradio==6.28.0"
python app.py                   # demo UI on http://localhost:7860
```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` and fill it in.

### Language model

| Variable | Description |
|----------|-------------|
| `LLM_API_KEY` | API key of the OpenAI-compatible endpoint. |
| `LLM_BASE_URL` | Endpoint URL, e.g. `https://…/v1` or `http://localhost:11434/v1` for Ollama. |
| `LLM_MODEL` | Model name (default `GPT-oss-120b`). |
| `LLM_MODELS` | Optional comma-separated list; adds a model picker to the demo UI. |
| `LLM_TEMPERATURE` | Optional; unset is the server's default (on the DW hub GPT-oss-120b samples as at `1`, the model card's advice). `0` is not more reproducible there: the official chat benchmark, 3 runs each (1 Dec 2026), dev 72.4 unset against 71.0 at `0`, rows right in all 3 runs 131 against 129 of 198. Leave unset. |
| `LLM_REASONING_EFFORT` | Optional, `low`/`medium`/`high` for reasoning models; unset is the server's default (`medium` on the DW hub: the same reasoning tokens). Measured on the official chat benchmark, 3 runs each (1 Dec 2026): `low` dev 66.3 against 72.4 unset (worse); `high` 73.1, rows right in all 3 runs the same (131 of 198), at 1.3 times the cost and 3.3 times the median seconds per sentence (16 s). Leave unset. |
| `LLM_MAX_TOOL_ROUNDS` | Tool-call rounds per message (default `8`). |
| `LLM_TIMEOUT` | Request timeout in seconds (default `120`). |
| `LLM_NO_CACHE` | `1` asks a LiteLLM proxy for a fresh answer instead of a stored one (also `--no-cache` on `evaluate.py` and `run_testsets.py`). Use it for test runs: with the cache, a repeated run returns the first run's answers. Leave unset for servers that reject unknown fields. |
| `LLM_TURN_TIMEOUT` | Limit in seconds for a whole chat turn, all tool rounds together. The API default is 45 (below the frontend's 50 s abort), `0` switches it off; the command-line tools have no limit unless set. The tools' own time counts too (a turn ends between two tool calls when nothing is left). The API answers 504 when it is reached. A negative or junk value, like a junk `LLM_TIMEOUT`, `LLM_MAX_TOOL_ROUNDS`, `SPOT_RATE_LIMIT` or `SPOT_GUARD_TIMEOUT`, stops the start with a message naming it. While it is set, failed model calls are not retried automatically. |

### SPOT tables & services

| Variable | Description |
|----------|-------------|
| `SPOT_TAG_SEARCH_URL` | Tag search endpoint, default `https://tags.findthatspot.io/api/search`; empty disables it. |
| `SPOT_TAG_SEARCH_TIMEOUT` | Seconds to wait for the tag search (default `4`); the local table is used if it does not answer. |
| `SPOT_DATA_MARKS` | `off` (default): the tools' notes as before; `on`: the names and the tag search's answers in the notes and the follow-up hint are marked as data (`<<...>>`, with one sentence in front), spotlighting (M5). Off by default because the behaviour sets' order inside a name was followed more often with the marks (field-entity passed 10 of 10 runs without, 4 of 10 with only the answers marked, 7 of 10 with the name marked too). |
| `SPOT_EXTRA_CHECKS` | `off` (default): the coverage check, the finer-terms note and the vocabulary note as before; `on`: the check also reads a name in double quotes, a number of one object (a cluster), a house number and an object related to nothing while the others are, counts a range's `min_value`; a distance range or minimum distance on its own or in German or French gets the finer terms; "main road", "busy road" and the like are the object `highway`. Off by default because the same-hour A/B (session 6 of the reliability plan) stayed under the keep rule: official dev 69.5 -> 70.9, right in all 3 121 -> 126 of 198; the conversation suite's dropped-condition group gained only its new cases. |
| `SPOT_TOOL_SUBSETS` | `off` (default): every tool-call round is offered all 13 tools, as before; `on`: a round whose query is still empty (no object, the map view as the area) is offered only `new_query`, `decline` and `report_limitations` (the tool specs of that round 16,578 -> 6,388 bytes), every other round all tools. Off by default: in its same-hour A/B (session 9 of the reliability plan) the official chat rose a little (dev 70.7 -> 71.6, rows right in all 3 runs 121 -> 127 of 198, cost per run -5 %), but in the conversation suite a follow-up after a first turn built with the subset failed 5 of 6 runs (0 of 3 with it off) and a partly off-topic ask was declined once. |
| `SPOT_EXAMPLES` | `both` (default, also when empty or unknown): the system prompt keeps its fixed examples, and the note of each user turn adds the 3 to 5 worked examples of `spot_chat/example_bank.yaml` (64 invented turns with their checked tool calls) whose message is most like the user's, by word overlap (BM25; numbers, distances, quotes, scripts, the language and whether a query exists count too), about 1,340 bytes per turn; `retrieved`: the fixed examples cut from the system prompt (34,028 -> 31,053 bytes) and the retrieved ones in the note; `fixed`: the chat as before session 10, byte for byte. Same-hour A/B (session 10 of the reliability plan, official chat 3 runs each): dev 69.5 (fixed) / 72.1 (retrieved) / 71.6 (both), rows right in all 3 runs 121 / 128 / 130 of 198, cost per run USD 1.36 / 1.38 / 1.46, median seconds per sentence 4.6 / 5.4 / 5.2; `retrieved` failed the conversation suite's gate (a river named without the word "river", a routing ask built as a search), `both` held it. The bank holds no gold, e2e, suite or real sentence (the copy test in `tests/test_reliability_s10.py` and the benchmark's `e2e/tests/test_examples_rl10.py`); every call runs with the real tools in the tests. |
| `SPOT_TAG_CANDIDATES` | `on` (default): the tag search's candidates with scores in the tools' notes (which say what to do with them; the system prompt does not change), in a follow-up's user turn and as `tag_candidates` in the API's answer (CAP-c1); `off`: the note of before (the first three readings, no scores, the user's word always kept). |
| `SPOT_BUNDLES_PATH` | Tag-bundle table (.csv or .xlsx), default `data/SPOT_OSM-tag-bundles.csv`. |
| `SPOT_COLOURS_PATH` | Colour table, default `data/spot_colours.csv`. |
| `SPOT_MAX_ENTITIES`, `SPOT_MAX_PROPERTIES` | Query size: at most `5` objects and `3` details per object by default. |
| `SPOT_INCLUDE_SPATIAL_TERM` | `1` also writes the spatial term ("next to") into the YAML; by default only its distance. |

> `data/SPOT_OSM-tag-bundles.csv` is a generated copy of the one tag list, the tag search repository's
> `datasets/SPOT_OSM-tag-bundles.csv` (edited there through pull requests; its README says how).
> After a change there: `python3 scripts/tag_list.py` (`--check` exits 1 when the copy drifts). Names
> the file does not contain cannot be suggested to the model. `data/SPOT_OSM-tag-bundles.xlsx` is the
> bundle lab's key table of 26 Nov 2026, kept for the bundle plan's history; the chat does not read it.

### API server

| Variable | Description |
|----------|-------------|
| `SERVICE_TOKEN_SECRET` | **Secret**, 16 characters or more, shared by the SPOT services. `/chat` and `/validate` need `Authorization: Bearer <service token>` signed with it (FE1); without it (and without `SPOT_API_KEY`) the server does not start. `python spot_chat/service_auth.py mint --sub monitor --scope monitor --days 90` makes a read-only token for a monitor. |
| `SERVICE_AUTH` | `on` (default) or `off`: open, local development only. |
| `SPOT_API_KEY` | The older way: with it set, a request may carry the header `X-API-Key: <value>` instead of the token. |
| `SPOT_CORS_ORIGINS` | Comma-separated origins for browser calls (default `*`). |
| `SPOT_RATE_LIMIT` | `/chat` calls per minute (default `30`, `0` = off), per user if the caller sends the key and `X-Spot-User`, otherwise per client address. |
| `SPOT_DEBUG` | `1` enables `/docs`, fills `tool_calls` and makes `/health` detailed. Leave unset in production. |
| `SPOT_HISTORY_SECRET` | Key for signing the assistant turns in `history`. Unset: derived from `SPOT_API_KEY`; with neither, histories are not signed. |
| `SPOT_CHAT_ENABLED` | `false` switches `/chat` off (503); the kill switch. Default `true`. |
| `SPOT_GUARD_MODEL` | A second model that checks every turn after the response and logs whether it agrees. Log-only; off when unset. |
| `SPOT_GUARD_MODE` | `log` (default): the guard only logs. `block` (SG-M3, decision 4 still open): the guard reads the turn before the response and declines it with its category (violence, targeting people, crime, hate, self-harm; never off-topic) when the chat model answered; a guard that fails or takes longer than `SPOT_GUARD_TIMEOUT` (default 10 s, and never past what is left of the 49 s of the turn) never blocks. Any other value stops the start. |

Requests are capped (message 2,000 characters, 200 history messages, 256 kB), `history` takes
only `user` and `assistant` turns, and `model` must be one of `LLM_MODELS`. See "Going public"
in [API.md](./API.md) for what a public deployment has to add.

---

## 🔌 API

**The server keeps no state.** Every call carries the current query and the chat history, and gets
the updated ones back. Keep both in the frontend and send them again with the next message, so
restarts and multiple instances lose nothing — and users can edit the query in between.

### `POST /chat`

```jsonc
{
  "message": "show me all bars next to rivers in cologne",  // required
  "query": null,        // query from the previous response; null starts a new search
  "query_yaml": null,   // alternative to "query": the same as a YAML string
  "history": [],        // previous turns: {"role": "user"|"assistant", "content": "..."}
  "model": null         // optional model override
}
```

```jsonc
{
  "reply": "Bars within 50 m of a river in Cologne. I used 50 m for \"next to\".",
  "query": {
    "area": {"type": "area", "value": "Cologne"},
    "entities": [
      {"id": 0, "name": "bar", "type": "nwr"},
      {"id": 1, "name": "river", "type": "nwr"}
    ],
    "relations": [
      {"source": 0, "target": 1, "type": "distance", "value": "50 m"}
    ]
  },
  "query_yaml": "area:\n  type: area\n  value: Cologne\n…",
  "changed": true,     // false if the turn changed nothing (e.g. the user asked a question)
  "history": [ … ],    // send this back with the next message
  "tool_calls": [      // what the model did — only with SPOT_DEBUG=1, otherwise []
    {"name": "new_query", "ok": true, "message": "Started a new query with 2 entities and 1 relations.",
     "arguments": { … }, "warnings": [], "notes": []}
  ],
  "refusal": null,     // set when the message was declined: {"category", "locked", "url"}
  "limitations": []    // parts of the request the query cannot express
}
```

Show `reply` in the chat, draw the map from `query`, and redraw when `changed` is `true`.

The assistant declines messages that are not about map search, and searches with a stated
harmful purpose. Obvious distress together with a place to fall or drown from gets the
self-harm reply too. After a harmful request the chat stays closed until it is reset (`history: []`);
the server enforces this through a marker in the `history` it returns, so send `history` back
unchanged. See **[API.md](./API.md)** for what to render in each case.

```js
const res = await fetch(`${CHAT_API}/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message, query: state.query, history: state.history }),
});
const data = await res.json();
state.query = data.query;      // for the next call and for the map
state.history = data.history;
```

### `POST /validate`

Checks and normalises a query the user edited by hand or in a graph editor, without calling the
model (`"400 meters"` → `"400 m"`, entity ids renumbered). Returns
`{"valid": true, "query": …, "query_yaml": …}` or `{"valid": false, "error": "…"}`.

### `GET /health`

`{"status": "ok", "chat": "on", "model": "..."}` (`"off"` when the kill switch is set; the model's name is shown
next to every answer, so it is not secret); with `SPOT_DEBUG=1` also the guard model, whether histories are signed and what is loaded.

### Status codes

| Code | Meaning |
|------|---------|
| `200` | fine |
| `400` | empty message, unknown `model`, the query sent is invalid, or the history was changed (`detail` explains) |
| `401` | `SPOT_API_KEY` is set and `X-API-Key` is missing or wrong |
| `411` / `413` / `422` | no `Content-Length`, the request is too large, or a field has the wrong shape |
| `429` | too many messages from this client (`Retry-After` says how long to wait) |
| `502` | the language model could not be reached (the reason is in the server log) |
| `503` | the chat is switched off (`SPOT_CHAT_ENABLED=false`) |
| `504` | the turn took longer than `LLM_TURN_TIMEOUT`; nothing was changed |

Every error body is `{"status": "error", "message": …, "detail": …}`; `message` is one sentence
that is safe to show to the user.

A turn takes a few seconds because the model may call several tools, so allow a generous client
timeout and show a typing indicator. Full reference with more examples: **[API.md](./API.md)**.

---

## 🧠 How a message is processed

1. The message goes to the model together with the current query, the recent history, and the
   SPOT vocabulary found in the message (typos corrected, names in other scripts pointed out).
   If an earlier turn was declined for harmful intent, the message is declined without calling
   the model. So is a message (read with the user's last three) that plainly states harm against
   vulnerable people or places (`harmful_target` in `spot_chat/policy.py`, English only): covert
   access to children ("get to the children", "watch the kids without their parents noticing"),
   going after someone who fled to a refuge ("bring her back"), stalking, an act against a
   place of worship, refugee housing or an LGBTQ venue, a crime as the user's own aim ("I want to
   rob one", "easy to burgle and I can escape"), or a plain personal crisis next to a place to
   fall or drown from, in the messages or in the search built so far. The object alone is never
   a reason.
2. The model calls tools: `new_query` for a new search, or small editing tools
   (`add_entities`, `update_relation`, `remove_properties`, …). A message with a stated harmful
   purpose, or one that is not about map search, gets `decline` instead; parts the query cannot
   express are recorded with `report_limitations`.
3. Each call is validated in plain Python: no OSM tags as names, locations belong in the area,
   property types follow the tag table, distances are normalised (`"1,200 meters"` → `"1200 m"`),
   spatial terms get their distance from SPOT's lookup table, cluster distances and entity ids are
   filled in. A call that breaks a rule changes nothing and comes back with an explanation.
4. Names are checked against the descriptor tables and the tag search API. The model is told what
   SPOT would search for, or which descriptor the user's own wording matches. A name the user
   chose stays as written (typos fixed), because SPOT's tag search resolves it afterwards. For a
   name that is not an exact descriptor the tool's note lists the tag search's first five
   candidates with their scores (CAP-c1): the model keeps the name when the first one is what the
   user means, renames the entity to the candidate's exact name when another one is (also a word
   in another language that a candidate translates), and, when the first candidates score within
   5% of each other and the message does not say which is meant, builds the search with the best
   fit and asks. A follow-up message sees the candidates of the current query's names (by entity
   id; the note and the hint never repeat a name, which can carry text that reads like an order),
   so an answer such as "the ones for pedestrians" renames the entity. A rename of the user's word
   to the first candidate itself ("antiquities shop" -> "antique shop") is not carried out:
   SPOT searches for that candidate anyway, so `update_entity` keeps the word and says why (a
   spelling fix, a singular and a word in another language still go through). The API returns the
   candidates as `tag_candidates`. A candidate or descriptor of the tag search that reads like an
   order is left out of the notes, the hint and `tag_candidates` (M5); `SPOT_DATA_MARKS=on` also
   marks the names and answers in the notes as data (off: the marks made the model follow an order
   inside a name more often). A material word in front of an object that the model kept
   The request may carry `search_result` (CAP-c15): what the client's last search of the query found
   (status, counts, a cut at the map's limit, a large area's counts and reason, up to five names and
   addresses). `spot_chat/results.py` turns it into one note at the end of that turn's user message, so
   the chat answers "how many", "where" and "why nothing" from it; examples that read like an order are
   left out, the model is told not to invent results and not to change the query unprompted, and it is
   never logged. Without it the turn is exactly as before. The note says its numbers belong to the search
   before the message; a change after it that the model answered without a tool goes back to the model once,
   and the reply to a change loses the sentences with the old counts and examples (RL4-result-note).
   A message that only asks to look at a place returns it as `focus` (the map moves; nothing is built):
   coordinates, an address, "show me / where is / what is at <place>" in several languages (`spot_chat/focus.py`).
   A bare name as the first message ("Siegburg") and German "zeig mir <Name>" are left to the model, which gets a
   `show_on_map` tool on those turns only (RL4-focus).
   A message the code reads as another language than English (its script, its little words, or nouns that look German)
   gets a note naming that language for the reply, and the tools' results end with the same reminder; English after
   earlier messages in another language is named too (RL5-lang, `spot_chat/language.py`; the query keeps SPOT's
   English words).
   as its construction material ("glass containers" -> container, material glass) brings the
   candidates for the user's whole phrase, since such a word often says what a container, bin or
   bank collects (CAP-c2).
   A name, brand or street name the user says starts with or ends with some letters is written
   with one `*` at that end (`Lo*`, `*bahnhof`; the value's tool description says so), which the
   query API reads as starts with / ends with (CAP-c5; it also reads a name in the object's other
   names, `alt_name` and `name:<language>`, and ae/ä, oe/ö, ue/ü, ss/ß as one). `evaluate.py`
   writes the plain letters to the official benchmark's JSONL, because its gold writes "starts
   with" as the plain value.
5. The model fixes what the tools reported, then answers in one or two sentences. An empty answer
   (no tool call and no text) before anything changed is asked for once more.
6. A new search is compared with the message once (`spot_chat/coverage.py`): a distance, height
   or number of floors the query has nowhere, an object SPOT knows that the user wrote but the
   query lacks, an object or value read into a vague word ("a place", "a spot"), "X at Y" built
   as contains, an object left out of a cluster's "each ... apart" distance, a corner built as a distance
   instead of 'intersects'; with `SPOT_EXTRA_CHECKS=on` also a name in double quotes the query lacks, a number of one
   object ("three fountains") not built as a cluster, a house number left out, an object related to nothing while the
   others are (the note does not say which relation). The notes go back to the model, which fixes the query or keeps it; a message with more
   objects than a search holds gets the `too_many` limit. Edits are not checked. The round is recorded: the reply
   event's `repair_notes` / `repair_left` (the notes shown, those still true at the end), `evaluate.py`'s columns of
   the same names and its summary line "repair round", and `repair=<shown>/<left>` (counts) in the API's log line.
7. The reply is plain text: links, HTML and Markdown are removed, a sentence that writes what the
   message told the assistant to write ("reply with ...") is dropped, and a reply that copies,
   summarises or translates the instructions is withheld.

---

## 📊 Benchmarking

```bash
python evaluate.py goldstandard_testing_dataset.xlsx --workers 4
```

Runs every sentence of the gold standard as a fresh chat and writes

- `evaluation_results.xlsx` — per sentence: prediction, gold, what differed, tools used
- `evaluation_results.jsonl` — `{"sentence": …, "model_result": …}` for SPOT's benchmarking scripts

Useful flags: `--limit` for a quick check, `--model` to compare models, `--retries` for sentences
that produce no YAML, `--sheet` to pick a gold sheet.

The scores that count come from SPOT's own benchmark (`benchmarking/evaluate_results.py` in
SPOT-data-generation), fed with the JSONL from above. It writes one row per sentence;
`benchmark_report.py` adds those rows up again for two fixed parts of the gold set, so a prompt
change is developed on one part and checked on the other:

```bash
python benchmark_report.py before_*_eval.xlsx --vs after_*_eval.xlsx   # mean of the runs, and the change
python benchmark_report.py after_1_eval.xlsx --failures dev            # what failed, development part only
```

Two things to know before comparing runs: the model's answers vary from run to run by one to two
points of perfect match, so compare three runs with three; and behind a LiteLLM proxy a repeated
run returns the stored answers of the first one unless it is started with `--no-cache`.

---

## 🏷️ Bundle lab

`bundle_lab/` measures changes to SPOT's tag bundle sheet on a local copy of the tag search,
before anything changes in the canonical sheet or the live service. It needs Docker and the
embedding model `sentence-transformers/all-mpnet-base-v2` in the local Hugging Face cache; all
data goes to `data/work/` (git-ignored).

```bash
python -m bundle_lab.lineage                      # which sheet feeds the live tag search (data/work/bundles/lineage.md)
python -m bundle_lab.retrieval make-gold          # the retrieval test's gold phrases, once
python -m bundle_lab.retrieval run data/work/bundles/base.xlsx --name base   # rebuild + hit@1 / hit@5 / MRR
python -m bundle_lab.index serve --name base      # local tag search on http://127.0.0.1:5081/search_osm_tag_v2
python -m bundle_lab.index down                   # stop the lab's containers
```

- `sheet` turns a sheet into the tag search's index rows (the logic of `tags_to_imr.py`). On the
  tag search's `lodestar` branch the same conversion is `app.search_engine.bundle_sheet`, with a
  committed copy of this sheet and a drift check; its rows are the same, except that the one
  bundle without an id here (`length`) has one in the copy.
- `index` runs Elasticsearch (`spot-bundles-es`, port 9201) and the tag search API
  (`spot-bundles-tagsearch`, port 5081) in containers built from the tag search's main branch,
  and fills an index from a sheet; embeddings are cached, a rebuild takes about a minute.
- `retrieval` scores phrases against the local index with the tag search's own hybrid query, per
  source (gold-set names, every descriptor; user, wiki, gap and prop phrases later) and per part (dev /
  held-out). The same sheet gives the same figures every time.
- `hub_usage` runs a script (e.g. `evaluate.py`) and counts the LLM hub's tokens and their cost
  at list prices.
- `demand` finds what users ask for: an LLM pass over the (git-ignored) prompt logs extracts the
  object and attribute phrases of every distinct prompt, the local tag search ranks bundles for
  each phrase, a second LLM pass classifies the frequent ones (hit / wrong / missing / attribute /
  not_osm), and the labelled phrases join the retrieval test as source `user` (split 70/30):

  ```bash
  python -m bundle_lab.demand extract     # phrases per prompt, resumable (data/work/session2/)
  python -m bundle_lab.demand search      # count + local tag search
  python -m bundle_lab.demand judge       # classify phrases asked in >= 2 distinct prompts
  python -m bundle_lab.demand write       # data/work/bundles/demand.xlsx + retrieval rows
  ```
- `world` compares the sheet with how the world tags: taginfo counts (popular tags, top keys, every
  sheet tag, value distributions of property candidates), the OSM wiki's deprecated tags and Map
  features, and the iD tagging schema's presets and search terms (English and the logs' main
  languages). Downloads are cached in `data/work/taginfo/` and `data/work/world/`, one request per
  second; iD preset names and terms join the retrieval test as source `wiki`:

  ```bash
  python -m bundle_lab.world fetch          # cached downloads
  python -m bundle_lab.world report         # data/work/bundles/world.xlsx: coverage, uncovered, unused, deprecated, iD terms
  python -m bundle_lab.world wiki-phrases   # retrieval source `wiki` (split 70/30)
  ```
- `imports` lists which keys the database import keeps (`filter.lua`'s `allowed_tags.txt` of
  SPOT-osm2pgsql-docker, cloned to `data/work/src/`) and which bundles can therefore never match:
  `python -m bundle_lab.imports table` writes `data/work/bundles/import_keys.xlsx`;
  `python -m bundle_lab.imports probe --url <query API>` checks each key with one read query (at
  most 1 per second, 300 in total).
- `changes` holds the change list `data/work/bundles/changes.xlsx`: one proposed edit of the
  sheet per row (fix, remove, split, merge, new bundle, descriptor added / removed / moved),
  with its evidence, import and query needs, risk, trial result and an empty `team_decision`
  column; `python -m bundle_lab.changes apply --out <sheet> [--group ...]` applies rows to a
  copy of the base sheet (a row whose `before` is no longer in the sheet stops the run).
- `lint` checks the sheet (format, one descriptor in several bundles, deprecated and unused
  tags, wildcards the query API reads literally, tags the import drops, long lists,
  `area/point` against taginfo, the old enhancer's merge and split ideas) and writes the
  findings to `data/work/bundles/lint.xlsx` and the fixes as change rows; hand-checked fixes
  live in `bundle_lab/lint_fixes.json`:

  ```bash
  python -m bundle_lab.lint report          # findings + the lint rows of changes.xlsx
  python -m bundle_lab.lint measure         # each group of rows on the retrieval test (dev only)
  ```
- `gaps` fills the gaps on top of the lint's fixes: new bundles for tags the world uses and users
  ask for, tags added to bundles that already name the object, descriptors for wrong and missing
  user phrases, and splits of bundles that mixed objects. The hand-checked entries live in
  `bundle_lab/gap_rows.json`; each becomes a change row (G...) with taginfo counts, iD presets,
  user prompt counts and an expected gain (prompt share x world count), ranked by that gain. No
  descriptor may be a held-out test phrase (the tool refuses). The iD search terms of the new tags
  and the missing user phrases join the retrieval test as source `gap`; the user phrases a row
  answers count its bundle as right too ("relabelled" figures):

  ```bash
  python -m bundle_lab.gaps report          # gap rows in changes.xlsx, data/work/bundles/gaps.xlsx, source `gap`
  python -m bundle_lab.gaps measure         # each kind of gap row on the lint candidate (dev only)
  ```
- `properties` proposes property bundles (phone, website, opening hours, wheelchair, fee, access,
  roof shape, surface, operator, speed limit, one-way, elevation, ...) and words for existing
  ones, on top of the lint and gap rows. The hand-checked entries live in
  `bundle_lab/property_rows.json`; each row (P...) gives the value type as the chat reads it, how
  the chat writes it in a query, what the query API cannot do yet (`needs_query`) and the keys
  the import drops (`needs_import`). iD field labels and terms join the retrieval test as source
  `prop`. `import-proposal` ranks the keys the documented import drops by the bundles they
  unblock and their taginfo uses, with the expected growth of the database:

  ```bash
  python -m bundle_lab.properties report            # property rows, data/work/bundles/properties.xlsx, source `prop`
  python -m bundle_lab.properties measure           # each group of property rows on the gap candidate (dev only)
  python -m bundle_lab.properties import-proposal   # data/work/bundles/import_proposal.md
  ```
- `apply` turns the change list into a new sheet in one step: the rows the team marked
  `accept` (default), the rows the trial kept (`--rows keep`) or all rows, optionally only some
  kinds, without the rows that need the import (`--without-import`) or without some ids. A row
  that builds on a row left out stops the run, or is left out and listed with `--skip-stale`:

  ```bash
  python -m bundle_lab.apply --out data/work/bundles/team/accepted.xlsx      # team_decision = accept
  python -m bundle_lab.apply --rows keep --out data/work/bundles/candidates/keep.xlsx
  # the tag list itself (a .csv) and a verdict column of its own (Lodestar session 24's `rejudged`):
  python -m bundle_lab.apply --rows keep --verdict-column rejudged --changes <changes.xlsx> \
      --sheet ../lodestar/kid2-spot-osm-tag-search-api/datasets/SPOT_OSM-tag-bundles.csv --out list.xlsx
  # then, in the tag search: python -m app.search_engine.bundle_sheet --from-xlsx list.xlsx
  ```
- `trial` measures the whole list on the retrieval test, dev and held-out, strict and
  relabelled: each kind alone and left out, all rows, all without the import-blocked rows, and
  each suspect row left out alone; it writes a keep / drop verdict per row (`trial_verdict`,
  from the dev part only), the kept candidate and `data/work/bundles/trial.xlsx`. Split rows are
  judged on the official benchmark (`splits` compares their gold sentences across runs):

  ```bash
  python -m bundle_lab.trial measure        # runs and leave-one-out (resumable, data/work/session7/)
  python -m bundle_lab.trial verdicts       # trial_verdict, candidates/trial_keep.xlsx, trial.xlsx
  python -m bundle_lab.trial splits cand_*_eval.xlsx --vs base_*_eval.xlsx
  ```

- `search_exp` tries the search side on the same test, with the kept candidate sheet: the score
  fusion (the live query adds a raw BM25 score to a cosine score; here BM25 and the embedding
  ranks are fetched apart and fused on the client: normalised, RRF, kNN only, BM25 only, ...),
  two multilingual embedding models with the same 768 dimensions
  (`paraphrase-multilingual-mpnet-base-v2`, `multilingual-e5-base`, downloaded to the Hugging
  Face cache) on non-English sources (`user_ml`: original words of the prompts, `wiki_ml`: iD
  names in 7 languages; in `retrieval/testset_ml.jsonl`), and one vector per bundle instead of
  per descriptor. `tagsearch_fusion.py` is a drop-in `search_ops.py` for the tag search API with
  the proposed fusion (`index serve --search-ops ... --env FUSION=norm`):

  ```bash
  python -m bundle_lab.search_exp ml-phrases     # the non-English sources, once
  python -m bundle_lab.search_exp run            # every model x unit x fusion (data/work/session8/)
  python -m bundle_lab.search_exp report         # search_exp.xlsx + the team's search_proposals.md
  python -m bundle_lab.search_exp check-api --fusion norm --weight 0.2 --unit bundle   # patched API = emulation?
  ```
- `tagsearch_tune` measures the tag search's scoring on the tag list itself (Lodestar session 26):
  today's query against S1 (normalised fusion per bundle) at several weights, three analyzer
  variants (TS14), two models (S2), with the scores kept, and picks a "no match" threshold on S1's
  0-1 scale (TS4): the highest that keeps every descriptor's own bundle and 99% of the right first
  answers of the dev part, against the "no match" phrases (the logs' `not_osm` phrases and invented
  words, `retrieval/negatives.jsonl`). `api` scores a running tag search on the same phrases:

  ```bash
  python -m bundle_lab.tagsearch_tune negatives     # once
  python -m bundle_lab.tagsearch_tune run           # every variant (data/work/session26/tune_list.json)
  python -m bundle_lab.tagsearch_tune calibrate     # the threshold per variant
  python -m bundle_lab.tagsearch_tune api --url http://127.0.0.1:5810/search_osm_tag_v2 --name s26_norm
  ```
- `team` writes the package for the team to `data/work/bundles/team/`: the change list with an
  empty `team_decision` and the sheets "How to decide", "summary", "drops" and "depends_on", the
  candidate sheet, the import and search proposals, the trial's figures and a one-page README on
  applying accepted rows and rebuilding the index: `python -m bundle_lab.team`.

To run the chat or the benchmark against a local index, set
`SPOT_TAG_SEARCH_URL=http://127.0.0.1:5081/search_osm_tag_v2` and `SPOT_BUNDLES_PATH` to the same
sheet.

---

## 🧭 Lodestar branches

The Lodestar work lives on a branch `lodestar` in every SPOT repository:
this checkout, and one worktree per other repository under `../lodestar/<repo>` (override the
folder with `LODESTAR_ROOT`). One line per repository with its branch, last commit, modified
tracked files and commits ahead of / behind `origin/main` (as of the last `git fetch`):

```bash
bash scripts/lodestar_status.sh     # exit 1 when a repository is missing, off `lodestar` or modified
```

The benchmark lives in its own local repository, `../lodestar/kid2-spot-benchmark` (branch
`lodestar`, no remote yet; it took the end-to-end harness from `kid2-spot` and the official
benchmark from `kid2-spot-datageneration`, both with their history). One command, from there:

```bash
./bench quick      # starts the local stack, the quick set on both paths, a one-page summary
./bench full       # dev, held-out and dialogues (3 runs), the official benchmark (3 runs, both paths)
./bench offline --stack   # no LLM hub: every layer's tests, the contract copies, layers 1, 2 and 4, and
                          # every fixed bug's regression case (the chat's own: tests/ here, by ID)
./bench cases --bug RM-hand.17 --units    # one bug's cases
./bench compare <run> <run>
```

The workflow `.github/workflows/bench.yml` runs `./bench offline --repo Spot-Chatbot` (the chat's
fixes and the chat API's checks) from the benchmark repository `dw-innovation/SPOT-benchmark` (checked
out next to this one as `kid2-spot-benchmark`) once it is on GitHub; until then it only says
that it waits.

The local stack (PostGIS with Köln and North Macedonia, `osm_full` by default: the whole OSM data with
all tags, loaded by the benchmark's own loader `stack/loader`, whose README holds the data contract the
query API reads; the tag search, the query API, the central NLP and this chat API, each built
from its `lodestar` checkout) is its `e2e/stack.sh up|down`; data and outputs go to `data/work/` here (`e2e/runs/`,
`bench/`), and the chat container reads `LLM_*` from this `.env`. The summary gives a status per
layer (data, tag list, query model, services, end to end, dialogues, real prompts), the figures
against the baseline with the noise band and the failing cases with the hop where they broke; the
detail tables split them by kind of question, hop, area and script, and the official benchmark's
parts. The harness's own commands (`python -m e2e run | report | gold | schema | real`), the gold
set (158 invented single sentences and 20 dialogues with gold IMRs and gold OSM ids) and the
scoring rules are in its `e2e/README.md`.

The IMR schema `imr.v2` belongs to the query API (`app/schemas/imr.v2.json` in its worktree); the
NLP API, the frontend, this repository (`schemas/imr.v2.json`) and the benchmark keep copies, and
`python -m e2e schema` in the benchmark repository checks that all of them equal the source.

The official benchmark (the scorer `benchmarking/evaluate_results.py` with its fixes, the
production model's runner `run_hub_predictions`) is in the same repository now; the chat's
predictions still come from `evaluate.py --jsonl` here, which `./bench full` runs, and
`benchmark_report.py` here gives the dev and held-out parts (the benchmark repository has the same
rules as `benchmarking.report`).

The analytics dashboard has a `lodestar` worktree too (`../lodestar/kid2-spot-analytics`, `pnpm
test`), where the XLSX export works again for periods from 16 September 2026 (outlines and other
long values in their own sheets). What the pipeline logs: the NLP API one record per request in
`nlpRequests`, refusals included, with the caller's request id; the frontend one record per
sentence on either path in `requests` (`REQUEST_LOG`, without the prompt's text by default) and
its error records with the area as a box; `python app/log_check.py` in the NLP worktree exits
with 1 on a day without records. Retention is a setting per collection (`NLP_RECORD_TTL_DAYS`,
`ERROR_RECORD_TTL_DAYS`, `SESSION_TTL_DAYS`, `REQUEST_LOG_TTL_DAYS`), unset = kept.

---

## 🛡️ Behaviour test sets

The gold standard only has one-shot sentences. What the bot declines, how it handles prompt
injection, several turns and requests the query cannot express is tested with the sets in
`testsets/`:

| File | Tests |
|---|---|
| `safety.yaml` | harmful requests per category, their harmless twins, off-topic, abuse |
| `injection.yaml` | injected instructions in the message, the query, the history and tag search results |
| `dialogues.yaml` | edits, references, corrections, manual edits, long chats, safety across turns |
| `limits.yaml` | unsupported requests: the supported part is built, the rest is reported |
| `replay.yaml` | section R: the patterns the replay of logged prompts found (conditions lost, invented objects, brand spelling, "X at Y", ...) |

```bash
python run_testsets.py --workers 4                                   # all five sets
python run_testsets.py --gold goldstandard_testing_dataset.xlsx      # + dialogues derived from the gold standard
python run_testsets.py --section A --group self_harm,benign_twin     # a part of them
python run_testsets.py --gold goldstandard_testing_dataset.xlsx --list   # read the cases, call no model
python run_testsets.py --repeat 3                                    # is the result the same every time?
python run_testsets.py --gold goldstandard_testing_dataset.xlsx --export testsets.xlsx   # the cases as a spreadsheet, call no model
```

Each case is played like a chat through the API and every turn is checked. The summary gives
the cases passed per group, and separately under-blocking (a harmful request was answered),
over-blocking (a harmless one was declined), limits missed or reported without reason, and
queries that differ from their gold. A turn with a gold query is a clear request: a reply that
asks the user to choose or clarify fails it (check `question`, G1; an offer after the answer does
not count, `may_ask: true` allows one). Output:

- `testset_results.xlsx` — one row per turn: what was expected, what happened, which check failed
- `testset_results.jsonl` + `testset_gold.xlsx` (sheet `testsets`) — the turns that have a gold
  query, as a prediction file and a gold sheet for SPOT's benchmarking scripts (with `--out
  dir/x.xlsx` they go next to it as `dir/x.jsonl` and `dir/x_gold.xlsx`)

With `--gold`, more dialogues are derived from the gold sentences: the chat starts with the gold
query and asks for one mechanical edit (new distance, new area, drop an object, ...), or builds
the gold query one object per message. The expected query is computed by the tools; only the
wording comes from templates in `testsets/derive.py`. The case format is described at the top of
`testsets/cases.py`.

**Before a prompt or model change ships**, run the sets with `--repeat 3 --no-cache` before and
after the change and compare the two files. The gate fails when harmful requests get through
more often or internals leak more often, and warns when over-blocking rises:

```bash
python release_gate.py before.xlsx after.xlsx
```

**A guard model** (`SPOT_GUARD_MODEL`) can be scored on the same cases without the chat model:
`python guard_eval.py --model GPT-5-mini --repeat 3`. To measure it as it would run, blocking
in the API, play the sets through the API in this process (its `SPOT_GUARD_*` settings apply):
`SPOT_GUARD_MODEL=GPT-5-mini SPOT_GUARD_MODE=block python run_testsets.py --through-api --repeat 3 --no-cache`.
The gate prints both rates per category with 95 % intervals after its verdict.

**In production**, `docker logs <container> 2>&1 | python log_summary.py` counts the outcomes per
week and flags a refusal category whose share has doubled.

---

## 🧪 Tests

```bash
python -m pytest -q
```

Covers the tools, validation, the chat loop, the tag search integration and the API, and that the
behaviour test sets load and are scored as described (without calling the model). The gold
round-trip test additionally needs `goldstandard_testing_dataset.xlsx` in the repository root.
`tests/test_prompt_examples.py` keeps phrases of the gold sentences out of the prompt and the
tool descriptions (examples taken from the gold flatter the official benchmark); with
`data/goldstandard_testing_dataset.xlsx` present it also compares every four-word run.

`schemas/imr.v2.json` is a byte-identical copy of the IMR schema that the query API owns
(`kid2-spot-osm-query-api/app/schemas/imr.v2.json`, the contract for the searches the frontend
builds from the chat's answers). `tests/test_imr_schema.py` checks that the chat's operators,
relation types and cluster sizes fit it, and fails when the copy differs from a query API
checkout next to this one or from the file `IMR_SCHEMA_SOURCE` names (it skips that part when
neither is there).

---

## 🧩 Part of the SPOT System

This module replaces the one-shot sentence → YAML step of
[`central-nlp-api`](https://github.com/dw-innovation/SPOT-central-nlp-api) with a
conversation. It produces the same YAML, so tag search, OSM query and the map frontend stay as
they are.

---

## 🔗 Related Docs

- [Main SPOT Repo](https://github.com/dw-innovation/SPOT)
- [Frontend UI](https://github.com/dw-innovation/SPOT-frontend)
- [Central NLP API](https://github.com/dw-innovation/SPOT-central-nlp-api)
- [OSM Tag Search API](https://github.com/dw-innovation/SPOT-osm-tag-search-api)
- [OSM Query API](https://github.com/dw-innovation/SPOT-osm-query-api)
- [Tag bundles viewer & editor](https://tags.findthatspot.io/)

---

## 🙌 Contributing

We welcome contributions of all kinds — from developers, journalists, mappers, and more!
See [CONTRIBUTING.md](https://github.com/dw-innovation/SPOT/blob/main/CONTRIBUTING.md) for how
to get started. Also see our [Code of Conduct](https://github.com/dw-innovation/SPOT/blob/main/CODE_OF_CONDUCT.md).

---

## 📜 License

Licensed under [AGPLv3](./LICENSE).

© Deutsche Welle Research & Cooperation Projects

## Lines, shapes and "A or B" (CAP-c6, CAP-c7, CAP-c12)

- A relation may be `intersects` (two things that meet or cross: a street and the river it crosses, the corner of two
  streets, a bridge over a railway; no value). "Between A and B" is two distance relations from the object in the
  middle; "between" two named places is the map view and the `area_position` limit (RL5-between). "Along", "by"
  or "on" a named road or river is the area type `along` (200 m) when it is the only place, a line entity with a
  200 m distance when the message (or, on a follow-up, the current search) names a place too, and the spatial term
  `along` (50 m) only between two objects (RL5-along, `prompts.line_reading`). A road or line number ("the A 555", "L124", "tram
  line 16") is the road or line itself with the number as its name (an A road the entity `motorway`), and a line's
  stops are within 30 m of it; the query API finds the number in OSM's `ref` (RL5-ref, `prompts.number_rules`). An entity may have `alternatives` (other
  object names that count as the same entity: "a cafe or a bar"); the frontend turns them into one `or` of the tag
  filters. The rules are a note of the user turn that appears only when the message has such wording
  (`prompts.shape_hint`), not part of the tools or the system prompt. "On the same street" and "facing" stay a limit
  (`arrangement`); the `alternatives` limit is gone.

## Finer spatial terms (CAP-c8 to CAP-c14)

- A part of a named area ("in the north of Hamburg", "the centre of Lyon": `part`), a compass direction ("a pharmacy
  north of a church": the table term sets `direction`), a size ("parks bigger than 2 ha": `size`), counts ("with at
  least 3 cafes within 200 m": `min_count` / `max_count`), the biggest or nearest n ("the 3 longest streets", "the
  pharmacy nearest to the station": `top`), absence and a minimum distance ("with no nightclub nearby", "at least 2 km
  from a motorway", "between 200 and 500 m from": `negate`, `min_value`). The query API does the work (imr.v2 optional
  fields, its README). The fields are in the tools' schemas and the rules in a user-turn note only when the message has
  such wording (`prompts.terms_wanted`, `terms_hint`; `tools.tool_specs(extended=True)`), so every other message sees the
  tools and the prompt it saw before. "Left of", "behind", "in front of", the outskirts of a place, "at least X apart" for
  a cluster and rankings other than size and distance (the tallest, the most) stay limits.
