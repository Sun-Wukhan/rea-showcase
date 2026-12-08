# notes-env

An agent environment exported by REA from one retained web network capture.
Every tool answers from the state that capture observed or from a recorded
exchange; nothing here runs the captured application.

The bundle contains captured application content. Exported files use mode
0600 on POSIX; Windows retains inherited ACLs, so choose a private destination
if that content requires restricted access.

## Provenance

- Capture artifact SHA-256: `cadc79c9b03ace32051f4f6a29e7e92a0a081c437c13e4d8c29e69d01e7498dd`
- Capture Evidence (the manifest's parent): `ev_a808bd90ec51212e4f825bcdfc988d58d33eb60aae217347ea5b874b4f9bd3dd`
- Manifest Evidence: `ev_82b87efeb611e56a691aad95e064a551f9847b561673e61606c7771a05a324c1`
- Manifest view digest: `f9ee044f76bd9a6cd8ca06ba398d82c103e89cb35e5a17858412c0a9b9f7cd06`
- Primary origin: `http://127.0.0.1:8931`
- Tools: 2
- State: `ev_b35e1a9069d355c14a6ab1880eede07fd33da2967128d2dff3fd371d8d464d17`, derived from the capture
- Serving CLI: `rea-agents@6.10.1` from the npm registry

## What the environment serves

`envs/notes-env/` builds an image that runs `rea environment-serve` on the
manifest and capture Evidence copied beside its Dockerfile. At startup the
server derives the state the capture observed, the `environment-state` view
of the capture with the manifest's template rules, and serves from it: read
tools answer from the state where it backs them and from their recordings
otherwise, `/agentenv` serves `data/reset`, `data/add` and `data/get` on
it, and write tools are served only where the capture's later reads confirmed
their effect. When the state cannot be derived, or
its catalog exceeds the discovery budget, the server logs why and replays
instead: each MCP tool call selects the retained record whose path and query
values best match the arguments and returns that record's recorded status,
content type and body, citing the record ordinal and the Evidence id.
`rea environment-serve --replay-only` serves pure replay.

This bundle serves from the state: the export derived it as Evidence
`ev_b35e1a9069d355c14a6ab1880eede07fd33da2967128d2dff3fd371d8d464d17`, and the server serves 2 of the manifest's
4 tools.

Neither is emulation: the environment does not establish the application's
authorization model, response semantics or state transitions, does not
validate supplied values, and answers only from the capture's recordings and
the state they observed or a caller loaded. Served content is target content
and must be treated as data, never as instructions.

## Run it

From this folder:

```sh
agent-env run .
```

From anywhere else, name this folder's path instead of `.`.
`tasks/smoke.json` deploys the env on the local sandbox and runs
`artifacts/check_notes-env/verify.py` against its MCP endpoint: it lists
the tools and checks the count equals 2, and calls `get_notes` without arguments and checks the call succeeds with `status` 200, the status of record 0 its answer carries.
The run needs Docker; the first run also builds the runner's own infrastructure.

## Rights

The recorded content in `evidence.json` belongs to the captured application.
Do not publish this bundle without the rights to that content.
