from __future__ import annotations

from src.config import load_sources
from src.fetchers import collect_all
from src.corpus_store import CorpusStore


def run_collection(
    limit_per_source: int = 10,
    proxy_url: str | None = None,
    jurisdictions: list[str] | None = None,
    since_date: str | None = None,
) -> tuple[list[dict], list[str]]:
    """抓取数据源并保存到语料库。

    Args:
        limit_per_source: 每个数据源最多抓取条数
        proxy_url: 代理地址（如 http://127.0.0.1:7897）
        jurisdictions: 限定管辖区列表，如 ["EU", "China"]。
                       为 None 或空列表时抓取所有启用的数据源。
        since_date: 仅保留发布日期 >= 此日期的条目（ISO 格式，如 "2026-06-01"）。
                    为 None 时不过滤。
    Returns:
        (saved_records, errors)
    """
    sources = load_sources()
    if jurisdictions:
        sources = [
            s for s in sources
            if s.get("jurisdiction") in jurisdictions
        ]
    records, errors = collect_all(
        sources,
        limit_per_source=limit_per_source,
        proxy_url=proxy_url,
    )
    store = CorpusStore()

    # 日期过滤放在 save_many 之前，避免旧文章写入磁盘
    no_date_count = 0
    if since_date:
        filtered = []
        for r in records:
            pd = r.get("published_date", "")
            if not pd:
                no_date_count += 1
            elif pd >= since_date:
                filtered.append(r)
        records = filtered

    saved = store.save_many(records)
    if since_date and no_date_count:
        from src.config import OUTPUT_DIR
        (OUTPUT_DIR / "journals").mkdir(parents=True, exist_ok=True)
        import logging
        logging.getLogger("collect").warning(
            "%d records excluded — no publication date; %d saved",
            no_date_count, len(saved),
        )

    return saved, errors

# ---- demo data ----

def seed_demo_data(store: CorpusStore | None = None) -> None:
    store = store or CorpusStore()
    demo = {
        "title": "EU digital trade and cross-border data flow monitoring demo",
        "url": "https://policy.trade.ec.europa.eu/help-exporters-and-importers/accessing-markets/goods-and-services/digital-trade_en",
        "published_date": "",
        "raw_content": "Digital trade covers online trade in goods and services, data flows, electronic contracts, trust services, and paperless trade.",
        "text": (
            "Digital trade covers online trade in goods and services, data flows, electronic contracts, "
            "trust services, and paperless trade. The European Union promotes rules that support the "
            "free flow of data with trust, while preserving data protection, privacy, cybersecurity, "
            "and public policy safeguards. Companies providing digital services into the EU should "
            "track obligations related to data governance, platform responsibility, cloud services, "
            "and international data transfers."
        ),
        "source": {
            "id": "demo_eu_digital_trade",
            "name": "Demo EU Digital Trade Source",
            "url": "https://policy.trade.ec.europa.eu/help-exporters-and-importers/accessing-markets/goods-and-services/digital-trade_en",
            "type": "html",
            "jurisdiction": "EU",
            "reliability": "demo",
        },
        "collected_at": "demo",
    }
    store.save_many([demo])