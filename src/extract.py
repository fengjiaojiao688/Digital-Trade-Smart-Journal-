from __future__ import annotations

import json
import re

from src.config import load_keywords, load_prompt
from src.deepseek_client import DeepSeekClient
from src.corpus_store import CorpusStore
from src.text_cleaner import compact_for_llm, compact_for_llm_smart


def extract_outline(doc: dict, store: CorpusStore, llm: DeepSeekClient | None = None) -> dict:
    text = store.read_text(doc["id"])
    llm = llm or DeepSeekClient()
    if llm.enabled:
        prompt = load_prompt("extract_outline.md")
        keywords = load_keywords()
        compact_text = compact_for_llm_smart(text, keywords)
        result = llm.chat(
            "你只输出 JSON，不要输出 Markdown 代码块。",
            f"{prompt}\n\n资料元数据：\n{json.dumps(doc, ensure_ascii=False)}\n\n资料正文：\n{compact_text}",
        )
        outline = _parse_json_or_wrap(result)
    else:
        outline = heuristic_outline(doc, text)
    store.save_outline(doc["id"], outline)
    return outline


def heuristic_outline(doc: dict, text: str) -> dict:
    keywords = load_keywords()
    hits = {}
    lower = text.lower()
    for topic, words in keywords.items():
        matched = [word for word in words if word.lower() in lower]
        if matched:
            hits[topic] = matched

    sentences = split_sentences(text)
    relevant = [s for s in sentences if any(word.lower() in s.lower() for words in keywords.values() for word in words)]
    summary = relevant[:5] or sentences[:5]

    return {
        "basic_info": {
            "title": doc.get("title", ""),
            "source": doc.get("source_name", ""),
            "published_date": doc.get("published_date", ""),
            "document_type": doc.get("document_type", ""),
            "institutions": ["European Union", "European Commission"],
        },
        "rule_update_summary": summary,
        "digital_trade_relevance": {
            "topics": list(hits.keys()),
            "matched_keywords": hits,
        },
        "business_trade_impact": [
            "需要结合原文进一步判断合规义务、数据传输限制、平台责任和市场准入影响。",
            "若文本涉及 Data Act、GDPR、Digital Services Act 或 Digital Markets Act，应优先评估企业数据处理和跨境服务安排。",
        ],
        "relationship_with_existing_rules": [
            "待与 EUR-Lex 正式法规文本和欧盟委员会政策说明交叉核验。"
        ],
        "follow_up_questions": [
            "该文件是否具有法律约束力，还是政策说明或新闻稿？",
            "是否设定了新的实施日期、过渡期或合规门槛？",
            "是否影响非欧盟企业向欧盟提供数字服务或进行数据传输？",
        ],
        "llm_used": False,
    }


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    return [part.strip() for part in parts if len(part.strip()) > 40]


def _parse_json_or_wrap(content: str) -> dict:
    content = content.strip()
    content = re.sub(r"^```json\s*|\s*```$", "", content, flags=re.IGNORECASE | re.MULTILINE)
    try:
        payload = json.loads(content)
        if isinstance(payload, dict):
            payload["llm_used"] = True
            return payload
    except json.JSONDecodeError:
        pass
    return {"llm_used": True, "raw_outline": content}
