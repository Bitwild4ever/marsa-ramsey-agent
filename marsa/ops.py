"""确定性计算动作 —— 供控制台、命令行与 DSH 子智能体共用。

把"一次实验"封装成纯函数：输入参数、返回结构化结果。三者共用同一实现，
避免控制台和命令行出现两套行为。

**全部动作都不调用任何大模型。**
"""

from __future__ import annotations

import random
import time
from typing import Any, Dict

from .bitset import Coloring
from .search import SAConfig, TabuConfig, run_operator
from .symmetric import FastChecker, circulant_red, circulant_size
from .verifier import parse_graph6, to_graph6, verify

OPERATORS = ("sa", "tabu", "tabu_focus", "tabu_sample", "tabu_violation")

MAX_ENUMERATION_SPACE = 40_000_000


def _result(action: str, status: str, conclusion: str, **extra) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "ok": status not in ("error", "verification_failed"),
        "action": action,
        "status": status,
        "conclusion": conclusion,
    }
    out.update(extra)
    return out


def _prepare_initial(n: int, s: int, t: int, seed: int,
                     init_graph6: str = "", extend_from: str = ""):
    """构造搜索初态。

    三种来源：
      * extend_from：给出 n-1 顶点的已验证合法染色，新增第 n 个顶点；
        只允许翻转新顶点关联的 n-1 条边（基图冻结）—— 42→43 扩点实验入口；
      * init_graph6：给出 n 顶点的任意染色（例如历史未解近解）作为热启动；
      * 都不给：内核随机初始化。

    返回 (info, error_message)。info 含 init_red / active_edges / init_from。
    """
    init_text = str(init_graph6 or "").strip()
    ext_text = str(extend_from or "").strip()
    if init_text and ext_text:
        return None, "init_graph6 与 extend_from 不能同时给出"

    if ext_text:
        try:
            nb, base_red = parse_graph6(ext_text)
        except Exception as exc:                                # noqa: BLE001
            return None, f"extend_from 解析失败: {exc}"
        if nb != n - 1:
            return None, f"extend_from 是 n={nb}，扩点到 n={n} 需要 n={n - 1}"
        ok, witness = verify(nb, base_red, s, t)
        if not ok:
            return None, (f"extend_from 基图不是合法 ({s},{t})-染色，"
                          f"反例单色团 {list(witness) if witness else ''}")
        rng = random.Random(int(seed))
        red = [0] * n
        last = 0
        bit_new = 1 << (n - 1)
        for i in range(n - 1):
            row = base_red[i] & ((1 << (n - 1)) - 1)
            if rng.random() < 0.5:
                row |= bit_new
                last |= 1 << i
            red[i] = row
        red[n - 1] = last
        return {
            "init_red": red,
            "active_edges": tuple((i, n - 1) for i in range(n - 1)),
            "init_from": "extend",
        }, None

    if init_text:
        try:
            nn, red = parse_graph6(init_text)
        except Exception as exc:                                # noqa: BLE001
            return None, f"init_graph6 解析失败: {exc}"
        if nn != n:
            return None, f"init_graph6 是 n={nn}，与 n={n} 不一致"
        return {"init_red": red, "active_edges": None,
                "init_from": "graph6"}, None

    return {"init_red": None, "active_edges": None, "init_from": "random"}, None


