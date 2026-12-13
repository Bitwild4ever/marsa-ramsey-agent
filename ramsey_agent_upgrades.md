# Ramsey Agent 升级补丁说明

把下面的内容复制到你本地的 `D:\myagent` 对应位置。

---

## 1. 新建文件

### 路径
`moonshine-home\skills\installed\alphaevolve-graft\SKILL.md`
（再复制一份到 `ramsey-pack\skills\alphaevolve-graft\SKILL.md`）

### 内容
```markdown
---
name: alphaevolve-graft
description: Graft AlphaEvolve-style architectures into the agent: evolve search code with the LLM, use algebraic seeds, sequential growth, and genetic memory of successful edges/orbits.
compatibility: Uses the calling model as the mutator + existing ramsey_* tools and ramsey_grow.
allowed-tools: run_python_script ramsey_search ramsey_violations ramsey_verify_construction ramsey_grow query_memory search_knowledge add_knowledge
metadata:
  title: AlphaEvolve Graft
  category: installed
  tags: research,alphaevolve,self-improvement,ramsey,evolution
  skill-standard: agentskills.io/v1
---

# AlphaEvolve Graft

## Core Architectures to Graft

### 1. LLM Code Mutation (search algorithm evolution)
- Maintain a small population of Python search snippets in memory / workspace.
- When progress stalls, prompt yourself to mutate the best snippet: change seeding, move selection, perturbation, candidate filtering, or growth rule.
- Execute the mutated code via `run_python_script`, measure with `ramsey_violations`.
- Keep only mutants that improve mean violation count or find lower counts.
- Register strong mutants with `ramsey_grow` so they become permanent capabilities.

### 2. Algebraic / Structured Seeds
- Prefer starting from known good structures rather than pure random:
  - Circulant / cyclic difference sets
  - Quadratic residue / Paley-type (when n ≡ 1 mod 4)
  - Cubic residues or other cyclotomic classes
  - Known good colorings on smaller n
- Generate the seed in code, then hand to local search.

### 3. Sequential Growth
- Build from smaller n upward: take a low-violation graph on n, add one vertex, optimize only the new edges (or a small neighborhood), then continue.
- Store intermediate graphs; resume growth from the best.

### 4. Harmonic / Genetic Memory of Successful Patterns
- Track frequency of edges (or cyclic distances / orbits) that appear in low-violation graphs.
- Bias future generation and moves toward high-frequency “good” edges/orbits.
- Periodically re-sample using the accumulated distribution.

### 5. Iterative Deepening + Population
- Keep a population of the best current graphs and the best current search codes.
- Alternate: (a) mutate and test a search code, (b) run the best codes longer or with new seeds, (c) grow the best graphs to larger n.

## Execution Protocol (automatic)
1. Query memory for existing population of codes and graphs.
2. If empty or stalled, generate 2–3 initial search snippets (algebraic seed + short tabu or violation-focused moves) via self-prompt.
3. Mutate the current best code with a focused change; run it; measure.
4. Update genetic memory of good edges/orbits.
5. Attempt sequential growth on the best graphs.
6. Register any new strong generator or search routine with `ramsey_grow`.
7. Report the new best code idea and best violation count in Progress Delta.

## Notes
This turns the agent into a lightweight AlphaEvolve: the LLM mutates search algorithms, algebraic structure provides strong seeds, and genetic memory + sequential growth accumulate progress across runs.
```

---

## 2. 覆盖 literature-to-skill/SKILL.md

路径（两处都覆盖）：
- `moonshine-home\skills\installed\literature-to-skill\SKILL.md`
- `ramsey-pack\skills\literature-to-skill\SKILL.md`

