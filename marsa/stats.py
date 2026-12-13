"""统计检验工具（无第三方依赖）。

为什么需要真正的检验
--------------------
策略先验最初用"均值差 > 两个标准差的较大者"当判定门槛。这个规则：
  * 对**离群值极敏感**（一个 232 就拉高 std，把真信号压掉）；
  * 不是任何标准统计量，阈值没有可解释的显著性水平。

实测反例：n=44 单元里 `tabu_focus` 在 4/4 个独立 episode 中全胜，
但合并 margin 9.25 恰好小于 noise 9.47，被判"无定论"。
而 Welch t 检验给出 t=-2.65, df=20.9, p≈0.015 —— 显著。

所以改用 Welch t 检验：它不假设方差相等，适合本场景
（不同算子的方差确实不同）。

实现说明
--------
只用标准库。Student t 的生存函数通过正则化不完全 Beta 函数计算，
用连分式展开（Numerical Recipes 的 betacf），精度足够决策使用。
"""

from __future__ import annotations

import math
from typing import List, Tuple

ALPHA = 0.05


def _betacf(a: float, b: float, x: float, max_iter: int = 200,
            eps: float = 3e-12) -> float:
    """不完全 Beta 函数的连分式展开。"""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    """正则化不完全 Beta 函数 I_x(a, b)。"""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * math.log(x) + b * math.log(1.0 - x))
    front = math.exp(lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    """Student t 分布的双侧 p 值。"""
    if df <= 0:
        return 1.0
    x = df / (df + t * t)
    p_one = 0.5 * _betai(df / 2.0, 0.5, x)
    return min(1.0, 2.0 * p_one)


def welch_ttest(a: List[float], b: List[float]) -> Tuple[float, float, float]:
    """Welch 不等方差 t 检验。返回 (t, df, p_two_sided)。

    样本量 < 2 或两组合并方差为 0 时，返回 (0, 0, 1.0) —— 即"无证据"。
    """
    a = [float(x) for x in a]
    b = [float(x) for x in b]
    n1, n2 = len(a), len(b)
    if n1 < 2 or n2 < 2:
        return 0.0, 0.0, 1.0

    m1 = sum(a) / n1
    m2 = sum(b) / n2
    v1 = sum((x - m1) ** 2 for x in a) / (n1 - 1)
    v2 = sum((x - m2) ** 2 for x in b) / (n2 - 1)

    se_sq = v1 / n1 + v2 / n2
    if se_sq <= 0:
        return 0.0, 0.0, 1.0

    t = (m1 - m2) / math.sqrt(se_sq)
    denom = ((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1)
    df = (se_sq ** 2) / denom if denom > 0 else 0.0
    p = t_two_sided_p(t, df)
    return t, df, p


def mean_std(values: List[float]) -> Tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    m = sum(values) / n
    if n == 1:
        return m, 0.0
    v = sum((x - m) ** 2 for x in values) / (n - 1)
    return m, math.sqrt(v)