def search(n: int, s: int = 5, t: int = 5, operator: str = "tabu_focus",
           budget: float = 5.0, seed: int = 0,
           init_graph6: str = "", extend_from: str = "") -> Dict[str, Any]:
    """在固定墙钟预算下跑一次搜索。成功必须过独立验证器。

    init_graph6 传入 n 顶点的热启动染色；extend_from 传入 n-1 顶点的合法染色，
    只优化新顶点关联边（基图冻结）。无论是否解出，都返回搜索到的最优 graph6，
    以便把未解近解继续交给下一轮搜索或局部修改。
    """
    n, s, t = int(n), int(s), int(t)
    op = str(operator)
    if op not in OPERATORS:
        return _result("search", "error", f"未知算子 {op}",
                       error=f"unknown operator {op!r}")
    init_info, err = _prepare_initial(n, s, t, int(seed),
                                      init_graph6=init_graph6,
                                      extend_from=extend_from)
    if err:
        return _result("search", "error", err, error=err)
    budget = max(0.1, min(float(budget), 600.0))
    init_red = init_info["init_red"]
    active_edges = init_info["active_edges"]
    if op == "sa":
        cfg = SAConfig(n=n, s=s, t=t, steps=10 ** 9, max_seconds=budget,
                       seed=int(seed), report_every=0, keep_elites=0,
                       init_red=init_red, active_edges=active_edges)
    else:
        cfg = TabuConfig(n=n, s=s, t=t, steps=10 ** 9, max_seconds=budget,
                         seed=int(seed), report_every=0, keep_elites=0,
                         init_red=init_red, active_edges=active_edges)
    t0 = time.perf_counter()
    res = run_operator(op, cfg)
    dt = time.perf_counter() - t0

    # 未解也保留最优 graph6：近解是下一轮热启动 / 局部修改的原料。
    best_g6 = to_graph6(n, res.best_red) if n <= 62 and res.best_red else None
    extra = dict(n=n, s=s, t=t, operator=op, seed=int(seed),
                 budget_seconds=budget, seconds=round(dt, 2),
                 steps=int(res.steps_done),
                 init_violations=int(res.init_cost),
                 violations=int(res.best_cost), graph6=best_g6, verified=None,
                 init_from=init_info["init_from"],
                 active_edges=(len(active_edges) if active_edges else None))
    if res.best_cost == 0:
        good, witness = verify(n, res.best_red, s, t)
        extra["verified"] = bool(good)
        extra["witness"] = list(witness) if witness else None
        if good:
            return _result("search", "solved",
                           f"已解出且经独立验证：R({s},{t}) > {n}。", **extra)
        return _result("search", "verification_failed",
                       "搜索自称成功，但独立验证器否决 —— 该结果不可信。", **extra)
    return _result(
        "search", "unsolved",
        f"该预算内未解出，当前违反度 {res.best_cost}。"
        f"best graph6 已返回，可作为下一轮热启动或局部修改的起点；"
        f"这只是「努力不够」，不是「不存在」的证据。", **extra)


def _cayley_group(n: int, group: str):
    """解析群名并返回 (乘法表, 展示名)；解析失败返回 (None, 错误信息)。

    支持写法：
      cyclic / Z_n                   循环群
      Z_a x Z_b x ...                阿贝尔直积（也可写 abelian:a,b,...）
      D_m                            二面体群（阶 2m，需 2m == n）
      Z11:Z4 / semidirect / dic11    阶 44 非阿贝尔半直积 Z_11 ⋊ Z_4
    """
    from . import cayley as _cayley
    original = str(group or "").strip()
    if not original:
        return None, ("family='cayley' 需要 group 参数，例如 "
                      "'cyclic'、'Z11xZ2xZ2'、'D22'、'Z11:Z4'、'abelian:11,2,2'")
    gl = original.lower().replace(" ", "").replace("×", "x")
    if gl.startswith("d_"):
        gl = "d" + gl[2:]
    if gl in ("cyclic", f"z{n}", f"z_{n}"):
        return _cayley.cyclic_table(n), f"Z_{n}"
    if gl.startswith("d") and gl[1:].isdigit():
        m = int(gl[1:])
        if 2 * m != n:
            return None, f"二面体群 D_{m} 的阶是 {2 * m}，与 n={n} 不一致"
        table, _ = _cayley.dihedral_table(m)
        return table, f"D_{m}"
    if gl in ("semidirect", "z11:z4", "z11⋊z4", "dic11", "dicyclic", "z11.z4"):
        if n != 44:
            return None, "内置半直积群 Z_11 ⋊ Z_4 的阶是 44"
        table, _ = _cayley.semidirect_z11_z4_table()
        return table, "Z_11 semidirect Z_4"
    if gl.startswith("abelian:") or (gl.startswith("z") and "x" in gl):
        spec = gl.split(":", 1)[1] if gl.startswith("abelian:") else gl
        factors = []
        if gl.startswith("abelian:"):
            tokens = [x for x in spec.replace("x", ",").split(",") if x]
            if not all(tok.isdigit() for tok in tokens):
                return None, f"无法解析阿贝尔群分解 {original!r}（示例：abelian:11,2,2）"
            factors = [int(tok) for tok in tokens]
        else:
            tokens = [x for x in spec.split("x") if x]
            for tok in tokens:
                if not tok.startswith("z") or not tok[1:].isdigit():
                    return None, f"无法解析阿贝尔群 {original!r}（示例：Z11xZ2xZ2）"
                factors.append(int(tok[1:]))
        prod = 1
        for f in factors:
            prod *= f
        if prod != n:
            return None, f"群分解 {factors} 的阶是 {prod}，与 n={n} 不一致"
        table, _ = _cayley.abelian_table(factors)
        return table, " x ".join(f"Z_{f}" for f in factors)
    return None, (f"无法解析群名 {original!r}；支持 cyclic / Z_n / Z_a x Z_b / "
                  f"D_m / Z11:Z4 / abelian:11,2,2")


