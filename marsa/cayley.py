"""通用 Cayley 图穷举 —— 支持任意有限群，含**非阿贝尔**群。

为什么需要它
------------
已有的 `symmetric.py` 只覆盖循环图（即 Z_n 上的 Cayley 图）。但循环图只是
Cayley 图的一个特例：**任何群上的 Cayley 图都是顶点传递的**，而 43/44/45
阶的顶点传递图远不止循环图。

关键事实（决定了搜索空间的边界）：
  * n=43 是素数 —— 素数阶的顶点传递图必为循环图（Sabidussi）。
    所以我们此前"循环族在 n=43 无解"的结论，**已经覆盖了 43 阶全部顶点传递图**。
  * n=44 = 2²·11，有 4 个群：Z_44、Z_2×Z_22、D_22、Z_11⋊Z_4。
    后两个是**非阿贝尔**，此前完全未触及。
  * n=45 = 3²·5，其全部群都是阿贝尔的（Sylow 计数强制正规），
    即 Z_45 与 Z_3×Z_3×Z_5 两个。

算法
----
把 `symmetric.py` 的掩码技巧推广到任意群：
  * 一个 k-子集 T 是红团 ⟺ 对 T 中所有有序对 (u,v)，u⁻¹v ∈ S；
    即 M_T = {u⁻¹v : u≠v ∈ T} 整个落在 S 里。
  * T 是蓝团 ⟺ S ∩ M_T = ∅。
  * 平移不影响 M_T（(gu)⁻¹(gv) = u⁻¹v），所以只需枚举含单位元的代表元。
  * 连接集 S 必须逆封闭且不含单位元，所以自由度 = 逆封闭"原子"的个数：
    每个 {g, g⁻¹}（g ≠ g⁻¹）算一个比特，每个自逆元素 g ≠ e 算一个比特。

于是判定退化为对"原子位掩码"的两次位运算，速度与循环图同量级
（实测约 190 万候选/秒）。
"""

from __future__ import annotations

import itertools
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ===========================================================================
#  群的构造：以乘法表表示，元素 0 为单位元
# ===========================================================================

def build_table(elements: Sequence[Any], mul) -> List[List[int]]:
    """由元素列表与乘法函数构造乘法表。elements[0] 必须是单位元。"""
    idx = {e: i for i, e in enumerate(elements)}
    n = len(elements)
    table = [[0] * n for _ in range(n)]
    for i, a in enumerate(elements):
        row = table[i]
        for j, b in enumerate(elements):
            row[j] = idx[mul(a, b)]
    return table


def cyclic_table(n: int) -> List[List[int]]:
    return [[(i + j) % n for j in range(n)] for i in range(n)]


def abelian_table(factors: Sequence[int]) -> Tuple[List[List[int]], List[tuple]]:
    """Z_{f1} × Z_{f2} × ... 的乘法表（混合进制索引）。"""
    els = list(itertools.product(*[range(f) for f in factors]))
    n = len(els)

    def mul(a, b):
        return tuple((x + y) % f for x, y, f in zip(a, b, factors))

    return build_table(els, mul), els


def dihedral_table(m: int) -> Tuple[List[List[int]], List[tuple]]:
    """二面体群 D_m（阶 2m）：<r,s | r^m = s^2 = 1, srs = r^{-1}>。

    元素表示为 (k, flip)：k ∈ Z_m，flip ∈ {0,1}。
    乘法：(k1,f1)·(k2,f2) = (k1 + (-1)^{f1} k2, f1+f2)。
    """
    els = [(k, f) for f in (0, 1) for k in range(m)]
    # 确保单位元 (0,0) 在索引 0
    els.remove((0, 0))
    els.insert(0, (0, 0))
    m_ = m

    def mul(a, b):
        k1, f1 = a
        k2, f2 = b
        return ((k1 + (k2 if f1 == 0 else -k2)) % m_, (f1 + f2) % 2)

    return build_table(els, mul), els


def semidirect_z11_z4_table() -> Tuple[List[List[int]], List[tuple]]:
    """Z_11 ⋊ Z_4，其中 Z_4 经 x ↦ -x 作用在 Z_11 上（阶 44 的非阿贝尔群）。

    元素 (a, b)，a ∈ Z_11，b ∈ Z_4；
    乘法 (a1,b1)(a2,b2) = (a1 + (-1)^{b1} a2, b1+b2)。
    """
    els = [(a, b) for b in range(4) for a in range(11)]
    els.remove((0, 0))
    els.insert(0, (0, 0))

    def mul(x, y):
        a1, b1 = x
        a2, b2 = y
        return ((a1 + (a2 if b1 % 2 == 0 else -a2)) % 11, (b1 + b2) % 4)

    return build_table(els, mul), els


# ===========================================================================
#  逆封闭原子
# ===========================================================================

def inverse_map(table: List[List[int]]) -> List[int]:
    n = len(table)
    inv = [0] * n
    for i in range(n):
        for j in range(n):
            if table[i][j] == 0:          # g_i · g_j = e
                inv[i] = j
                break
    return inv


def atoms(table: List[List[int]]) -> Tuple[List[List[int]], List[int]]:
    """把 G\\{e} 划分成逆封闭原子。

    返回 (atoms, atom_of)，atoms[k] 是该原子包含的元素索引列表，
    atom_of[i] 是元素 i 所属原子的编号（单位元为 -1）。
    """
    n = len(table)
    inv = inverse_map(table)
    seen = [False] * n
    seen[0] = True
    groups: List[List[int]] = []
    atom_of = [-1] * n
    for i in range(1, n):
        if seen[i]:
            continue
        j = inv[i]
        members = [i] if j == i else [i, j]
        for x in members:
            seen[x] = True
            atom_of[x] = len(groups)
        groups.append(members)
    return groups, atom_of


