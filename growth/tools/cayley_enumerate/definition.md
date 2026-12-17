<!--
{
  "name": "cayley_enumerate",
  "handler": "cayley_enumerate",
  "description": "Exhaustively enumerate inverse-closed connection sets of a finite Cayley group and decide whether a valid (s,t)-colouring exists. Supports abelian groups via factors (prime-power decomposition) and non-abelian groups via group (e.g. D22, Z11:Z4).",
  "parameters": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "n": {
        "type": "integer",
        "description": "Number of vertices (the group order)."
      },
      "factors": {
        "type": "array",
        "items": {
          "type": "integer"
        },
        "description": "Prime-power decomposition of an abelian group, e.g. [11,2,2] for Z_11 x Z_2 x Z_2, or [33] for Z_33."
      },
      "group": {
        "type": "string",
        "description": "Optional named group instead of factors, e.g. 'cyclic', 'Z11xZ2xZ2', 'D22', 'Z11:Z4', 'abelian:11,2,2'."
      },
      "s": {
        "type": "integer",
        "description": "Red clique size (default 5)."
      },
      "t": {
        "type": "integer",
        "description": "Blue clique size (default 5)."
      },
      "limit": {
        "type": "integer",
        "description": "Skip if the space exceeds this many members."
      },
      "stop_at_first": {
        "type": "boolean",
        "description": "Stop at the first solution (default true). Set false to count all solutions."
      }
    },
    "required": ["n"]
  }
}
-->

# Tool: cayley_enumerate

Exhaustively enumerate inverse-closed connection sets of a finite Cayley group and decide whether a valid (s,t)-colouring exists. Supports abelian groups via `factors` and non-abelian groups via `group` (e.g. `D22`, `Z11:Z4`).

## Provenance
- 这个工具是 agent 自己在运行中写出来并注册的；后端其后被升级为 `marsa.cayley` 精确引擎。
- 来源项目：`ramsey_agent_run`
- 注册前已通过它自己的测试；测试不通过则不会被注册。

## Usage Hint
- Backed by the precomputed atom-mask engine. Measured example: `Z11:Z4` n=44 (4,194,304 masks) completes in ~3s (~1.4M masks/s); the original implementation self-reported ~8k masks/s on a different workload, so treat "roughly two orders of magnitude faster" as indicative rather than a matched benchmark.
- Pass `limit` to guard against launching a huge space in a single call; spaces above the limit return skipped=true.
- Supports non-abelian groups via `group` (e.g. `D22`, `Z11:Z4`) in addition to abelian `factors`.
- Validated anchors: Z_30 (5,5) exists; Z_33 (4,6) exactly 10 solutions; Z_34 (4,6) none; Z_28 (5,5) count matches engine; abelian_groups(44) correct; D_10 (4,5) runs.
- Returns a dict with solutions_found, checked, elapsed_seconds, witness_connection_set, free_parameters, space_size.
