"""搜索工具新能力测试：未解近解回传、热启动、42→43 式扩点（冻结基图）。

这些测试锁定一个关键闭环：
  * ramsey_search / ops.search 未解时也必须返回最优 graph6；
  * init_graph6 能把任意 n 顶点染色作为初态；
  * extend_from 能把 n-1 顶点的已验证合法染色扩到 n 顶点，且只允许翻转
    新顶点关联边（旧边保持冻结）。
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["MARSA_GROWTH_DIR"] = tempfile.mkdtemp(prefix="marsa_search_test_")

from marsa.ops import enumerate_family, search          # noqa: E402
from marsa.verifier import parse_graph6, verify         # noqa: E402

passed = 0


def ok(msg):
    global passed
    passed += 1
    print(f"  [PASS] {msg}")


def test_unsolved_returns_best_graph6():
    r = search(34, 5, 5, "tabu_focus", 0.25, seed=0)
    assert r["status"] == "unsolved", r["status"]
    assert r.get("graph6"), "未解时也必须返回最优 graph6"
    n2, red = parse_graph6(r["graph6"])
    assert n2 == 34 and len(red) == 34
    ok(f"未解搜索仍返回 graph6（violations={r['violations']}）")


def test_warm_start_from_graph6():
    r = search(34, 5, 5, "tabu_focus", 0.25, seed=0)
    g6 = r["graph6"]
    r2 = search(34, 5, 5, "tabu_focus", 0.25, seed=1, init_graph6=g6)
    assert r2["init_from"] == "graph6", r2.get("init_from")
    assert r2["init_violations"] == r["violations"], (r2["init_violations"], r["violations"])
    assert r2.get("graph6")
    ok("init_graph6 热启动：初态违反度与输入图一致，且仍返回最优 graph6")


def test_extend_from_circulant_base():
    base = enumerate_family(30, 5, 5, "circulant")
    assert base["status"] == "exists" and base.get("graph6")
    g6 = base["graph6"]
    nb, base_red = parse_graph6(g6)
    assert nb == 30 and verify(30, base_red, 5, 5)[0]

    r = search(31, 5, 5, "tabu_focus", 0.35, seed=0, extend_from=g6)
    assert r["status"] in ("solved", "unsolved"), r["status"]
    assert r["init_from"] == "extend", r.get("init_from")
    assert r["active_edges"] == 30, r.get("active_edges")
    assert r.get("graph6")
    n2, red2 = parse_graph6(r["graph6"])
    assert n2 == 31
    # 冻结校验：前 30 个顶点的旧边必须与基图完全一致
    for i in range(30):
        old_part = red2[i] & ((1 << 30) - 1)
        assert old_part == base_red[i], f"第 {i} 行旧边被改动"
    if r["status"] == "solved":
        assert r["verified"] is True
        assert verify(31, red2, 5, 5)[0]
    ok(f"extend_from 30→31 扩点：只翻新顶点 30 条边，旧边冻结校验通过（best={r['violations']}）")


def test_enumerate_verification_failed_not_exists():
    """枚举自称有解但独立验证器否决时，绝不能返回 exists。"""
    import marsa.ops as ops_mod
    orig = ops_mod.verify
    ops_mod.verify = lambda n, red, s, t: (False, (0, 1, 2, 3, 4))
    try:
        r1 = enumerate_family(30, 5, 5, "circulant")
        r2 = enumerate_family(30, 5, 5, "cayley", group="cyclic")
    finally:
        ops_mod.verify = orig
    for r in (r1, r2):
        assert r["status"] == "verification_failed", r["status"]
        assert r["ok"] is False, r.get("ok")
    ok("枚举验证被否决时返回 verification_failed，不谎报 exists（circulant/cayley）")


def test_cayley_group_syntax_and_limits():
    r1 = enumerate_family(12, 4, 4, "cayley", group="abelian:2,2,3")
    assert r1["status"] in ("exists", "none_exist"), r1.get("error")
    assert r1["space"] > 0
    r2 = enumerate_family(20, 4, 5, "cayley", group="D_10")
    assert r2["status"] in ("exists", "none_exist"), r2.get("error")
    r3 = enumerate_family(48, 3, 3, "cayley", group="D24")
    assert r3["status"] == "error" and "空间过大" in r3["conclusion"], r3.get("status")
    ok("Cayley 群名解析支持 abelian:2,2,3 / D_10，且超上限显式报错")


def test_extend_rejects_invalid_base():
    # 一个 n=30 的非法基图：全红 K_30 必有红 K_5
    bad = [0] * 30
    from marsa.verifier import to_graph6
    g6 = to_graph6(30, bad)
    r = search(31, 5, 5, "tabu_focus", 0.2, seed=0, extend_from=g6)
    assert r["status"] == "error", r["status"]
    assert "合法" in r["conclusion"] or "合法" in r.get("error", "")
    ok("extend_from 拒绝非法基图（不让错误基图污染搜索）")


if __name__ == "__main__":
    print("=" * 70)
    print("搜索工具：近解回传 / 热启动 / 扩点测试")
    print("=" * 70)
    test_unsolved_returns_best_graph6()
    test_warm_start_from_graph6()
    test_extend_from_circulant_base()
    test_enumerate_verification_failed_not_exists()
    test_cayley_group_syntax_and_limits()
    test_extend_rejects_invalid_base()
    print("\n" + "=" * 70)
    print(f"全部通过：{passed} 项测试")
    print("=" * 70)
