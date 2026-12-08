# notes-env-v3

An agent environment exported by REA from one retained web network capture.
Every tool answers from the state that capture observed or from a recorded
exchange; nothing here runs the captured application.

The bundle contains captured application content. Exported files use mode
0600 on POSIX; Windows retains inherited ACLs, so choose a private destination
if that content requires restricted access.

## Provenance

- Capture artifact SHA-256: `5ade3f008236e881a7406766e2477b99e7504392ad198aa0e3531451db2088f4`
- Capture Evidence (the manifest's parent): `ev_1bf08dfcb26c24d5bec90c30aae4efb5501000ee454b5a7ecfa47c48308d9ae0`
- Manifest Evidence: `ev_1bac67793a34b12fa05e5a356ecfd1a6663a3793af6a1c45dc53c00b2100feaf`
- Manifest view digest: `e2a0ba57329d83730cae2bed2ba74268a7ddf7963c5e9f167ea58414e9d2e2af`
- Primary origin: `http://127.0.0.1:8931`
- Tools: 2
- State: `ev_5f32ebd81fe61e16ee30d486e7481760eb74c1df8238c7f1f056dc1fb7d56fc1`, derived from the capture
- Serving CLI: `rea-agents@6.10.1` from the npm registry

## What the environment serves

`envs/notes-env-v3/` builds an image that runs `rea environment-serve` on the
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
`ev_5f32ebd81fe61e16ee30d486e7481760eb74c1df8238c7f1f056dc1fb7d56fc1`, and the server serves 2 of the manifest's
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
`artifacts/check_notes-env-v3/verify.py` against its MCP endpoint: it lists
the tools and checks the count equals 2, and calls `get_notes` without arguments and checks the call succeeds with `status` 200, the status of record 0 its answer carries.
The run needs Docker; the first run also builds the runner's own infrastructure.

## Rights

The recorded content in `evidence.json` belongs to the captured application.
Do not publish this bundle without the rights to that content.
