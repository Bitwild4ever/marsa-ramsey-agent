<!--
{
  "name": "ramsey_literature",
  "handler": "ramsey_literature",
  "description": "Fetch REAL literature from the arXiv open API (no API key needed) and save it to disk with provenance. Use this instead of recalling methods from memory: abstracts are returned verbatim with an arXiv id, so any recipe you distill can be traced to a source.",
  "parameters": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "action": {"type": "string", "description": "search (default) / read / list."},
      "query": {"type": "string", "description": "For search: an arXiv query such as 'all:Ramsey number lower bound construction'. For read: an arXiv id."},
      "max_results": {"type": "integer", "description": "Number of results for search, 1-20 (default 5)."},
      "sort_by": {"type": "string", "description": "relevance (default) or recent."},
      "arxiv_id": {"type": "string", "description": "For read: arXiv id such as 2409.15709."}
    },
    "required": ["action"]
  }
}
-->

# Tool: ramsey_literature

## Why this tool exists
The single largest source of errors in this project has been **indirect inference**: recalled
formulas, misapplied necessary conditions, and paraphrased counts. Asking a model to "list
well-known constructive methods" from memory is precisely how that failure enters the loop.

Reading literature is not the problem — the problem is the **source**. Once the source is an
external, citable text, distillation becomes the same reliable chain this project already
depends on: *idea → code → verifier → registration*.

This tool fetches from the **arXiv open API**, which requires **no API key** and costs nothing.

## Actions

| action | what it does |
|---|---|
| `search` | query arXiv, return titles + **verbatim abstracts** with arXiv ids; saves each to disk |
| `read` | read a saved record (or fetch by id), returning the stored text and its provenance |
| `list` | list locally saved papers |

## The rule that makes this trustworthy
**Abstracts are returned verbatim, not summarised.** Do not paraphrase them into "the paper
says X" — quote the arXiv id and the text you actually received.

If a method you want does not appear in returned text, you **do not have it**. Fall back to
`record_failed_path` or to a deterministic family enumeration — never to recollection.

## How to use it in the loop
1. When local recipes stall, run `search` with a concrete query, e.g.
   `all:Ramsey lower bound circulant OR Cayley OR Paley`.
2. Read the returned abstracts. Extract only **executable** recipes: connection sets, group
   presentations, recursive rules, sampling procedures. Discard pure existence proofs.
3. Implement the recipe as code, then validate it on a **known anchor** before trusting it
   (e.g. `ramsey_enumerate_family` on `n=38` must give `exists`; `n=39` must give `none_exist`).
4. Only then register it with `ramsey_grow`, citing the arXiv id in the tool's `hints`.
5. If the recipe fails its anchor, record it with `record_failed_path` **including the arXiv id**,
   so the same paper is not re-mined next session.

## Network behaviour
- If arXiv is unreachable the tool returns `status: "network_error"` and states explicitly that
  external literature is unavailable this round. In that case **do not substitute recalled
  methods** — report the limitation instead.
