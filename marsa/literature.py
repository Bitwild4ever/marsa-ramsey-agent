"""文献获取层 —— 让 agent 读**真实文本**，而不是回忆"我记得有篇论文"。

为什么需要它
------------
本项目已实测的元认识：智能体六处错误中五处出在**间接推理**
（必要条件误用、公式记忆、计数转述）。让模型凭参数化记忆列出"著名构造"，
正是把出错率最高的一条路加宽。

但"读文献并蒸馏"本身是对的——问题只在**知识源**。只要源是外在的、
可引用的真实文本，蒸馏就变成"概念 → 代码 → 验证 → 注册"这条已验证可靠的链。

这个模块提供两个零成本来源：
  * arXiv 开放 API（无需 API key，返回 Atom XML）
  * 本地已存文献（growth/literature/papers/*.md）

设计约束
--------
1. **必须保留出处**：每条结果带 arXiv id 与原文 URL，蒸馏出的配方要能溯源。
2. **原文照录**：摘要逐字返回，不让模型转述——转述就是参数化记忆的入口。
3. **落盘缓存**：取到的文献写入磁盘，可复核、可复用、离线可查。
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

ARXIV_API = "http://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
DEFAULT_DIR = r"D:\myagent\growth"


def _dir() -> Path:
    import os
    d = Path(os.environ.get("MARSA_GROWTH_DIR", DEFAULT_DIR)) / "literature"
    d.mkdir(parents=True, exist_ok=True)
    return d


def papers_dir() -> Path:
    d = _dir() / "papers"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _clean(text: str) -> str:
    return " ".join((text or "").split())


def _request(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url, headers={"User-Agent": "MARSA-literature/1.0 (research agent)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _parse_feed(xml_text: str) -> List[Dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out: List[Dict[str, Any]] = []
    for entry in root.findall(f"{ATOM}entry"):
        raw_id = _clean(entry.findtext(f"{ATOM}id", ""))
        # http://arxiv.org/abs/2409.15709v1 -> 2409.15709
        m = re.search(r"abs/([^/]+?)(v\d+)?$", raw_id)
        aid = m.group(1) if m else raw_id
        authors = [
            _clean(a.findtext(f"{ATOM}name", ""))
            for a in entry.findall(f"{ATOM}author")
        ]
        pdf = ""
        for link in entry.findall(f"{ATOM}link"):
            if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                pdf = link.get("href", "")
        out.append({
            "arxiv_id": aid,
            "title": _clean(entry.findtext(f"{ATOM}title", "")),
            "summary": _clean(entry.findtext(f"{ATOM}summary", "")),
            "authors": authors[:8],
            "published": _clean(entry.findtext(f"{ATOM}published", ""))[:10],
            "abs_url": f"https://arxiv.org/abs/{aid}" if aid else raw_id,
            "pdf_url": pdf or (f"https://arxiv.org/pdf/{aid}" if aid else ""),
        })
    return out


# ===========================================================================
#  search
# ===========================================================================

def search(query: str, max_results: int = 5,
           sort_by: str = "relevance") -> Dict[str, Any]:
    """检索 arXiv，返回标题与**逐字摘要**（带出处）。"""
    query = str(query or "").strip()
    if not query:
        return {"ok": False, "status": "error", "error": "query 不能为空"}
    max_results = max(1, min(int(max_results or 5), 20))
    order = {"relevance": "relevance", "recent": "submittedDate"}.get(
        str(sort_by).lower(), "relevance")

    url = (f"{ARXIV_API}?search_query={urllib.parse.quote(query)}"
           f"&start=0&max_results={max_results}"
           f"&sortBy={order}&sortOrder=descending")
    try:
        xml_text = _request(url)
        papers = _parse_feed(xml_text)
    except Exception as exc:                                     # noqa: BLE001
        return {"ok": False, "status": "network_error",
                "error": f"{type(exc).__name__}: {exc}",
                "conclusion": "arXiv 不可达；本轮无法取得外部文献，"
                              "不得改用参数化记忆代替。"}

    if not papers:
        return {"ok": True, "status": "no_results", "query": query,
                "count": 0, "papers": [],
                "conclusion": f"arXiv 上未检索到与「{query}」相关的条目。"}

    # 落盘，便于复核与离线复用
    saved = []
    for p in papers:
        try:
            saved.append(_save_paper(p))
        except Exception:                                        # noqa: BLE001
            pass

    brief = [
        {"arxiv_id": p["arxiv_id"], "title": p["title"],
         "published": p["published"],
         "summary": p["summary"][:600] + ("…" if len(p["summary"]) > 600 else "")}
        for p in papers
    ]
    return {
        "ok": True, "status": "ok", "query": query,
        "count": len(papers), "papers": brief,
        "saved_to": str(papers_dir()),
        "conclusion": (
            f"从 arXiv 取到 {len(papers)} 条真实文献（已落盘）。"
            "摘要为**原文照录**，蒸馏配方时必须引用 arxiv_id 作为出处；"
            "不得用记忆中的方法替代这里没有的内容。"
        ),
    }


def _save_paper(p: Dict[str, Any]) -> str:
    path = papers_dir() / f"{p['arxiv_id']}.md"
    body = [
        f"# {p['title']}\n",
        f"\n- arXiv: {p['arxiv_id']}\n",
        f"- 发表于: {p['published']}\n",
        f"- 作者: {', '.join(p['authors'])}\n",
        f"- 原文: {p['abs_url']}\n",
        f"- PDF: {p['pdf_url']}\n",
        f"- 取回时间: {time.strftime('%Y-%m-%dT%H:%M:%S')}\n",
        "\n## 摘要（原文照录）\n\n",
        p["summary"] + "\n",
    ]
    path.write_text("".join(body), encoding="utf-8")
    return str(path)


# ===========================================================================
#  read / list
# ===========================================================================

def read(arxiv_id: str) -> Dict[str, Any]:
    """读取已落盘文献的全文记录（摘要原文 + 出处）。"""
    aid = str(arxiv_id or "").strip()
    if not aid:
        return {"ok": False, "status": "error", "error": "需要 arxiv_id"}
    path = papers_dir() / f"{aid}.md"
    if not path.exists():
        # 未落盘则现取一次
        got = fetch_one(aid)
        if not got.get("ok"):
            return got
        path = papers_dir() / f"{aid}.md"
    text = path.read_text(encoding="utf-8", errors="replace")
    return {"ok": True, "status": "ok", "arxiv_id": aid,
            "path": str(path), "content": text,
            "conclusion": f"已读取 {aid} 的落盘记录；引用时以其中的摘要原文为准。"}


def fetch_one(arxiv_id: str) -> Dict[str, Any]:
    url = f"{ARXIV_API}?id_list={urllib.parse.quote(arxiv_id)}"
    try:
        papers = _parse_feed(_request(url))
    except Exception as exc:                                     # noqa: BLE001
        return {"ok": False, "status": "network_error",
                "error": f"{type(exc).__name__}: {exc}"}
    if not papers:
        return {"ok": False, "status": "not_found",
                "error": f"arXiv 上没有 {arxiv_id}"}
    _save_paper(papers[0])
    return {"ok": True, "status": "ok", "paper": papers[0]}


def list_saved() -> Dict[str, Any]:
    files = sorted(papers_dir().glob("*.md"))
    items = []
    for f in files:
        title = ""
        try:
            first = f.read_text(encoding="utf-8", errors="replace").splitlines()
            title = first[0].lstrip("# ").strip() if first else ""
        except OSError:
            pass
        items.append({"arxiv_id": f.stem, "title": title,
                      "path": str(f),
                      "modified": time.strftime(
                          "%Y-%m-%d %H:%M",
                          time.localtime(f.stat().st_mtime))})
    return {"ok": True, "status": "ok", "count": len(items), "papers": items,
            "conclusion": (f"本地已存 {len(items)} 篇文献记录。"
                           if items else "本地还没有文献记录。")}