# ===========================================================================
#  掩码预计算
# ===========================================================================

def _diff_atom_masks(table: List[List[int]], atom_of: List[int], k: int,
                     inv: List[int]) -> List[int]:
    """枚举含单位元的 k-子集，返回去重后的"所需原子"位掩码列表。

    M_T = {u⁻¹v : u≠v ∈ T}；把 M_T 映射成原子位掩码：
    红团要求这些原子全选，蓝团要求这些原子全不选。
    """
    n = len(table)
    masks: set[int] = set()
    others = range(1, n)
    for combo in itertools.combinations(others, k - 1):
        T = (0,) + combo
        m = 0
        for u in T:
            iu = inv[u]
            row = table[iu]
            for v in T:
                if u == v:
                    continue
                m |= 1 << atom_of[row[v]]
        if m:
            masks.add(m)
    return sorted(masks, key=lambda x: (x.bit_count(), x))


class CayleyChecker:
    """判定一个连接集（以原子位掩码表示）是否给出合法的 (s,t)-染色。"""

    __slots__ = ("n", "s", "t", "k", "atoms_", "atom_of", "table",
                 "m_red", "m_blue", "_both")

    def __init__(self, table: List[List[int]], s: int = 5, t: int = 5):
        self.table = table
        self.n = len(table)
        self.s, self.t = s, t
        self.atoms_, self.atom_of = atoms(table)
        self.k = len(self.atoms_)
        inv = inverse_map(table)

        red = set(_diff_atom_masks(table, self.atom_of, s, inv)) if s >= 2 else set()
        blue = set(_diff_atom_masks(table, self.atom_of, t, inv)) if t >= 2 else set()
        if red and red == blue:
            self._both = sorted(red, key=lambda x: (x.bit_count(), x))
            self.m_red = self.m_blue = None
        else:
            self._both = None
            self.m_red = sorted(red, key=lambda x: (x.bit_count(), x))
            self.m_blue = sorted(blue, key=lambda x: (x.bit_count(), x))

    def is_valid(self, bits: int) -> bool:
        S = bits
        if self._both is not None:
            for M in self._both:
                v = S & M
                if v == M or v == 0:
                    return False
            return True
        for M in self.m_red:
            if (S & M) == M:
                return False
        for M in self.m_blue:
            if (S & M) == 0:
                return False
        return True

    # ---- 从位掩码还原红图 ----
    def connection_set(self, bits: int) -> List[int]:
        out: List[int] = []
        for a_idx, members in enumerate(self.atoms_):
            if bits >> a_idx & 1:
                out.extend(members)
        return sorted(out)

    def red_adjacency(self, bits: int) -> List[int]:
        """返回每个顶点的红邻居位掩码。

        约定：Cayley 图 Cay(G,S) 中边 (i,j) 为红 ⟺ g_i⁻¹·g_j ∈ S。
        注意必须用**左乘 g_i⁻¹**（即乘法表的第 inv[i] 行），
        不能直接用第 i 行——那是 g_i·g_j，对应的是右乘。
        """
        S = set(self.connection_set(bits))
        n = self.n
        inv = inverse_map(self.table)
        adj = [0] * n
        for i in range(n):
            row = self.table[inv[i]]        # row[j] = g_i⁻¹ · g_j
            m = 0
            for j in range(n):
                if j != i and row[j] in S:
                    m |= 1 << j
            adj[i] = m
        return adj


# ===========================================================================
#  穷举入口
# ===========================================================================

MAX_SPACE = 1 << 34


def enumerate_cayley(table: List[List[int]], s: int = 5, t: int = 5,
                     limit: Optional[int] = None,
                     stop_at_first: bool = True,
                     complement_reduce: bool = False) -> Dict[str, Any]:
    """穷举一个群上全部逆封闭连接集，判定是否存在合法 (s,t)-染色。

    complement_reduce=True 时利用**染色取补对称性**把空间砍一半：
    若 S 给出合法的 (s,t)-染色，则其补集 S^c 给出合法的 (t,s)-染色；
    当 s == t 时二者都合法。因此任意解与它的补恰有一个首位原子为 0，
    故可固定首位原子为 0 而不改变「是否存在解」的判定。
    注意：此模式下返回的解数是真实解数的一半。
    """
    import time
    checker = CayleyChecker(table, s, t)
    k = checker.k
    if complement_reduce:
        if s != t:
            raise ValueError("取补约简仅在 s == t 时成立")
        space = 1 << (k - 1)
        offset = 1              # S = bits << 1，即首位原子恒为 0
    else:
        space = 1 << k
        offset = 0
    if limit is not None and space > limit:
        return {"skipped": True, "free_parameters": k, "space": space,
                "checked": 0, "solutions": [], "elapsed": 0.0}
    if space > MAX_SPACE:
        return {"skipped": True, "free_parameters": k, "space": space,
                "checked": 0, "solutions": [], "elapsed": 0.0,
                "reason": f"空间超过上限 2^34"}

    t0 = time.perf_counter()
    found: List[int] = []
    checked = 0
    for bits in range(space):
        checked += 1
        S = bits << offset
        if checker.is_valid(S):
            found.append(S)
            if stop_at_first:
                break
    elapsed = time.perf_counter() - t0
    return {"skipped": False, "free_parameters": k, "space": space,
            "complement_reduced": complement_reduce,
            "checked": checked, "solutions": found,
            "elapsed": elapsed, "checker": checker}
