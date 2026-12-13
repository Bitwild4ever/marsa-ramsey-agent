"""穷举 D_22（阶 44 的二面体群）上全部逆封闭连接集。

44 阶共有 4 个群：Z_44、Z_2×Z_22、D_22、Z_11⋊Z_4。
前三个中已判定 Z_44 / Z_2×Z_22 / Z_11⋊Z_4 均无解；D_22 是最后一个，
也是唯一的非阿贝尔大空间（自由参数 33，取补约简后 2^32）。

按实测约 67 万候选/秒，全空间约 1.8 小时。

若找到解，立即用独立验证器复核并写出 graph6。
结果写入 growth/cayley_d22_result.json。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\myagent")
sys.path.insert(0, str(ROOT))

from marsa.cayley import CayleyChecker, dihedral_table       # noqa: E402
from marsa.verifier import to_graph6, verify                  # noqa: E402

OUT = ROOT / "growth" / "cayley_d22_result.json"
PROGRESS_EVERY = 1 << 26          # 每 6700 万候选报一次进度


def main() -> int:
    table, els = dihedral_table(22)
    n = len(table)
    checker = CayleyChecker(table, 5, 5)
    k = checker.k
    space = 1 << (k - 1)          # 取补约简：固定首位原子为 0
    print(f"D_22：阶 {n}，自由参数 k={k}，取补约简后搜索 2^{k-1}={space:,}",
          flush=True)

    t0 = time.time()
    found = []
    for bits in range(space):
        if checker.is_valid(bits << 1):
            found.append(bits << 1)
        if bits and bits % PROGRESS_EVERY == 0:
            done = (bits + 1) / space
            el = time.time() - t0
            eta = el / done - el
            print(f"  进度 {done*100:5.1f}%  已用 {el/60:5.1f} 分  "
                  f"预计剩余 {eta/60:5.1f} 分  解数 {len(found)}", flush=True)
    dt = time.time() - t0
    print(f"完成：耗时 {dt/3600:.2f} 小时，检查 {space:,} 个候选", flush=True)
    print(f"解数（取补约简后）= {len(found)}", flush=True)

    out = {
        "group": "D_22",
        "order": n,
        "s": 5, "t": 5,
        "free_parameters": k,
        "search_space": space,
        "complement_reduced": True,
        "checked": space,
        "solutions_found_reduced": len(found),
        "elapsed_seconds": round(dt, 1),
        "verdict": "exists" if found else "none_exist",
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    if found:
        bits = found[0]
        adj = checker.red_adjacency(bits)
        good, witness = verify(n, adj, 5, 5)
        print(f"首个解独立验证: {'合法' if good else '不合法'}  witness={witness}",
              flush=True)
        out["first_solution"] = {
            "atoms_bits": bits,
            "connection_set": checker.connection_set(bits),
            "graph6": to_graph6(n, adj),
            "verified": bool(good),
            "witness": list(witness) if witness else None,
        }
        comp = bits ^ ((1 << k) - 1)
        adj2 = checker.red_adjacency(comp)
        good2, w2 = verify(n, adj2, 5, 5)
        out["complement_verified"] = bool(good2)
        print(f"补集验证: {'合法' if good2 else '不合法'}", flush=True)
    else:
        print("判定：D_22 上不存在合法的 (5,5)-染色。", flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(f"结果已写入 {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
