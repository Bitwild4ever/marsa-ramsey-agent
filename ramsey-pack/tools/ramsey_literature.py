"""ramsey_literature —— 从 arXiv 取**真实文献**，而不是让模型回忆。

为什么这个工具重要
------------------
本项目实测：智能体六处错误中五处出在间接推理（公式记忆、必要条件误用、
计数转述）。让模型"凭记忆列出著名构造"正是把这条路加宽。

但"读文献并蒸馏"本身是对的——问题只在**知识源**。只要源是外在的、
可引用的真实文本，蒸馏就变成"概念 → 代码 → 验证 → 注册"这条可靠链。

本工具用 arXiv 开放 API，**不需要任何 API key**，零额外开销。
"""

from __future__ import annotations

from typing import Any, Dict


def ramsey_literature(
    runtime: dict,
    action: str = "search",
    query: str = "",
    max_results: int = 5,
    sort_by: str = "relevance",
    arxiv_id: str = "",
) -> Dict[str, Any]:
    """检索 / 读取 arXiv 文献。"""
    from marsa import literature

    act = str(action or "search").strip().lower()

    if act == "search":
        return literature.search(query=query, max_results=max_results,
                                 sort_by=sort_by)
    if act == "read":
        return literature.read(arxiv_id=arxiv_id or query)
    if act in ("list", "saved"):
        return literature.list_saved()

    return {"ok": False, "status": "error",
            "error": f"未知 action：{act}（可用 search / read / list）",
            "conclusion": f"未知 action：{act}"}
