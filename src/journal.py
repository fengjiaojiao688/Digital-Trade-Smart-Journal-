from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from src.config import OUTPUT_DIR, load_prompt
from src.deepseek_client import DeepSeekClient
from src.corpus_store import CorpusStore


# ---------------------------------------------------------------------------
# Step 0 — 提取期刊议题（宏观分析 → 拆解关键议题）
# ---------------------------------------------------------------------------

def extract_journal_topics(
    docs: list[dict],
    store: CorpusStore,
    issue: str = "001",
    llm: DeepSeekClient | None = None,
) -> dict:
    """对所有宏观资料做综合分析，提取 5-8 个关键议题。

    每个议题带关键词，后续可用于搜索匹配的法律案件。

    Returns:
        {"overview": "...", "topics": [{title, keywords, source_ids, ...}]}
    """
    llm = llm or DeepSeekClient()
    today = datetime.now().strftime("%Y-%m-%d")

    data_items: list[dict] = []
    for doc in docs:
        outline = store.read_outline(doc["id"]) or {}
        analysis = store.read_analysis(doc["id"]) or ""
        data_items.append({
            "id": doc["id"],
            "title": doc.get("title", ""),
            "source_name": doc.get("source_name", ""),
            "url": doc.get("url", ""),
            "published_date": doc.get("published_date", ""),
            "jurisdiction": doc.get("jurisdiction", "EU"),
            "outline": outline,
            "analysis": analysis,
        })

    if llm.enabled:
        prompt = load_prompt("extract_journal_topics.md")
        source_text = json.dumps(data_items, ensure_ascii=False, indent=2)
        result = llm.chat(
            "你只输出 JSON，不要输出 Markdown 代码块。",
            f"{prompt}\n\n期号：Issue {issue}\n日期：{today}\n管辖区：{_jurisdictions_text(data_items)}\n\n资料包（含分析结果）：\n{source_text}",
        )
        topics_data = _parse_topics_json(result, issue, today)
    else:
        topics_data = _heuristic_topics(data_items, issue, today)

    topics_data["_data_items"] = data_items
    return topics_data


def _parse_topics_json(content: str, issue: str, today: str) -> dict:
    content = content.strip()
    content = re.sub(
        r"^```json\s*|\s*```$", "", content, flags=re.IGNORECASE | re.MULTILINE
    )
    try:
        payload = json.loads(content)
        if isinstance(payload, dict) and "topics" in payload:
            payload.setdefault("issue", issue)
            payload.setdefault("date", today)
            payload["llm_used"] = True
            return payload
    except json.JSONDecodeError:
        pass
    return {
        "issue": issue,
        "date": today,
        "overview": "（LLM 输出解析失败，请重新生成）",
        "topics": [],
        "llm_used": True,
    }


def _heuristic_topics(data_items: list[dict], issue: str, today: str) -> dict:
    """无 LLM 时的启发式议题提取：每篇资料一个议题。"""
    topics = []
    for item in data_items[:8]:
        topics.append({
            "title": item.get("title", "未命名")[:50],
            "jurisdiction": item.get("jurisdiction", "EU"),
            "keywords": ["digital", "trade", "data"],
            "summary": f"来自 {item.get('source_name', '')} 的资料",
            "source_ids": [item.get("id", "")],
            "risk_level": "中",
            "category": "policy_signal",
        })
    return {
        "issue": issue,
        "date": today,
        "overview": f"本期共纳入 {len(data_items)} 条资料（启发式议题提取，建议接入 DeepSeek 后重新生成）。",
        "topics": topics,
        "llm_used": False,
    }


def _jurisdictions_text(data_items: list[dict]) -> str:
    jurs = sorted({item.get("jurisdiction", "EU") for item in data_items})
    return "、".join(jurs)


# ---------------------------------------------------------------------------
# Step 1 — 生成期刊大纲（基于议题构建结构）
# ---------------------------------------------------------------------------

def generate_journal_outline(
    docs: list[dict],
    store: CorpusStore,
    issue: str = "001",
    llm: DeepSeekClient | None = None,
    topics: list[dict] | None = None,
) -> dict:
    """基于议题生成期刊大纲结构。

    如果传入 topics，则按议题组织大纲；否则自动提取议题。

    Returns:
        期刊大纲 dict，包含 sections、overview、trend_analysis 等字段。
    """
    llm = llm or DeepSeekClient()
    today = datetime.now().strftime("%Y-%m-%d")

    data_items: list[dict] = []
    for doc in docs:
        outline = store.read_outline(doc["id"]) or {}
        analysis = store.read_analysis(doc["id"]) or ""
        data_items.append({
            "id": doc["id"],
            "title": doc.get("title", ""),
            "source_name": doc.get("source_name", ""),
            "url": doc.get("url", ""),
            "published_date": doc.get("published_date", ""),
            "jurisdiction": doc.get("jurisdiction", "EU"),
            "outline": outline,
            "analysis": analysis,
        })

    # 如果没有提供 topics，先生成
    if topics is None:
        topics_result = extract_journal_topics(docs, store, issue, llm)
        topics = topics_result.get("topics", [])
        overview_text = topics_result.get("overview", "")
    else:
        overview_text = ""

    # 按议题构建大纲
    sections = _build_sections_from_topics(topics, data_items)

    return {
        "issue": issue,
        "date": today,
        "overview": overview_text,
        "trend_analysis": "",
        "sections": sections,
        "topics": topics,
        "llm_outline": llm.enabled,
        "_data_items": data_items,
    }


