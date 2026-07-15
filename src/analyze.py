from __future__ import annotations

import json

from src.config import load_prompt
from src.deepseek_client import DeepSeekClient
from src.corpus_store import CorpusStore


def analyze_document(doc: dict, store: CorpusStore, llm: DeepSeekClient | None = None) -> str:
    outline = store.read_outline(doc["id"]) or {}
    llm = llm or DeepSeekClient()
    if llm.enabled:
        prompt = load_prompt("analyze_rule_update.md")
        analysis = llm.chat(
            "你是严谨的数字贸易规则分析师。用中文输出 Markdown。",
            f"{prompt}\n\n资料元数据：\n{json.dumps(doc, ensure_ascii=False)}\n\n结构化大纲：\n{json.dumps(outline, ensure_ascii=False, indent=2)}",
        )
    else:
        analysis = heuristic_analysis(doc, outline)
    store.save_analysis(doc["id"], analysis)
    return analysis


def heuristic_analysis(doc: dict, outline: dict) -> str:
    topics = outline.get("digital_trade_relevance", {}).get("topics", [])
    topic_text = "、".join(topics) if topics else "数字贸易相关主题待进一步确认"
    summary = outline.get("rule_update_summary", [])
    if isinstance(summary, list):
        summary_text = "\n".join(f"- {item}" for item in summary[:5])
    else:
        summary_text = str(summary)

    risk = "中" if topics else "低"
    return f"""# {doc.get("title", "未命名资料")}

## 核心含义
该资料来自 {doc.get("source_name", "")}，与 {topic_text} 相关。当前版本使用启发式分析，适合初筛；若要形成最终期刊，建议接入 DeepSeek 后重新分析。

## 规则更新摘要
{summary_text}

## 对跨境数据流动的影响
如果资料涉及 Data Act、GDPR、数据共享、国际数据传输或云服务规则，应重点关注是否改变企业的数据访问、共享、转移和留存义务。

## 对中国企业的启示
面向欧盟市场的跨境电商、平台企业、云服务商和 AI 服务商，需要关注该资料是否带来新的透明度义务、数据治理要求或合规证明要求。

## 风险等级
{risk}。判断依据是关键词命中主题数量和资料来源权威性；仍需结合正式法规文本核验。

## 后续观察
- 是否出现正式法规文本、实施条例或委员会指南。
- 是否明确生效时间、过渡期和监管机构。
- 是否影响非欧盟企业的数据处理和数字服务提供。

## 来源
{doc.get("url", "")}
"""

