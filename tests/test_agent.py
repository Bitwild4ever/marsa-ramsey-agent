"""智能体主循环回归测试。

此前 tests/ 只覆盖 planner / ops 等模块，没有覆盖 run_agent 的默认路径；
结果默认 ScriptedPlanner 选择 tabu_focus 时，主循环把 SAConfig 传给
run_operator，直接在 dataclasses.replace(..., candidate_mode=...) 抛 TypeError。
这里锁定该回归：默认规划器、显式算子覆盖、以及未解时返回行为。
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marsa.agent import AgentConfig, run_agent          # noqa: E402

passed = 0


def ok(msg):
    global passed
    passed += 1
    print(f"  [PASS] {msg}")


def _run(**kw):
    tmp = Path(tempfile.mkdtemp(prefix="marsa_agent_test_"))
    cfg = AgentConfig(
        n=kw.pop("n", 34), s=kw.pop("s", 5), t=kw.pop("t", 5),
        episodes=kw.pop("episodes", 1), seed=0,
        memory_path=str(tmp / "memory.jsonl"),
        log_path=str(tmp / "agent.jsonl"),
        seconds_override=kw.pop("seconds_override", 0.3),
        report_every=0, **kw,
    )
    return run_agent(cfg)


def test_default_scripted_planner_does_not_crash():
    """默认 ScriptedPlanner 选择 tabu_focus —— 必须能走完主循环。"""
    res = _run()
    assert res.best_cost is not None and res.best_cost >= 0, res.best_cost
    assert len(res.episodes) == 1, res.episodes
    assert res.episodes[0]["operator"] == "tabu_focus"
    ok(f"默认规划器（tabu_focus）主循环正常：best_cost={res.best_cost}")


def test_explicit_operator_overrides_run():
    """sa / tabu / tabu_focus / tabu_violation 都能经 run_agent 跑通。"""
    for op in ("sa", "tabu", "tabu_focus", "tabu_violation"):
        res = _run(operator_override=op, seconds_override=0.2)
        assert res.episodes and res.episodes[0]["operator"] == op, (op, res.episodes)
    ok("四种算子经 run_agent 均可运行（不会再出现配置类型不匹配）")


def test_adaptive_planner_does_not_crash():
    """AdaptivePlanner 首轮会先探索 sa，随后探索 tabu/tabu_focus —— 也必须正常。"""
    res = _run(planner="adaptive", n=43, episodes=4, seconds_override=0.2)
    assert len(res.episodes) == 4, res.episodes
    ops = {e["operator"] for e in res.episodes}
    assert "tabu_focus" in ops or "tabu" in ops, ops
    ok(f"AdaptivePlanner 主循环正常：operators={sorted(ops)}")


if __name__ == "__main__":
    print("=" * 70)
    print("智能体主循环回归测试")
    print("=" * 70)
    test_default_scripted_planner_does_not_crash()
    test_explicit_operator_overrides_run()
    test_adaptive_planner_does_not_crash()
    print("\n" + "=" * 70)
    print(f"全部通过：{passed} 项测试")
    print("=" * 70)
