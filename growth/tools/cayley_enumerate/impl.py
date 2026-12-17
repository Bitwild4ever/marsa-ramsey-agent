"""Fast, exact Cayley-family enumerator for (s,t) colourings.

Upgraded implementation: delegates the hot loop to `marsa.cayley`, which
precomputes inverse-closed atom masks and tests a candidate connection set in
a few bit operations (~1.4-1.9 million candidates/second, vs ~8 thousand in the
original agent-written version). Supports all finite groups that have a
built-in multiplication table here: abelian groups via `factors` (compatible
with the original API) and non-abelian groups via `group` (e.g. 'D22',
'Z11:Z4').

Family: G finite of order n, S inverse-closed, identity not in S.
"""

import itertools
import sys
import time
from pathlib import Path

try:
    from marsa.cayley import (
        CayleyChecker, abelian_table, cyclic_table, dihedral_table,
        enumerate_cayley, semidirect_z11_z4_table,
    )
except ImportError:  # 在未设置 PYTHONPATH 的独立进程里运行时，定位仓库根目录
    _ROOT = Path(__file__).resolve().parents[3]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from marsa.cayley import (
        CayleyChecker, abelian_table, cyclic_table, dihedral_table,
        enumerate_cayley, semidirect_z11_z4_table,
    )


# ---------------------------------------------------------------- groups

def divisors(n):
    return [d for d in range(1, n + 1) if n % d == 0]


def smallest_prime(m):
    d = 2
    while d * d <= m:
        if m % d == 0:
            return d
        d += 1
    return m


def is_prime_power(m):
    p = smallest_prime(m)
    x = m
    while x % p == 0:
        x //= p
    return x == 1