def _build_sections_from_topics(topics: list[dict], data_items: list[dict]) -> list[dict]:
    """将议题列表转化为期刊大纲的 sections。"""
    # 第一部分：宏观态势
    all_ids = list({sid for t in topics for sid in t.get("source_ids", [])})
    sections = [
        {
            "section_id": "macro_overview",
            "title": "一、本期宏观政策态势",
            "description": "基于抓取的宏观政策资料，概述本期数字贸易规则的总体态势",
            "source_ids": all_ids,
            "key_points": [],
            "cross_refs": [],
        }
    ]

    # 后续部分：每个议题一节
    for i, topic in enumerate(topics, start=2):
        section_num = _number_to_chinese(i)
        sections.append({
            "section_id": f"topic_{i}",
            "title": f"{section_num}、{topic.get('title', '未命名议题')}",
            "description": topic.get("summary", ""),
            "source_ids": topic.get("source_ids", []),
            "key_points": topic.get("keywords", []),
            "risk_level": topic.get("risk_level", "中"),
            "category": topic.get("category", ""),
            "jurisdiction": topic.get("jurisdiction", ""),
            # 案件数据（如果在 topics 中已附加）
            "case_search_keywords": topic.get("keywords", []),
            "case_sources": topic.get("case_sources", []),
            "cross_refs": [],
        })

    # 最后：后续观察清单
    sections.append({
        "section_id": "watchlist",
        "title": f"{_number_to_chinese(len(sections)+1)}、后续观察清单",
        "description": "值得持续追踪的信号和待落地事项",
        "source_ids": all_ids,
        "key_points": [
            "是否出现正式法规文本或实施指南",
            "是否明确生效日期和过渡期",
            "是否影响非欧盟/非美国企业的数字服务提供",
        ],
        "cross_refs": [],
    })

    return sections


def _number_to_chinese(n: int) -> str:
    chinese = "零一二三四五六七八九十"
    if n <= 10:
        return chinese[n]
    return str(n)


# ---------------------------------------------------------------------------
# Step 2 — 逐节写作（引用分析结果 + 案例）
# ---------------------------------------------------------------------------

def write_journal_section(
    section: dict,
    data_items: list[dict],
    llm: DeepSeekClient | None = None,
) -> str:
    """根据大纲中的某一节，引用语料库中的分析结果撰写正文。

    Args:
        section: 大纲中的 section dict
        data_items: 所有纳入本期资料的列表
        llm: DeepSeek 客户端

    Returns:
        该节的 Markdown 正文
    """
    llm = llm or DeepSeekClient()

    wanted_ids = set(section.get("source_ids", []))
    relevant_items = [
        item for item in data_items if item["id"] in wanted_ids
    ]
    case_sources = section.get("case_sources", [])
    sub_sections = section.get("sub_sections", [])

    if llm.enabled:
        prompt = load_prompt("write_journal_section.md")
        section_info = {
            "section_title": section.get("title", ""),
            "key_points": section.get("key_points", []),
            "description": section.get("description", ""),
        }
        sources_text = json.dumps(
            [
                {
                    "id": item["id"],
                    "title": item["title"],
                    "source_name": item["source_name"],
                    "url": item["url"],
                    "outline": item.get("outline", {}),
                    "analysis": item.get("analysis", ""),
                }
                for item in relevant_items
            ],
            ensure_ascii=False,
            indent=2,
        )

        # 案件来源（如果有）
        case_text = ""
        if case_sources:
            case_text = "\n\n参考案件（如有相关，请引用）：\n" + json.dumps(
                case_sources, ensure_ascii=False, indent=2
            )

        if sub_sections:
            sub_text = json.dumps(sub_sections, ensure_ascii=False, indent=2)
            user_prompt = (
                f"{prompt}\n\n"
                f"本节大纲：\n{json.dumps(section_info, ensure_ascii=False, indent=2)}\n\n"
                f"本节子结构：\n{sub_text}\n\n"
                f"引用资料（含分析结果）：\n{sources_text}"
                f"{case_text}"
            )
        else:
            user_prompt = (
                f"{prompt}\n\n"
                f"本节大纲：\n{json.dumps(section_info, ensure_ascii=False, indent=2)}\n\n"
                f"引用资料（含分析结果）：\n{sources_text}"
                f"{case_text}"
            )

        return llm.chat(
            "你是中文政策期刊专栏作者。输出完整 Markdown。在每个关键判断后标注引用来源。",
            user_prompt,
        )
    else:
        return _heuristic_section(section, relevant_items)