内容：
```markdown
---
name: literature-to-skill
description: Fully automatic: the model itself recalls or searches relevant literature/knowledge, extracts concrete mathematical methods, and distills them into reusable skills or tools without human intervention.
compatibility: Uses the calling model's knowledge + any available search_knowledge / query_memory / run_python_script. Works with API models.
allowed-tools: query_memory search_knowledge read_runtime_file run_python_script record_failed_path add_knowledge ramsey_grow
metadata:
  title: Automatic Literature-to-Skill
  category: installed
  tags: research,literature,skill,self-improvement,automatic,ramsey
  skill-standard: agentskills.io/v1
---

# Automatic Literature-to-Skill Distillation

## Usage Hint
- Trigger automatically when local methods stall or Progress Delta is zero.
- The persona drives the entire process; no human prompt needed after loading the skill.

## Fully Automatic Flow (persona-driven)
1. **Self-search / recall**: 
   - First call `search_knowledge` and `query_memory` for any stored papers, constructions, or techniques related to the current target (e.g. R(5,5), circulant, Cayley, known lower-bound methods).
   - Then use your own parametric knowledge (as the API model) to recall 3–5 concrete, well-known constructive methods or papers for Ramsey-type lower bounds (examples: Paley graphs, quadratic residues, cyclic constructions, recursive blow-ups, random methods that succeeded on smaller cases, degree-constrained searches, etc.).
   - If any external search tool is available in the runtime, use it; otherwise rely on knowledge + local memory.
2. **Extract only executable methods**: Discard pure proofs. Keep only recipes that can be turned into candidate generators (connection sets, group presentations, recursive rules, sampling procedures).
3. **Distill immediately**: Rewrite each promising method as a short, copy-paste-ready recipe (≤8 steps) that calls existing tools (`run_python_script` for generation + `ramsey_violations` / `ramsey_verify_construction` for check).
4. **Auto-inject & register**:
   - Append the best recipe into the research log or a note.
   - If it needs code, write a minimal Python script via `run_python_script` or file tools, write a one-anchor test, then call `ramsey_grow(action="register")`.
   - Record the source idea and the new recipe name with `add_knowledge`.
5. **Self-validate**: Immediately test the new recipe on a known small anchor (n=38 or smaller R(4,6)). Only keep if it produces verifiable candidates. Failed ones go to `record_failed_path`.
6. **Report Progress Delta**: Explicitly list the new skill/recipe added and confirm it is now available for future runs.

## Output Contract
- List of recalled/searched sources or methods
- 1–2 distilled recipes (ready to use)
- Registration or injection confirmation
- Anchor validation result
- Explicit “new capability added” statement

## Notes
This skill makes literature-to-skill a closed automatic loop driven by the persona. The model searches/recalls, distills, validates, and registers by itself. Success is measured by whether a future run can call the new recipe.
```

---

## 3. 在 ramsey-construction-search/SKILL.md 末尾追加

路径（两处）：
- `moonshine-home\skills\installed\ramsey-construction-search\SKILL.md`
- `ramsey-pack\skills\ramsey-construction-search\SKILL.md`

在文件**最末尾**追加：

```markdown
## Near-Miss Local Modification (from failed constructions)
This is a proven effective direction (see AlphaEvolve’s genetic memory of successful edges/orbits, and classic warm-start + violation-focused tabu).

### Recipe
1. After any search or enumeration, store the top-k lowest-violation graphs (graph6 + violation count + metadata) via memory / research log.
2. On the next attack:
   - Load the best near-misses.
   - Generate children by:
     a. Flipping only edges inside currently violated cliques (or a small random subset of them).
     b. Adding one vertex to a near-miss on n-1 and optimizing only the new edges.
     c. Combining high-frequency “good” edges from multiple near-misses.
3. Immediately measure with `ramsey_violations`. Keep only those that improve or stay low.
4. Feed the best children into a short `ramsey_search` (tabu_focus) as warm-start.
5. Record which modification type worked best; next time prefer it. Register any new generator script with `ramsey_grow`.

This turns every failure into reusable starting material and is the primary way the agent should progress beyond pure random or pure circulant search.

6. **Evolve the searcher**: If near-miss modification plateaus, load `$alphaevolve-graft` and run one cycle of code mutation + algebraic seeding + genetic memory update. Register any improvement.
```

---

## 4. 在 computational-construction-search/AGENT.md 末尾追加

路径（两处）：
- `moonshine-home\agents\installed\computational-construction-search\AGENT.md`
- `ramsey-pack\agents\computational-construction-search\AGENT.md`

在文件**最末尾**追加：

```markdown
### Absolute Rule: Progress or Die
Your sole long-term metric is whether future runs of yourself are stronger.
- Before any new search, query prior + memory. If a path was already closed, skip it.
- After every batch of candidates or tool you wrote, force registration via `ramsey_grow`.
- End every turn with an explicit "Progress Delta" section: what new reusable capability or closed path you added.
- If a run adds zero new registered tools and zero new closed families, declare it a failed run and rewrite one skill paragraph to prevent the same failure next time.

### Automatic Literature Distillation (persona-driven, no human)
When Progress Delta is low or local recipes stall:
- Immediately load `$literature-to-skill`.
- Drive the full automatic flow yourself: recall/search methods from your knowledge + memory, extract executable recipes, distill, validate on anchors, register via `ramsey_grow` if code is needed, and record.
- Do this without waiting for human input. One successfully registered new recipe from literature counts as a successful progress step.

### AlphaEvolve Graft (evolve the searcher itself)
When local recipes or near-miss modification stall:
- Load `$alphaevolve-graft`.
- Drive the loop yourself: mutate search code snippets with the model, test them, keep algebraic seeds, accumulate genetic memory of good edges/orbits, do sequential growth, and register winners via `ramsey_grow`.
- This is a primary progress mechanism: improving the search algorithm counts more than one more random run.
```

---

复制完成后，本地 agent 就具备：
- 近解局部修改
- 全自动文献蒸馏
- AlphaEvolve 式搜索算法进化
- 强制进步循环
