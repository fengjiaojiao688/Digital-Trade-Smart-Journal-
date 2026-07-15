"""法律案件搜索模块。

从案件数据库中搜索与数字贸易议题相关的真实案例、仲裁裁决和执法决定。
"""

from __future__ import annotations

from src.config import load_sources
from src.fetchers import collect_source


def search_cases_for_topic(
    keywords: list[str],
    jurisdictions: list[str] | None = None,
    proxy_url: str | None = None,
    limit: int = 5,
) -> list[dict]:
    """根据议题关键词搜索相关法律案件。

    从 sources.cases.yaml 加载案件数据库，抓取匹配关键词的案例。

    Args:
        keywords: 中英文关键词列表
        jurisdictions: 限定管辖区
        proxy_url: 代理地址
        limit: 每个数据源最多抓取结果数

    Returns:
        案件记录列表，每条含 title, url, text, source_name 等字段
    """
    all_sources = load_sources()
    # 案件源包括 case_listing 类型 + sources.cases.yaml 中定义的 news_listing 类型
    from src.config import CONFIG_DIR
    import yaml
    cases_config = {}
    cases_yaml = CONFIG_DIR / "sources.cases.yaml"
    if cases_yaml.exists():
        cases_config = yaml.safe_load(cases_yaml.read_text(encoding="utf-8")) or {}
    case_source_ids = {s["id"] for s in cases_config.get("sources", [])}

    case_sources = [
        s for s in all_sources
        if s.get("id") in case_source_ids and s.get("enabled") is not False
    ]
    if jurisdictions:
        case_sources = [
            s for s in case_sources
            if s.get("jurisdiction") in jurisdictions
        ]

    all_cases: list[dict] = []
    for source in case_sources:
        try:
            records = collect_source(source, limit=limit, proxy_url=proxy_url)
        except Exception:
            continue

        # 按关键词过滤：案件标题或正文中至少命中一个关键词
        for record in records:
            text = record.get("text", "")
            title = record.get("title", "")
            haystack = f"{title} {text}".lower()
            if any(kw.lower() in haystack for kw in keywords):
                all_cases.append(record)

    return all_cases


def attach_cases_to_topics(
    topics: list[dict],
    proxy_url: str | None = None,
) -> list[dict]:
    """为每个议题搜索并附加相关法律案件。

    Args:
        topics: 议题列表，每个议题含 keywords 和 jurisdiction 字段
        proxy_url: 代理地址

    Returns:
        议题列表，每个议题新增 case_sources 字段（包含匹配的案件列表）
    """
    for topic in topics:
        keywords = topic.get("keywords", [])
        jur = topic.get("jurisdiction", "")
        jurisdictions = [jur] if jur else None

        cases = search_cases_for_topic(
            keywords=keywords,
            jurisdictions=jurisdictions,
            proxy_url=proxy_url,
            limit=3,
        )
        topic["case_sources"] = [
            {
                "title": c.get("title", ""),
                "url": c.get("url", ""),
                "source_name": c.get("source_name", ""),
                "published_date": c.get("published_date", ""),
                "summary": c.get("text", "")[:500],
            }
            for c in cases
        ]

    return topics