def _heuristic_section(section: dict, relevant_items: list[dict]) -> str:
    """无 LLM 时的启发式节写作。"""
    title = section.get("title", "")
    lines = [f"## {title}", ""]

    for sub in section.get("sub_sections", []):
        lines.append(f"### {sub.get('title', '')}")
        lines.append("")
        sub_ids = set(sub.get("source_ids", []))
        sub_items = [it for it in relevant_items if it["id"] in sub_ids]
        for item in sub_items:
            lines.append(
                f"- **{item['title']}** ([来源]({item.get('url', '')}))  "
                f"｜ {item.get('source_name', '')} ｜ {item.get('published_date', '')}"
            )
            analysis = item.get("analysis", "")
            if analysis:
                lines.append(f"  {analysis[:500]}")
        lines.append("")

    if not section.get("sub_sections"):
        for point in section.get("key_points", []):
            lines.append(f"- {point}")
        lines.append("")
        for item in relevant_items:
            lines.append(
                f"- **{item['title']}** ([原文]({item.get('url', '')}))"
            )
        lines.append("")

    # 案件引用
    case_sources = section.get("case_sources", [])
    if case_sources:
        lines.append("")
        lines.append("### 相关案例")
        for c in case_sources:
            lines.append(
                f"- [案例: {c.get('title', '')}]({c.get('url', '')})  "
                f"｜ {c.get('source_name', '')} ｜ {c.get('published_date', '')}"
            )
            summary = c.get("summary", "")
            if summary:
                lines.append(f"  {summary[:300]}")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Step 3 — 组装完整期刊
# ---------------------------------------------------------------------------

def assemble_journal(
    outline: dict,
    sections_content: list[str],
) -> str:
    """将大纲和各节正文组装为完整期刊 Markdown。"""
    issue = outline.get("issue", "001")
    date = outline.get("date", "")
    overview = outline.get("overview", "")
    trend = outline.get("trend_analysis", "")

    lines = [
        f"# 数字贸易规则更新智能期刊",
        f"## Issue {issue}",
        "",
        f"**出版日期**：{date}",
        "",
        "---",
        "",
        "## 本期导读",
        "",
        overview,
    ]

    if trend:
        lines.extend(["", "### 本期趋势观察", "", trend])

    # 目录
    lines.extend(["", "---", "", "## 目录", ""])
    for i, section in enumerate(outline.get("sections", []), start=1):
        title = section.get("title", f"第{i}节")
        lines.append(f"{i}. [{title}](#{_anchor(title)})")

    lines.extend(["", "---", ""])

    # 各节正文
    for i, content in enumerate(sections_content):
        lines.append(content)
        lines.extend(["", "---", ""])

    # 原始资料索引
    lines.append("## 原始资料索引")
    lines.append("")
    data_items = outline.get("_data_items", [])
    for item in data_items:
        lines.append(
            f"- **{item.get('title', '')}**  "
            f"｜ {item.get('source_name', '')}  "
            f"｜ {item.get('published_date', '')}  "
            f"｜ [原文]({item.get('url', '')})"
        )

    lines.append("")
    lines.append("---")
    lines.append(f"*本期刊由数字贸易规则更新 AI 智能体自动生成 · Issue {issue} · {date}*")

    return "\n".join(lines)


def _anchor(title: str) -> str:
    """生成 Markdown 锚点（简化版）。"""
    return re.sub(r"[^\w一-鿿]+", "-", title).strip("-").lower()


# ---------------------------------------------------------------------------
# 兼容旧接口
# ---------------------------------------------------------------------------

def generate_journal(
    docs: list[dict],
    store: CorpusStore,
    issue: str = "001",
    llm: DeepSeekClient | None = None,
) -> Path:
    """一键生成期刊（兼容旧接口，内部走 [议题提取 → 大纲 → 写作 → 组装] 流程）。"""
    topics_result = extract_journal_topics(docs, store, issue, llm)
    data_items = topics_result.pop("_data_items", [])
    topics = topics_result.get("topics", [])

    outline = generate_journal_outline(docs, store, issue, llm, topics=topics)
    outline.pop("_data_items", None)

    sections_content = []
    for section in outline.get("sections", []):
        content = write_journal_section(section, data_items, llm)
        sections_content.append(content)

    full_journal = assemble_journal(outline, sections_content)

    output_path = OUTPUT_DIR / "journals" / f"issue_{issue}.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(full_journal, encoding="utf-8")
    return output_path
