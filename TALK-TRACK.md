# Interview Talk Track — REA (Reverse Engineer Anything)

Three worked examples, all run for real on 2026-11-26, all verified against raw tool output.
Reports: `crash-trace/REPORT.md`, `release-audit/REPORT.md`, `agent-env/REPORT.md` (this folder).

## The 20-second framing (use anywhere)

"REA is an MCP server + CLI that orchestrates the classic reverse-engineering engines —
Ghidra, Hopper, IDA, JADX — behind one interface, so an AI agent can do evidence-based
binary analysis. Every conclusion comes back as an Evidence record that separates what was
*observed* in the artifact from what was *inferred*. I set it up with Ghidra 12.2 and a
JDK 25 runtime and ran three of its guided workflows end to end."

---

## 1. Crash tracing

**The story (60 seconds)**
"I built a level loader with a three-deep call chain — main, load_level, parse_header —
where a malformed input file causes a NULL dereference. It segfaults: signal 11, fault
address zero. Ground truth came from a ptrace supervisor I'd written, resolved with
addr2line. Then I gave REA only the binary. Its decompilation of parse_header showed the
unchecked dereference as the function's first statement, its load_level decompilation
showed the buffer *was* null-checked but the section pointer wasn't, and its static call
chain matched the runtime chain exactly — REA's call sites sat five bytes before the
captured return addresses, which is precisely where the call instructions are."

**Numbers to quote**
- Signal 11, fault address 0x0, RIP inside parse_header (level_loader.c:61 equivalent)
- REA evidence IDs for both decompilations and both reference queries
- Call sites 0x4015a4 / 0x401524 vs runtime returns 0x4015a9 / 0x401529 — 5-byte offset

**If they push**
- *"Why not just use gdb?"* — "You would, in production. gdb wasn't installable in that
  sandbox and core dumps were blocked, which is exactly the situation REA is for: a
  customer's binary, a crash report, no live debugger. Static evidence got us to the
  same function and the same line of logic. REA's own debug-with-gdb failed cleanly with
  ENOENT and I documented that rather than hiding it."
- *"Does it work stripped?"* — "You keep addresses and the decompiled logic; you lose
  the names. The workflow degrades, it doesn't die — that's example 2's territory."

## 2. Release exposure audit

**The story (60 seconds)**
"I audited a shipped native binary two ways: as-built and stripped, plus a third variant
with a separate .debug file sitting beside it. REA's audit-release-exposure is a
packaging-level check — source maps, debug companions, Go/Rust metadata — and its one
real catch was the classic mistake: the stripped binary alone passed, but ship the
.debug companion next to it and the audit flags it exposed, medium severity, naming the
file. Then I went below the audit with REA's inspect, search and decompile: unstripped,
it recovered the function by name, the absolute build path, and the full compiler flags
from DWARF. Stripping removed the names and the DWARF — but the marker string survived
at the exact same address in both binaries, and decompiling the stripped binary still
produced the complete damage formula. Only the labels were gone."

**Numbers to quote**
- Audit: 15 checks; stripped+companion flips `native.debug_companions` to exposed/medium
- Strings: 81 unstripped → 40 stripped; marker string at 0x102008 in *both*
- Binary size 17,592 B → 14,472 B after strip — same BuildID

**If they push**
- *"So is the audit useless?"* — "No — it's scoped. It answers 'did I ship debug material
  alongside the artifact', not 'what's inside the ELF'. Knowing a tool's blind spot and
  layering inspect/search/decompile under it is the actual skill. Its 'no exposure'
  verdict says *in assessed checks*, and 3 checks were not_assessed — I read the scope,
  I don't just quote the green tick."
- *"How do you actually protect IP in a native release?"* — "Strip, keep debug files in
  a private symbol server, never ship companions, and assume strings and logic are
  recoverable regardless — so no secrets in the binary, ever. The marker string at the
  same address in both builds is the memorable proof."

## 3. Building an agent / RL environment

**The story (60 seconds)**
"REA can turn a captured application into a sandboxed environment an agent can be
trained or evaluated against. I wrote a tiny notes API, captured seven real HTTP
exchanges into a HAR, and ran environment-build. It projected four tools from the
traffic — two reads, two writes — derived the state model, and then did the interesting
thing: it served the two reads, one answered from derived state, one by replaying the
recording, and it *withheld both writes*, with reason codes — 'no-observation' for the
create, 'no-state-target' for the delete — because the capture never proved what those
writes changed. I served the environment over MCP and called it with curl: the responses
came back with provenance tags, 'source: state' and 'source: recording', matching the
build's predictions exactly. Three attempts to get the writes served, including
following REA's own hint literally, still withheld them — and that's in my report as an
open limitation, not airbrushed out."

**Numbers to quote**
- 7 HAR entries → 4 projected tools → 2 served (1 state, 1 replay), 2 withheld
- State evidence ID ev_b35e1a90…
- Served at an MCP endpoint; tools/list returned exactly the 2 read tools

**If they push**
- *"Why is withholding writes a feature?"* — "Because an RL environment that lets an
  agent perform writes whose effects were never observed is teaching it fiction. Fail-
  closed: the environment only promises behaviour the evidence supports. That's the
  same evidence discipline as the other two workflows — observation vs inference,
  enforced by the tooling."
- *"What would you do next?"* — "Capture with a real browser session so state
  transitions are observable end-to-end, then run environment-compare: probe the live
  app and the environment with the same call sequences and measure agreement per step.
  That's the evaluation loop you'd want before trusting it for training."

---

## Closing line (ties it together)

"All three workflows share one design idea I keep coming back to: the tool refuses to
blur observed and inferred. In testing terms — and my background is QA and DevOps — that's
the difference between a test report and a rumour. It's why I'd trust it in a pipeline:
crash triage on customer binaries, a release gate that fails when debug material ships,
and agent environments that only serve behaviour they've actually seen."
