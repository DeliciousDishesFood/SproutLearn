"""词面检索：补足向量检索对实体名、电话等细粒度信息的召回缺口。

三个关键点：
1. 切词顺序为「整句短语 → 4 字 → 3 字 → 2 字」，长词优先，避免 2 字滑窗把实体名切碎；
2. 候选集在 SQL 侧按长词命中加权排序后取前 N 条，避免固定 limit(50) 抓不到文档后段的表格切片；
3. 命中词长换算成 0–1 融合分，供向量结果做混合排序。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from app.models.knowledge_chunk import KnowledgeChunk

_TOKEN_RE = re.compile(r"[A-Za-z0-9]{2,}|[\u4e00-\u9fff]{2,}")
_STOP_TERMS = {
    "是多少", "多少", "什么", "怎么", "如何", "哪个", "哪些",
    "请问", "学校", "班级", "一下", "帮我",
}
MAX_TERMS = 24
MAX_ANCHORS = 10
MAX_CANDIDATES = 50


@dataclass
class LexicalHit:
    row: KnowledgeChunk
    raw: int
    best_len: int
    strong: int

    @property
    def strength(self) -> float:
        return strength(self.best_len, self.strong)


def strength(best_len: int, strong: int = 1) -> float:
    """命中词长 → 0–1 融合分；4 字及以上视为实体级强命中。"""
    base = {2: 0.30, 3: 0.55}.get(best_len, 0.80)
    return round(min(0.95, base + 0.02 * max(0, strong - 1)), 3)


def _is_strong(term: str) -> bool:
    """英文/数字词（TCP、UDP、61768240）本身就是强信号，中文 4 字以上算强词。"""
    return term.isascii() or len(term) >= 4


def _term_len(term: str) -> int:
    return 4 if term.isascii() else len(term)


def terms(question: str, *, limit: int = MAX_TERMS) -> list[str]:
    out: list[str] = []
    for token in _TOKEN_RE.findall(question or ""):
        candidates: list[str] = []
        if token.isascii():
            candidates.append(token)
        else:
            if 4 <= len(token) <= 12:
                # 整句短语：如“重庆商务职业学院”，精确命中时是最强信号
                candidates.append(token)
            for size in (4, 3, 2):
                if size >= len(token):
                    continue
                candidates.extend(token[i : i + size] for i in range(0, len(token) - size + 1))
        for item in candidates:
            item = item.strip()
            if len(item) < 2 or item in _STOP_TERMS or item in out:
                continue
            out.append(item)
            if len(out) >= limit:
                return out
    return out


def anchors(all_terms: list[str], *, limit: int = MAX_ANCHORS) -> list[str]:
    """SQL 候选过滤用的强词；强词不足两条时依次放宽到 3 字、2 字。"""
    picked = [item for item in all_terms if _is_strong(item)][:limit]
    if len(picked) >= 2:
        return picked
    for min_len in (3, 2):
        picked = [item for item in all_terms if len(item) >= min_len][:limit]
        if len(picked) >= 2:
            return picked
    return [item for item in all_terms if len(item) >= 2][:limit]


def search(
    db: Session,
    *,
    class_id: int,
    question: str,
    limit: int = 5,
    max_candidates: int = MAX_CANDIDATES,
) -> list[LexicalHit]:
    all_terms = terms(question)
    if not all_terms:
        return []
    anchor_list = anchors(all_terms)
    weight = {item: len(item) ** 2 for item in all_terms}
    score_expr = None
    for item in anchor_list:
        cond = or_(
            KnowledgeChunk.content.contains(item, autoescape=True),
            KnowledgeChunk.doc_name.contains(item, autoescape=True),
        )
        part = case((cond, weight[item]), else_=0)
        score_expr = part if score_expr is None else score_expr + part
    anchor_conds = [
        KnowledgeChunk.content.contains(item, autoescape=True) for item in anchor_list
    ] + [KnowledgeChunk.doc_name.contains(item, autoescape=True) for item in anchor_list]
    rows = (
        db.query(KnowledgeChunk)
        .filter(KnowledgeChunk.class_id == class_id)
        .filter(or_(*anchor_conds))
        .order_by(score_expr.desc(), KnowledgeChunk.id.asc())
        .limit(max_candidates)
        .all()
    )
    hits: list[LexicalHit] = []
    for row in rows:
        content = row.content or ""
        doc_name = row.doc_name or ""
        raw = 0
        best_len = 0
        strong = 0
        for item in all_terms:
            if item in content or item in doc_name:
                raw += weight[item]
                best_len = max(best_len, _term_len(item))
                if _is_strong(item):
                    strong += 1
        if best_len < 2:
            continue
        hits.append(LexicalHit(row=row, raw=raw, best_len=best_len, strong=strong))
    hits.sort(key=lambda hit: (-hit.strength, -hit.raw, hit.row.id))
    return hits[:limit]
