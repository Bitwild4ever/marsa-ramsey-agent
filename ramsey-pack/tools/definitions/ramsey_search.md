<!--
{
  "name": "ramsey_search",
  "handler": "ramsey_search",
  "description": "Run one bounded local-search attempt at a Ramsey-style construction. Returns the best violation count and the best graph6 found (even when unsolved), independently verifying any zero-violation claim. Accepts a warm-start graph6 or an (n-1)-vertex verified base graph to extend.",
  "parameters": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "n": {"type": "integer", "description": "Number of vertices to attempt."},
      "s": {"type": "integer", "description": "Red clique size to avoid (default 5)."},
      "t": {"type": "integer", "description": "Blue clique size to avoid (default 5)."},
      "operator": {"type": "string", "enum": ["sa", "tabu", "tabu_focus", "tabu_sample", "tabu_violation"], "description": "Which search operator to use. tabu_focus is the strongest general default; tabu_violation is competitive on larger n."},
      "budget_seconds": {"type": "number", "description": "Wall-clock budget for this attempt (0.1 to 600). Fixed budget is what makes different attempts comparable."},
      "seed": {"type": "integer", "description": "Random seed. Run several seeds before drawing conclusions: on these instances a single seed can differ from another by nearly 2x."},
      "init_graph6": {"type": "string", "description": "Optional warm-start colouring on n vertices as graph6 (e.g. a previous unsolved best graph)."},
      "extend_from": {"type": "string", "description": "Optional verified (s,t)-colouring on n-1 vertices as graph6. Adds vertex n and searches ONLY the n-1 new incident edges (base graph frozen)."}
    },
    "required": ["n"]
  }
}
-->

# Tool: ramsey_search

## Usage Hint
- Use this tool to make **progress measurements**: how low can the violation count be pushed at a given `n` within a fixed budget.
- Use it when you need a candidate construction to hand to `ramsey_verify_construction`.
- Use it when comparing two search strategies on equal footing (same `n`, same `budget_seconds`, several `seed` values).

## What it does
Runs a local search that repeatedly flips edge colours to reduce the number of monochromatic cliques. Two facts matter:

1. **The budget is wall-clock, not step count.** Different operators have per-step costs that differ by two orders of magnitude, so a step budget would silently favour the cheap operator.
2. **A claimed success is re-checked.** If the search reports zero violations, this tool immediately re-verifies the graph with the independent checker. `passed` is true only if that check agrees.

## Returned fields
- `violations`: best violation count reached (0 means a valid construction was found).
- `init_violations`: violation count of the random starting point.
- `graph6`: the best colouring found, returned even when unsolved (feed it back via `init_graph6`, or verify it when solved).
- `init_from`, `active_edges`: whether the run started from `random` / `graph6` / `extend`, and how many edges were free in extension mode.
- `independent_verification`: whether the checker confirmed the search's claim.
- `steps`, `elapsed_seconds`: effort actually spent.
- `conclusion`: plain-language reading of the outcome.

## Interpretation
- `overall_verdict = "solved"` ⇒ a valid construction exists at this `n`; `R(s,t) > n` follows once `ramsey_verify_construction` confirms it.
- `overall_verdict = "unsolved"` ⇒ **only** that this budget was insufficient. It is **not** evidence that no construction exists.
- `overall_verdict = "verification_failed"` ⇒ the search misreported. Treat that operator's output as unreliable and report the discrepancy.

## Notes
- Prefer several seeds and compare the mean, not the single best result.
- For small `n`, `ramsey_enumerate_family` gives a decision instead of a best effort; prefer it there.
- To attack an open target `n` from a known valid colouring on `n-1` (e.g. 42→43), pass `extend_from` with the verified base graph6: only the new vertex's incident edges become variables.