def enumerate_family(n: int, s: int = 5, t: int = 5,
                     family: str = "circulant",
                     group: str = "") -> Dict[str, Any]:
    """穷举对称族，给出判定性结论（exists / none_exist）。

    family="circulant"：循环图族 Z_n（位掩码快速判定）。
    family="cayley"：任意有限群上的 Cayley 图（用 group 指定群），
    覆盖非阿贝尔群（如 D_22、Z_11 ⋊ Z_4）。
    """
    n, s, t = int(n), int(s), int(t)
    fam = str(family).lower()
    if fam not in ("circulant", "cayley"):
        return _result("enumerate", "error", f"暂不支持的族：{fam}",
                       error=f"unsupported family {fam!r}")
    if fam == "cayley":
        from .cayley import CayleyChecker, enumerate_cayley
        table, label = _cayley_group(n, group)
        if table is None:
            return _result("enumerate", "error", label, error=label)
        checker = CayleyChecker(table, s, t)
        k = checker.k
        total = 1 << k
        if total > MAX_ENUMERATION_SPACE:
            return _result("enumerate", "error",
                           f"Cayley 族（{label}）空间过大（2^{k} = {total:,}），"
                           f"不适合单次穷举",
                           error="space too large", family="cayley",
                           group=label, free_parameters=k, space=total)
        t0 = time.perf_counter()
        r = enumerate_cayley(table, s, t, limit=MAX_ENUMERATION_SPACE,
                             stop_at_first=False, complement_reduce=False)
        dt = time.perf_counter() - t0
        if r.get("skipped"):
            return _result("enumerate", "error",
                           f"Cayley 族（{label}）空间过大，未执行",
                           error="space too large", family="cayley",
                           group=label, free_parameters=k, space=total)
        found = r["solutions"]
        extra = dict(n=n, s=s, t=t, family="cayley", group=label,
                     free_parameters=k, space=total, solutions=len(found),
                     seconds=round(dt, 2), exhaustive=True,
                     graph6=None, connection_set=None, verified=None)
        if found:
            bits = found[0]
            red = checker.red_adjacency(bits)
            good, witness = verify(n, red, s, t)
            extra["verified"] = bool(good)
            extra["graph6"] = to_graph6(n, red) if n <= 62 else None
            extra["connection_set"] = checker.connection_set(bits)
            extra["witness"] = list(witness) if witness else None
            if not good:
                return _result(
                    "enumerate", "verification_failed",
                    f"枚举在 Cayley 族（{label}）上报告有解，但独立验证器否决 —— "
                    f"该结果不可信。", **extra)
            return _result(
                "enumerate", "exists",
                f"判定：Cayley 族（{label}）在 n={n} 上有 {len(found)} 个合法 "
                f"({s},{t})-染色（全空间 {total:,} 已查完）⇒ R({s},{t}) > {n}。",
                **extra)
        return _result(
            "enumerate", "none_exist",
            f"判定性否定：Cayley 族（{label}）在 n={n} 上**无**合法 "
            f"({s},{t})-染色（全空间 {total:,} 已查完）。这个族被排除，"
            f"不是「没搜到」。", **extra)
    k = circulant_size(n)
    total = 1 << k
    if total > MAX_ENUMERATION_SPACE:
        return _result("enumerate", "error",
                       f"空间过大（2^{k} = {total:,}），不适合穷举",
                       error="space too large", free_parameters=k, space=total)
    checker = FastChecker(n, s, t)
    t0 = time.perf_counter()
    found = [b for b in range(total) if checker.is_valid(b)]
    dt = time.perf_counter() - t0

    extra = dict(n=n, s=s, t=t, family=fam, free_parameters=k, space=total,
                 solutions=len(found), seconds=round(dt, 2), exhaustive=True,
                 graph6=None, connection_set=None, verified=None)
    if found:
        bits = found[0]
        red = circulant_red(n, bits)
        good, witness = verify(n, red, s, t)
        extra["verified"] = bool(good)
        extra["graph6"] = to_graph6(n, red)
        extra["connection_set"] = sorted(
            d for d in range(1, n // 2 + 1) if bits >> (d - 1) & 1)
        extra["connection_set_bits"] = bits
        extra["witness"] = list(witness) if witness else None
        if not good:
            return _result(
                "enumerate", "verification_failed",
                f"枚举在循环图族 n={n} 上报告有解，但独立验证器否决 —— "
                f"该结果不可信。", **extra)
        return _result(
            "enumerate", "exists",
            f"判定：循环图族在 n={n} 上有 {len(found)} 个合法 ({s},{t})-染色"
            f"（全空间 {total:,} 已查完）⇒ R({s},{t}) > {n}。", **extra)
    return _result(
        "enumerate", "none_exist",
        f"判定性否定：循环图族在 n={n} 上**无**合法 ({s},{t})-染色"
        f"（全空间 {total:,} 已查完）。这个族被排除，不是「没搜到」。", **extra)


def verify_construction(n: int, s: int = 5, t: int = 5,
                        graph6: str = "") -> Dict[str, Any]:
    """用独立实现精确判定一份构造是否合法。"""
    n, s, t = int(n), int(s), int(t)
    text = str(graph6 or "").strip()
    if not text:
        return _result("verify", "error", "graph6 为空", error="empty graph6")
    try:
        n2, red = parse_graph6(text)
    except Exception as exc:                                # noqa: BLE001
        return _result("verify", "error", f"graph6 解析失败: {exc}",
                       error=f"graph6 parse failed: {exc}")
    if n2 != n:
        return _result("verify", "error",
                       f"graph6 是 n={n2}，与给出的 n={n} 不一致",
                       error=f"n mismatch: graph6 has {n2}, expected {n}")
    good, witness = verify(n, red, s, t)
    cost = Coloring(n, s, t, red).cost()
    extra = dict(n=n, s=s, t=t, violations=int(cost), verified=bool(good),
                 witness=list(witness) if witness else None)
    if good:
        return _result("verify", "verified",
                       f"验证通过：这是一份合法 ({s},{t})-染色 ⇒ "
                       f"R({s},{t}) > {n}。", **extra)
    return _result("verify", "refuted",
                   f"验证否决：该图含单色团 {list(witness) if witness else ''}，"
                   f"不能证明任何下界。", **extra)


def violations(n: int, s: int = 5, t: int = 5,
               graph6: str = "") -> Dict[str, Any]:
    """精确统计违反度 = 红色 K_s 个数 + 蓝色 K_t 个数。"""
    n, s, t = int(n), int(s), int(t)
    try:
        n2, red = parse_graph6(str(graph6 or "").strip())
    except Exception as exc:                                # noqa: BLE001
        return _result("violations", "error", f"graph6 解析失败: {exc}",
                       error=str(exc))
    if n2 != n:
        return _result("violations", "error",
                       f"graph6 是 n={n2}，与给出的 n={n} 不一致",
                       error=f"n mismatch: {n2} != {n}")
    cost = Coloring(n, s, t, red).cost()
    verdict = "zero" if cost == 0 else "nonzero"
    return _result("violations", verdict,
                   f"违反度 {cost}（0 表示合法）。",
                   n=n, s=s, t=t, violations=int(cost), passed=(cost == 0))


def compare(operators, n: int, s: int = 5, t: int = 5, budget: float = 5.0,
            seeds: int = 3, seed_base: int = 0) -> Dict[str, Any]:
    """在**固定预算**下公平比较多个算子，并给出"是否落在噪声内"的判定。

    为什么需要这个工具
    ------------------
    在这些实例上，同一配置不同 seed 的最优违反度能差近一倍。
    因此"某算子最好"这句话几乎总要带条件。此前发生过一次：某算子在
    一个实例上均值略低，就被写成"最好"，而复算显示两者落在种子噪声内。
    与其在文档里再叮嘱一次"要诚实"，不如把这条判断**放进工具的返回值** ——
    比较的那一刻就由代码给出 verdict，agent 无需也不应自行改写。

    判定规则（与 prior.recommend 共用同一统计检验）
    -----------------------------------------------
      * 任一算子已解出（违反度 0 且经独立验证） => 判 solved；
      * 否则对最好与次好的逐 seed 违反度做 Welch 不等方差 t 检验：
        p < alpha(0.05) => clear_winner；否则 => inconclusive_within_noise，
        winner 为 None。
      * 未通过独立验证的 0 不视为解出（按无效代价处理）。

    返回的 `verdict` 与 `winner` 是**权威判定**，报告时不得改写为确定性结论。
    """
    try:
        ops = [str(x).strip() for x in (operators or []) if str(x).strip()]
    except TypeError:
        return _result("compare", "error", "operators 参数格式不对",
                       error="operators must be a list of operator names")
    if len(ops) < 2:
        return _result("compare", "error", "至少需要两个算子才能比较",
                       error="need at least two operators")
    unknown = [o for o in ops if o not in OPERATORS]
    if unknown:
        return _result("compare", "error", f"未知算子：{unknown}",
                       error=f"unknown operators: {unknown}")
    n, s, t = int(n), int(s), int(t)
    budget = max(0.1, min(float(budget), 120.0))
    seeds = max(2, min(int(seeds), 12))

    per: Dict[str, Any] = {}
    run_log: Dict[str, list] = {}
    solved_ops: list[str] = []

    for op in ops:
        costs: list[int] = []
        graph6: str | None = None
        solved_count = 0
        for i in range(seeds):
            res = search(n, s, t, op, budget, seed_base + i)
            c = int(res.get("violations", 10 ** 9))
            verified_zero = (c == 0 and bool(res.get("verified")))
            if c == 0 and not verified_zero:
                # 搜索自称 0 却没过独立验证器：按无效结果处理，不能算解出。
                c = 10 ** 9
            costs.append(c)
            if verified_zero:
                solved_count += 1
                if graph6 is None:
                    graph6 = res.get("graph6")
        mean = sum(costs) / len(costs)
        ordered = sorted(costs)
        med = ordered[len(ordered) // 2]
        var = sum((x - mean) ** 2 for x in costs) / max(1, len(costs) - 1)
        std = var ** 0.5
        per[op] = {
            "violations": costs, "mean": round(mean, 2), "median": med,
            "std": round(std, 2), "min": min(costs), "max": max(costs),
            "range": max(costs) - min(costs),
            "solved_any": solved_count > 0,
            "solved_count": solved_count,
        }
        run_log[op] = costs
        if solved_count > 0:
            solved_ops.append(op)

    ranking = sorted(ops, key=lambda o: per[o]["mean"])
    best, second = ranking[0], ranking[1] if len(ranking) > 1 else None
    # 注意排序是按"均值升序"（违反度越低越好），所以 best 的均值**更小**；
    # 差距要写成正数，否则会与噪声地板（标准差，非负）比较时方向相反。
    margin = round(per[second]["mean"] - per[best]["mean"], 2) if second else 0.0
    noise = round(max(per[best]["std"], per[second]["std"]), 2) if second else 0.0
    from . import stats as _stats
    t_stat, df, p_value = _stats.welch_ttest(
        per[best]["violations"], per[second]["violations"])
    significant = bool(p_value < _stats.ALPHA)

    detail: Dict[str, Any] = dict(
        n=n, s=s, t=t, budget_seconds=budget, seeds=seeds,
        seed_base=seed_base, operators=ops,
        per_operator=per, ranking=ranking, best=best,
        second_best=second, margin=margin, noise_floor=noise,
        welch_t=round(t_stat, 3), welch_df=round(df, 2),
        p_value=round(p_value, 4), alpha=_stats.ALPHA,
        significant=significant,
    )

    def _finish(status: str, conclusion: str, **extra) -> Dict[str, Any]:
        """收尾：先把这次比较记进策略先验，再返回。

        记录失败不影响本次比较的成功——先验表写不进去不该让一次有效的
        测量变成错误。数据自动累积，agent 不需要额外动作。
        """
        detail.update(extra)
        try:
            from .prior import record_comparison
            record_comparison(dict(detail, verdict=extra.get("verdict", status)))
        except Exception:                                       # noqa: BLE001
            pass
        return _result("compare", status, conclusion, **detail)

    if solved_ops:
        winning = min(solved_ops, key=lambda o: (-per[o]["solved_count"],
                                                 per[o]["mean"]))
        return _finish(
            "solved",
            (f"判定：算子 {winning} 在 {per[winning]['solved_count']}/{seeds} 个 seed 上"
             f"找到合法构造并经独立验证 ⇒ R({s},{t}) > {n}。"
             f"{'其余算子也有解：' + ', '.join(sorted(set(solved_ops) - {winning})) if len(solved_ops) > 1 else ''}"
             ).strip(),
            winner=winning, verdict="solved", solved_operators=solved_ops,
        )

    if significant:
        return _finish(
            "clear_winner",
            (f"判定：在固定 {budget}s 预算、{seeds} 个 seed 下，"
             f"{best} 优于 {second}（Welch t={t_stat:.2f}, df={df:.1f}, "
             f"p={p_value:.4f} < {_stats.ALPHA}；均值差 {margin}）。"
             f"这是**已测量**的相对优劣，不是任何存在性结论。"),
            winner=best, verdict="clear_winner",
        )

    return _finish(
        "inconclusive",
        (f"**无定论**：{best}（均值 {per[best]['mean']}, 标准差 "
         f"{per[best]['std']}）与 {second}（均值 "
         f"{per[second]['mean']}, 标准差 {per[second]['std']}）"
         f"的差异不显著（Welch t={t_stat:.2f}, df={df:.1f}, "
         f"p={p_value:.4f} ≥ {_stats.ALPHA}；均值差 {margin}，参考噪声地板 {noise}）。"
         f"不得宣称二者有优劣；若需要分出高下，应增加 seed 数或"
         f"预算，并重跑本工具。"),
        winner=None, verdict="inconclusive_within_noise",
    )


def prior_lookup(n: int, s: int = 5, t: int = 5, budget: float = 5.0,
                 min_samples: int = 3) -> Dict[str, Any]:
    """查询策略先验：这个单元历史上哪个算子最好。

    推荐服从与 ramsey_compare 相同的统计纪律：证据不足或差距在噪声内，
    返回 inconclusive 而不是猜一个。
    """
    from . import prior as _prior
    return _prior.recommend(n=n, s=s, t=t, budget=budget,
                            min_samples=min_samples)


def prior_stats() -> Dict[str, Any]:
    """先验表总览。"""
    from . import prior as _prior
    return _prior.stats()


ACTIONS = {
    "search": search,
    "enumerate": enumerate_family,
    "verify": verify_construction,
    "violations": violations,
    "compare": compare,
    "prior": prior_lookup,
    "prior_stats": prior_stats,
}
