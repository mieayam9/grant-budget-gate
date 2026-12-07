# Local verification

- Python 3.12.16, GenLayer Test 0.30.2, GenVM bundle v0.6.0-rc19.
- **26 Direct Mode tests passed** with mocked HTTP, including direct validator
  reruns, budget identity and revision binding, numeric corner cases, and
  invalid or unavailable evidence.
- **GenVM AST lint passed** (three checks). The ABI included here was generated
  by the pinned SDK.
- **Five finalized transactions in private GLSim**: deployment, an unavailable
  document that left the round open, a cap-violating rejection, opening the
  next round, and a corrected approval that did not alter revision 1. The
  harness verifies successful execution, finalization and state. GLSim uses
  simulated nodes with one HTTP mock profile per transaction.
- GLSim IDs and contract addresses are synthetic and have no explorer entries.
- Studio Dev verified both rejection and approval on separate instances; see `STUDIO-EVIDENCE.md`.
- The URL input bound changed from the draft so the Studio fixture fits;
  Direct Mode and GLSim were rerun on the exact deployed source.
