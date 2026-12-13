"""通用 Cayley 枚举的测试。

最关键的测试是**锚点复现**：通用实现必须与已验证的循环图引擎给出
完全相同的解数与判定。否则后面所有非阿贝尔结论都不可信。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marsa.cayley import (                                     # noqa: E402
    CayleyChecker, abelian_table, atoms, build_table, cyclic_table,
    dihedral_table, enumerate_cayley, inverse_map,
    semidirect_z11_z4_table,
)
from marsa.symmetric import FastChecker, circulant_size         # noqa: E402
from marsa.verifier import verify                               # noqa: E402

passed = 0


def ok(msg):
    global passed
    passed += 1
    print(f"  [PASS] {msg}")


# ---------------------------------------------------------------------------
# 1. 锚点复现：通用实现 vs 循环图引擎
# ---------------------------------------------------------------------------
def test_matches_circulant_engine():
    cases = {30: 200, 38: 18, 39: 0, 43: 0, 44: 0, 45: 0}
    for n, expect in cases.items():
        r = enumerate_cayley(cyclic_table(n), 5, 5, stop_at_first=False)
        got = len(r["solutions"])
        assert got == expect, f"n={n}: 期望 {expect}，实得 {got}"
    ok(f"与循环图引擎完全一致（{len(cases)} 个 n，含解数 200 / 18）")


def test_matches_engine_exhaustively_small():
    """小 n 上逐位比对，确认不是碰巧相等。"""
    for n in (28, 30, 31):
        r = enumerate_cayley(cyclic_table(n), 5, 5, stop_at_first=False)
        fc = FastChecker(n, 5, 5)
        ref = sum(1 for b in range(1 << circulant_size(n)) if fc.is_valid(b))
        assert len(r["solutions"]) == ref, f"n={n}: {len(r['solutions'])} vs {ref}"
    ok("小 n 逐位比对一致（n=28,30,31）")


# ---------------------------------------------------------------------------
# 2. 取补约简：解数减半，存在性不变
# ---------------------------------------------------------------------------
def test_complement_reduce():
    for n, expect_full in ((30, 200), (38, 18), (39, 0)):
        full = enumerate_cayley(cyclic_table(n), 5, 5, stop_at_first=False)
        red = enumerate_cayley(cyclic_table(n), 5, 5, stop_at_first=False,
                               complement_reduce=True)
        assert len(full["solutions"]) == expect_full
        assert len(red["solutions"]) * 2 == expect_full, \
            f"n={n}: 约简后应恰为一半"
    ok("取补约简精确减半（200→100, 18→9, 0→0）")


def test_complement_reduce_requires_s_equal_t():
    try:
        enumerate_cayley(cyclic_table(30), 4, 6, complement_reduce=True)
    except ValueError:
        ok("s≠t 时拒绝取补约简（避免错误前提）")
        return
    raise AssertionError("s≠t 时应抛 ValueError")


# ---------------------------------------------------------------------------
# 3. 群构造的正确性
# ---------------------------------------------------------------------------
def test_dihedral_structure():
    table, els = dihedral_table(22)
    assert len(table) == 44
    assert table[0][0] == 0
    # 元素阶分布：D_22 应为 1 个 1 阶、23 个 2 阶、10 个 11 阶、10 个 22 阶
    counts = {}
    for i in range(len(table)):
        o, x = 1, table[0][i]
        while x != 0 and o < 100:
            x = table[x][i]
            o += 1
        counts[o] = counts.get(o, 0) + 1
    assert counts == {1: 1, 2: 23, 11: 10, 22: 10}, counts
    ok(f"D_22 结构正确（元素阶分布 {counts}）")


def test_semidirect_trivial_action_is_cyclic():
    """半直积机器 + 平凡作用 应等价于 Z_44（同样 0 解）。"""
    els = [(a, b) for b in range(4) for a in range(11)]
    els.remove((0, 0))
    els.insert(0, (0, 0))
    table = build_table(els, lambda x, y: ((x[0] + y[0]) % 11, (x[1] + y[1]) % 4))
    r = enumerate_cayley(table, 5, 5, stop_at_first=False)
    assert len(r["solutions"]) == 0
    ok("半直积机器在平凡作用下复现 Z_44（0 解）")


def test_nontrivial_semidirect_differs():
    """非平凡作用必须给出与循环群不同的原子结构（确认不是退化成 Z_44）。"""
    t_triv_els = [(a, b) for b in range(4) for a in range(11)]
    t_triv_els.remove((0, 0))
    t_triv_els.insert(0, (0, 0))
    triv = build_table(t_triv_els,
                       lambda x, y: ((x[0] + y[0]) % 11, (x[1] + y[1]) % 4))
    nontriv, _ = semidirect_z11_z4_table()

    a_triv, _ = atoms(triv)
    a_non, _ = atoms(nontriv)
    assert len(a_triv) == 22 and len(a_non) == 22, (len(a_triv), len(a_non))
    # 元素阶分布必须不同：Z_11xZ_4 有 44 阶元素，非阿贝尔的没有
    def profile(table):
        c = {}
        for i in range(len(table)):
            o, x = 1, table[0][i]
            while x != 0 and o < 100:
                x = table[x][i]
                o += 1
            c[o] = c.get(o, 0) + 1
        return c
    assert profile(triv) != profile(nontriv), "两者应不同构"
    ok(f"非平凡半直积与 Z_44 不同构（阶分布 {profile(nontriv)} vs {profile(triv)}）")


# ---------------------------------------------------------------------------
# 4. 原子划分
# ---------------------------------------------------------------------------
def test_atoms_partition():
    for name, (table, _els) in (
        ("Z_38", (cyclic_table(38), None)),
        ("Z_11xZ_2xZ_2", abelian_table([11, 2, 2])),
        ("D_22", dihedral_table(22)),
    ):
        grps, atom_of = atoms(table)
        n = len(table)
        seen = set()
        for members in grps:
            assert len(members) in (1, 2), members
            for m in members:
                assert m not in seen, "原子之间不得重叠"
                seen.add(m)
        assert seen == set(range(1, n)), "必须覆盖 G\\{e}"
        inv = inverse_map(table)
        for members in grps:
            for m in members:
                assert inv[m] in members, "原子必须逆封闭"
        ok(f"{name}: 原子划分正确（{len(grps)} 个原子，覆盖全部非单位元）")


# ---------------------------------------------------------------------------
# 5. 端到端：找到的解必须过独立验证器
# ---------------------------------------------------------------------------
def test_found_solution_verifies():
    r = enumerate_cayley(cyclic_table(30), 5, 5, stop_at_first=True)
    assert r["solutions"], "n=30 应有解"
    bits = r["solutions"][0]
    ck = r["checker"]
    adj = ck.red_adjacency(bits)
    good, witness = verify(30, adj, 5, 5)
    assert good, f"找到的解未通过独立验证：{witness}"
    ok("枚举出的解通过独立验证器（n=30）")


if __name__ == "__main__":
    print("=" * 72)
    print("通用 Cayley 枚举测试")
    print("=" * 72)
    test_matches_circulant_engine()
    test_matches_engine_exhaustively_small()
    test_complement_reduce()
    test_complement_reduce_requires_s_equal_t()
    test_dihedral_structure()
    test_semidirect_trivial_action_is_cyclic()
    test_nontrivial_semidirect_differs()
    test_atoms_partition()
    test_found_solution_verifies()
    print("\n" + "=" * 72)
    print(f"全部通过：{passed} 项测试")
    print("=" * 72)
