from __future__ import annotations

import json
from pathlib import Path

from src.config import CORPUS_DIR, ensure_project_dirs
from src.text_cleaner import stable_id


LOW_QUALITY_TITLES = {
    "skip to main content",
    "en",
    "english",
    "select your language",
    "close",
    "search",
    "menu",
    "home",
}


class CorpusStore:
    def __init__(self, root: Path = CORPUS_DIR):
        self.root = root
        ensure_project_dirs()

    def save_record(self, record: dict) -> dict:
        source = record["source"]
        doc_id = stable_id(source["id"], record.get("url", ""), record.get("title", ""), source.get("jurisdiction", "EU"))
        metadata = {
            "id": doc_id,
            "title": record.get("title", ""),
            "source_id": source["id"],
            "source_name": source["name"],
            "source_url": source["url"],
            "url": record.get("url", ""),
            "published_date": record.get("published_date", ""),
            "collected_at": record.get("collected_at", ""),
            "jurisdiction": source.get("jurisdiction", "EU"),
            "document_type": source.get("type", "unknown"),
            "reliability": source.get("reliability", ""),
            "raw_path": str(self.root / "raw" / f"{doc_id}.txt"),
            "text_path": str(self.root / "text" / f"{doc_id}.txt"),
            "metadata_path": str(self.root / "metadata" / f"{doc_id}.json"),
            "outline_path": str(self.root / "outlines" / f"{doc_id}.json"),
            "analysis_path": str(self.root / "analyses" / f"{doc_id}.md"),
        }
        Path(metadata["raw_path"]).write_text(record.get("raw_content", ""), encoding="utf-8")
        Path(metadata["text_path"]).write_text(record.get("text", ""), encoding="utf-8")
        Path(metadata["metadata_path"]).write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return metadata

    def save_many(self, records: list[dict]) -> list[dict]:
        saved = []
        seen = {item["id"] for item in self.list_metadata()}
        for record in records:
            source = record["source"]
            from src.text_cleaner import stable_id
            candidate_id = stable_id(source["id"], record.get("url", ""), record.get("title", ""))
            if candidate_id in seen:
                continue
            meta = self.save_record(record)
            saved.append(meta)
            seen.add(meta["id"])
        return saved

    def list_metadata(self) -> list[dict]:
        items = []
        for path in sorted((self.root / "metadata").glob("*.json")):
            try:
                items.append(json.loads(path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return sorted(items, key=lambda item: item.get("collected_at", ""), reverse=True)

    def read_text(self, doc_id: str) -> str:
        return (self.root / "text" / f"{doc_id}.txt").read_text(encoding="utf-8")

    def save_outline(self, doc_id: str, outline: dict) -> Path:
        path = self.root / "outlines" / f"{doc_id}.json"
        path.write_text(json.dumps(outline, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def save_analysis(self, doc_id: str, analysis: str) -> Path:
        path = self.root / "analyses" / f"{doc_id}.md"
        path.write_text(analysis, encoding="utf-8")
        return path

    def read_outline(self, doc_id: str) -> dict | None:
        path = self.root / "outlines" / f"{doc_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def read_analysis(self, doc_id: str) -> str:
        path = self.root / "analyses" / f"{doc_id}.md"
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def remove_low_quality_records(self) -> int:
        removed = 0
        for doc in self.list_metadata():
            title = doc.get("title", "").strip().lower()
            text_path = Path(doc["text_path"])
            raw_path = Path(doc["raw_path"])
            text_len = text_path.stat().st_size if text_path.exists() else 0
            raw_len = raw_path.stat().st_size if raw_path.exists() else 0
            is_bad_title = title in LOW_QUALITY_TITLES or len(title) <= 3
            is_empty_link_stub = text_len < 80 and raw_len == 0
            is_thin_generic_page = text_len < 200 and doc.get("source_id") == "commission_press_corner"
            is_old_news_listing = (
                doc.get("source_id") == "eu_digital_strategy_news"
                and doc.get("url", "").rstrip("/").endswith("/en/news")
            )
            if is_bad_title or is_empty_link_stub or is_thin_generic_page or is_old_news_listing:
                for key in ["raw_path", "text_path", "metadata_path", "outline_path", "analysis_path"]:
                    path = Path(doc[key])
                    if path.exists():
                        path.unlink()
                removed += 1
        return removed