def abelian_groups(n):
    """All abelian groups of order n as tuples of prime-power cyclic factors."""
    out = []

    def rec(rem, maxfac, acc):
        if rem == 1:
            out.append(tuple(acc))
            return
        for d in divisors(rem):
            if d == 1 or d > maxfac:
                continue
            if is_prime_power(d):
                rec(rem // d, d, acc + [d])

    rec(n, n, [])
    return sorted(out, reverse=True)


def group_tag(g, n):
    return "Z_%d" % n if g == (n,) else " x ".join("Z_%d" % f for f in g)


def _resolve_group(n, factors, group):
    """返回 (table, label)。factors 为阿贝尔分解；group 为命名群。"""
    gname = str(group or "").strip()
    if gname:
        gl = gname.lower().replace(" ", "").replace("×", "x")
        if gl.startswith("d_"):
            gl = "d" + gl[2:]
        if gl in ("cyclic", "z%d" % n, "z_%d" % n):
            return cyclic_table(n), "Z_%d" % n
        if gl.startswith("d") and gl[1:].isdigit():
            m = int(gl[1:])
            if 2 * m != n:
                raise ValueError("D_%d has order %d, expected n=%d" % (m, 2 * m, n))
            table, _ = dihedral_table(m)
            return table, "D_%d" % m
        if gl in ("semidirect", "z11:z4", "z11.z4", "dic11", "z11⋊z4"):
            if n != 44:
                raise ValueError("Z_11 semidirect Z_4 has order 44, expected n=%d" % n)
            table, _ = semidirect_z11_z4_table()
            return table, "Z_11 semidirect Z_4"
        if gl.startswith("abelian:") or (gl.startswith("z") and "x" in gl):
            spec = gl.split(":", 1)[1] if gl.startswith("abelian:") else gl
            fac = []
            if gl.startswith("abelian:"):
                toks = [x for x in spec.replace("x", ",").split(",") if x]
                if not all(tok.isdigit() for tok in toks):
                    raise ValueError("cannot parse group %r (example: abelian:11,2,2)" % gname)
                fac = [int(tok) for tok in toks]
            else:
                for tok in [x for x in spec.split("x") if x]:
                    if not tok.startswith("z") or not tok[1:].isdigit():
                        raise ValueError("cannot parse group %r" % gname)
                    fac.append(int(tok[1:]))
            prod = 1
            for f in fac:
                prod *= f
            if prod != n:
                raise ValueError("group factors %s have order %d, expected n=%d"
                                 % (fac, prod, n))
            table, _ = abelian_table(fac)
            return table, " x ".join("Z_%d" % f for f in fac)
        raise ValueError("cannot parse group %r; examples: 'cyclic', 'Z11xZ2xZ2', "
                         "'D22', 'Z11:Z4', 'abelian:11,2,2'" % gname)
    fa = list(factors) if factors else [n]
    prod = 1
    for f in fa:
        prod *= int(f)
    if prod != n:
        raise ValueError("factors %s have order %d, expected n=%d" % (fa, prod, n))
    table, _ = abelian_table([int(f) for f in fa])
    return table, group_tag(tuple(int(f) for f in fa), n)


# ---------------------------------------------------------------- enumeration

def enumerate_group(n, factors=None, s=5, t=5, limit=None, stop_at_first=True,
                    verbose=False, group=""):
    """Exhaustively decide whether some inverse-closed S gives a valid
    (s,t)-colouring of Cay(G,S).  Returns a verdict dict.

    `factors` specifies an abelian group (prime-power decomposition, e.g.
    [11, 2, 2]); `group` can instead name any built-in group (e.g. 'D22',
    'Z11:Z4', 'cyclic').  Results include solutions_found, witness_connection_set,
    checked and elapsed_seconds.
    """
    n = int(n)
    s, t = int(s), int(t)
    table, label = _resolve_group(n, factors, group)
    checker = CayleyChecker(table, s, t)
    k = checker.k
    space = 1 << k
    if limit is not None and space > int(limit):
        return {"group": factors if not group else group, "group_label": label,
                "free_parameters": k, "space_size": space, "skipped": True,
                "solutions_found": None, "witness_connection_set": None,
                "elapsed_seconds": 0.0, "checked": 0}

    t0 = time.time()
    r = enumerate_cayley(table, s, t, limit=None,
                         stop_at_first=bool(stop_at_first),
                         complement_reduce=False)
    if r.get("skipped"):
        return {"group": factors if not group else group, "group_label": label,
                "free_parameters": k, "space_size": space, "skipped": True,
                "solutions_found": None, "witness_connection_set": None,
                "elapsed_seconds": round(time.time() - t0, 3), "checked": 0,
                "reason": r.get("reason", "space exceeds MAX_SPACE")}
    elapsed = round(time.time() - t0, 3)
    found = r.get("solutions") or []
    witness = None
    if found:
        witness = sorted(checker.connection_set(found[0]))
    if verbose:
        print("  %-10s n=%d s=%d t=%d free=%d space=%d solutions=%d time=%ss"
              % (label, n, s, t, k, space, len(found), elapsed), flush=True)
    return {"group": factors if not group else group, "group_label": label,
            "free_parameters": k, "space_size": space,
            "solutions_found": len(found), "witness_connection_set": witness,
            "elapsed_seconds": elapsed, "skipped": False,
            "checked": int(r.get("checked", 0))}


def main():
    args = sys.argv[1:]
    n = int(args[0]) if len(args) > 0 else 44
    s = int(args[1]) if len(args) > 1 else 5
    t = int(args[2]) if len(args) > 2 else 5
    limit = int(args[3]) if len(args) > 3 else (1 << 22)
    group = args[4] if len(args) > 4 else ""
    print("n=%d s=%d t=%d limit=%d group=%r" % (n, s, t, limit, group), flush=True)
    if group:
        r = enumerate_group(n, None, s, t, limit=limit, group=group, verbose=True)
        print("  result:", r)
        return
    for g in abelian_groups(n):
        r = enumerate_group(n, g, s, t, limit=limit)
        if r["skipped"]:
            print("  %-22s free=%3d space=2^%d SKIPPED (over limit)"
                  % (group_tag(g, n), r["free_parameters"], r["free_parameters"]),
                  flush=True)
        else:
            print("  %-22s free=%3d space=%10d checked=%10d solutions=%s time=%ss witness=%s"
                  % (group_tag(g, n), r["free_parameters"], r["space_size"],
                     r["checked"], r["solutions_found"], r["elapsed_seconds"],
                     r["witness_connection_set"]), flush=True)


if __name__ == "__main__":
    main()
