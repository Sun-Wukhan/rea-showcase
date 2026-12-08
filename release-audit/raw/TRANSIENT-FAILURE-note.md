# Transient failure record (kept for honesty — the original error output was overwritten by the retry)

During this worked example, exactly one command failed on its first attempt:

```bash
rea search release-stripped/game-native ".*" --mode regex --format json
# exit code 1; stdout contained a REA error envelope instead of results:
# {"error":"Analysis failed","code":"execution_failure","category":"execution_failure",
#  "message":"The ghidra provider could not complete search_strings, and REA did not classify the failure...",
#  "retryable":false, ...}
```

Context: the identical inventory search on the unstripped binary succeeded immediately before,
and literal `search`, `inspect`, and `decompile` on the same stripped binary all succeeded
minutes earlier — so the Ghidra provider was functional; this was a one-off provider failure
on that single broad request.

Resolution: re-ran the inventory on the stripped binary with regex pattern `"."`
(matches every non-empty string — same inventory for this purpose). It succeeded:
40 strings, evidence `ev_6d5317f0e8e9ca78b6e7129534b78570464c4d199819a6ce8d23ef874a605084`,
saved as `raw/strings-all-stripped.json`.

The failed attempt's JSON was overwritten by the retry's output file, so the error text
above is transcribed from the terminal output captured during the session, not from a
preserved file. This note is the preserved record.
