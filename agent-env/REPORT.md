# REA Worked Example 3 — Building an Agent (RL) Environment from a Capture

**Scenario (3 lines):** A tiny self-written notes JSON API (`app.py`, Python `http.server`) was run on
localhost and driven through real create/read/delete interactions, recorded as a genuine HAR.
`rea environment-build` turned that HAR into an agent environment bundle — manifest, derived state,
and a per-tool coverage verdict — with no live app involved afterwards.
The bundle was then served with `rea environment-serve` and answered real MCP tool calls over HTTP.

REA version: `rea-agents@6.10.1` (`~/workspace/rea-test/node_modules/.bin/rea`).

## Exact commands run

```bash
# 1. Target app (own code) on 127.0.0.1:8931
python3 app.py

# 2. Real capture: capture.py performs actual http.client exchanges against the
#    live app and writes HAR 1.2 from the measured timings/sizes/bodies
python3 capture.py            # -> capture.har, 7 entries

# 3. Build the environment (offline, from the HAR alone)
rea environment-build capture.har bundle --name notes-env
#    -> env-build-output.txt (full output kept in this folder)

# 4. Serve the built environment (manifest + parent capture Evidence from the bundle)
rea environment-serve bundle/envs/notes-env/manifest.json \
    --evidence bundle/envs/notes-env/evidence.json --host 127.0.0.1 --port 8932

# 5. Real MCP calls against http://127.0.0.1:8932/mcp (curl, streamable HTTP):
#    initialize -> notifications/initialized -> tools/list -> tools/call get_notes
#    -> tools/call get_notes_by_id {"id":"1"}   (raw outputs: serve-*.txt)
```

Two follow-up builds were run to probe the write-withholding rules (see below):
`capture-v2.py`/`capture-v2.har` → `bundle-v2` (each POST immediately read back by id;
the DELETE target read by id first), and `app-v3.py`/`capture-v3.har` → `bundle-v3`
(same scenario, collection returned as a bare JSON array instead of `{"notes": [...]}`).

## What the capture contains

7 real exchanges (v1): `GET /notes` (empty) → `POST /notes` ×2 (201) → `GET /notes`
→ `GET /notes/1` → `DELETE /notes/2` → `GET /notes`. HAR entries carry the actual
timestamps, measured durations and response bytes from those live requests;
nothing was hand-written into the HAR after the fact.

## What the environment contains

- **Manifest** (Evidence `ev_82b87efeb611e56a691aad95e064a551f9847b561673e61606c7771a05a324c1`),
  projected from capture Evidence `ev_a808bd90…` with the four default template rules
  (`after-uid-literal`, `opaque-token`, `sibling-variance`, `prefix-variance`). 4 tools:
  | tool | method / path | notes |
  |---|---|---|
  | `get_notes` | `GET /notes` | records 0, 3, 6; status 200 |
  | `get_notes_by_id` | `GET /notes/{numeric}` | `id` param inferred (numeric rule), observed `1` |
  | `post_notes` | `POST /notes` | body shape `{title: string, body: string}`, status 201 |
  | `delete_notes_by_id` | `DELETE /notes/{numeric}` | observed `2`, status 200 |
- **Derived state**: build reported `state: served: true`, state Evidence
  `ev_b35e1a9069d355c14a6ab1880eede07fd33da2967128d2dff3fd371d8d464d17`. The state is not a
  separate file in the bundle; the server re-derives it at startup from the capture + manifest.
- **Bundle** (`bundle/`): `README.md`, `envs/notes-env/{env.toml, Dockerfile, manifest.json,
  evidence.json}`, `tasks/smoke.json`, `artifacts/check_notes-env/verify.py` — an agentenv
  bundle whose suggested next step is `agent-env run <bundle>` (not run here; it needs Docker).

## Answer vs replay vs withheld — the actual build verdict (v1)

From `env-build-output.txt`, `tool_count: 2` of 4 tools served:

- **Answered from state: 1 read** — `get_notes`. Coverage: `reads.state: 1`.
- **Answered by replay: 1 read** — `get_notes_by_id`, reason `"no-init-recording"`:
  the state has no initialised item view for it, so calls replay the retained recording.
- **Writes served: 0. Writes withheld: 2**, with REA's own reasons:
  - `post_notes` — effect `document`, reason `no-observation`: *"Nothing showed the entity or
    document this write changed. Read a created entity back by id right after the write…"*
  - `delete_notes_by_id` — effect `none`, reason `no-state-target`: *"The write could not be
    linked to a modelled state target…"*

## Did the served environment answer a real call? Yes

`rea environment-serve` listened on `http://127.0.0.1:8932/mcp` (serverInfo name
`127-0-0-1-8931`, version 6.10.1). Raw request/response files are kept as `serve-*.txt`.

- `tools/list` returned **exactly the 2 read tools** — the withheld writes are not even
  listed, matching the build coverage.
- `tools/call get_notes {}` → `200`, body `{"notes": []}`, with provenance
  `"state": {"source": "state", "view": "document", "path": "/notes"}` — answered from the
  derived state, citing backing record ordinal 0.
- `tools/call get_notes_by_id {"id":"1"}` → `200`, body
  `{"id":1,"title":"Shopping list","body":"eggs, spinach, coffee"}`, with provenance
  `"state": {"source": "recording", "reason": "no-init-recording"}` and
  `"replay": {"record_ordinal": 4, "exact_match": true}` — a replay, exactly as the build predicted.

The server was stopped after the test; the target app was stopped too.

## Honest limitations

- **The writes were never served, in three attempts.** v2 followed REA's own hint literally
  (read-back-by-id immediately after each POST; item read before DELETE) and produced the
  *identical* verdicts and reason codes. v3 (bare-array collection) was strictly worse:
  `reads.state` dropped to 0 (both reads replay-only) and both writes became `no-state-target`.
  So the wrapped `{"notes": [...]}` shape is what let the collection state derive at all, but
  this toy API's shapes never satisfied REA's state-linking for mutations. Why exactly the
  by-id read-backs did not count as "observation" for `post_notes` was not determined — the
  report records the reason codes REA emitted, not a guessed mechanism.
- The derived state answered `get_notes` with the capture's *initial* observed document
  (`{"notes": []}`, record 0), i.e. state here is a snapshot the capture observed, not a
  simulation of the app's transitions — consistent with the bundle README's own warning that
  this is neither emulation nor a model of the app's state transitions.
- `agent-env run` (the bundle's Docker-based smoke path) was **not** run; the served
  environment was exercised directly via `rea environment-serve` + curl instead.
- Capture method note: no browser/mitmproxy was used. The HAR was constructed by
  `capture.py` from real `http.client` exchanges it actually performed (the task-sanctioned
  fallback); timings are wall-clock per exchange, with `send`/`receive` sub-timings recorded
  as 0 and the total carried in `wait`.
- Everything ran on loopback against my own throwaway app. No third-party service was captured.

## Files in this folder

`app.py`, `app-v3.py` (targets) · `capture.py`, `capture-v2.py`, `capture-v3.py` (drivers) ·
`capture.har`, `capture-v2.har`, `capture-v3.har` · `env-build*-output.txt` (full build logs) ·
`bundle/`, `bundle-v2/`, `bundle-v3/` (exported environments) · `serve.log`, `serve-*.txt`
(serve startup log + raw MCP responses) · this report.
