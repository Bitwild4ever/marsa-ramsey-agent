"""统计检验工具的测试。

这些检验被用来决定"先验表该不该给出推荐"，所以正确性必须锁住。
对照的是教科书已知临界值。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marsa import stats                                        # noqa: E402

passed = 0


def ok(msg):
    global passed
    passed += 1
    print(f"  [PASS] {msg}")


def close(a, b, tol=5e-3):
    return abs(a - b) <= tol


def test_critical_values():
    """对照 t 分布表：df=20 时 t=2.086 对应双侧 p=0.05。"""
    assert close(stats.t_two_sided_p(2.086, 20), 0.05), \
        stats.t_two_sided_p(2.086, 20)
    assert close(stats.t_two_sided_p(2.528, 20), 0.02, 1e-2)
    ok("t 分布临界值正确（df=20: t=2.086 -> p=0.050）")


def test_normal_limit():
    """df 很大时应收敛到正态：t=1.96 -> p=0.05。"""
    assert close(stats.t_two_sided_p(1.96, 1e6), 0.05), \
        stats.t_two_sided_p(1.96, 1e6)
    ok("大自由度收敛到正态（t=1.96 -> p=0.050）")


def test_symmetry_and_zero():
    assert stats.t_two_sided_p(0, 20) == 1.0
    assert close(stats.t_two_sided_p(-2.086, 20),
                 stats.t_two_sided_p(2.086, 20))
    ok("双侧对称，t=0 时 p=1")


def test_welch_against_hand_calc():
    """对照手算：t=-2.650, df=20.93, p≈0.015。"""
    a = [208, 195, 201, 205, 207, 199, 217, 215, 204, 217, 215, 201]
    b = [222, 208, 208, 208, 214, 215, 218, 232, 219, 218, 232, 201]
    t, df, p = stats.welch_ttest(a, b)
    assert close(t, -2.650, 0.01), t
    assert close(df, 20.93, 0.1), df
    assert close(p, 0.015, 3e-3), p
    ok(f"Welch 检验与手算一致（t={t:.3f}, df={df:.2f}, p={p:.4f}）")


def test_catches_what_old_rule_missed():
    """核心动机：旧规则"均值差 > 标准差"完全无视样本量，会漏掉真差异。

    构造：差值 9，标准差约 10（差 < std，旧规则判不显著），
    但每组 12 个样本时 Welch 检验应判定显著。
    这正是 n=44 单元的实际情形（margin 9.25 vs noise 9.47）。
    """
    # 真实数据：n=44 单元、budget=3s、各 12 个 seed 的违反度
    # 这组数据正是触发本次规则修改的实例
    a = [208, 195, 201, 205, 207, 199, 217, 215, 204, 217, 215, 201]
    b = [222, 208, 208, 208, 214, 215, 218, 232, 219, 218, 232, 201]

    m_a, s_a = stats.mean_std(a)
    m_b, s_b = stats.mean_std(b)
    margin = m_b - m_a
    noise = max(s_a, s_b)

    # 旧规则的判定：差 < 标准差 => 不显著
    assert margin < noise, f"构造成立：margin={margin:.2f} < noise={noise:.2f}"

    # 新规则的判定：应考虑样本量，判为显著
    t, df, p = stats.welch_ttest(a, b)
    assert p < 0.05, f"应显著，实得 p={p}"
    ok(f"补上旧规则漏判：margin={margin:.1f} < std={noise:.1f}，"
       f"但 Welch p={p:.4f} 显著")


def test_sample_size_matters():
    """同样效应量，样本越多越显著 —— 旧规则对此完全不敏感。"""
    a1 = [200, 202, 199, 201]
    b1 = [208, 210, 207, 209]
    p_small = stats.welch_ttest(a1, b1)[2]

    a2 = a1 * 5
    b2 = b1 * 5
    p_large = stats.welch_ttest(a2, b2)[2]

    assert p_large < p_small, f"样本增大应更显著：{p_small} -> {p_large}"
    assert p_large < 0.001, p_large
    ok(f"检验对样本量敏感（n=4 时 p={p_small:.3f}，n=20 时 p={p_large:.2e}）")


def test_welch_needs_two_samples():
    assert stats.welch_ttest([1], [2, 3]) == (0.0, 0.0, 1.0)
    assert stats.welch_ttest([5, 5, 5], [5, 5, 5])[2] == 1.0
    ok("样本不足或方差为零时返回 p=1（无证据）")


def test_mean_std():
    m, s = stats.mean_std([2, 4, 4, 4, 5, 5, 7, 9])
    assert close(m, 5.0), m
    assert close(s, 2.138, 1e-2), s
    ok(f"mean_std 正确（均值 {m:.1f}, 样本标准差 {s:.3f}）")


if __name__ == "__main__":
    print("=" * 70)
    print("统计检验测试")
    print("=" * 70)
    test_critical_values()
    test_normal_limit()
    test_symmetry_and_zero()
    test_welch_against_hand_calc()
    test_catches_what_old_rule_missed()
    test_sample_size_matters()
    test_welch_needs_two_samples()
    test_mean_std()
    print("\n" + "=" * 70)
    print(f"全部通过：{passed} 项测试")
    print("=" * 70)
