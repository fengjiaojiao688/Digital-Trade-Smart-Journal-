from __future__ import annotations

from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
CORPUS_DIR = PROJECT_ROOT / "corpus"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
PROMPT_DIR = PROJECT_ROOT / "prompts"


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_sources() -> list[dict]:
    """扫描 config/ 下所有 sources.*.yaml 文件，合并所有数据源。"""
    all_sources: list[dict] = []
    for source_file in sorted(CONFIG_DIR.glob("sources.*.yaml")):
        sources = load_yaml(source_file).get("sources", [])
        all_sources.extend(sources)
    return all_sources


def load_keywords() -> dict[str, list[str]]:
    return load_yaml(CONFIG_DIR / "keywords.yaml").get("keywords", {})


def load_scheduler_config() -> dict:
    """加载调度器配置，如果文件不存在则返回默认值。"""
    config_path = CONFIG_DIR / "scheduler.yaml"
    if not config_path.exists():
        return {
            "schedule": {
                "interval": "daily",
                "time": "08:00",
                "proxy_url": "http://127.0.0.1:7897",
                "limit_per_source": 10,
            }
        }
    return load_yaml(config_path)


def ensure_project_dirs() -> None:
    for path in [
        CORPUS_DIR / "raw",
        CORPUS_DIR / "text",
        CORPUS_DIR / "metadata",
        CORPUS_DIR / "outlines",
        CORPUS_DIR / "analyses",
        OUTPUT_DIR / "journals",
    ]:
        path.mkdir(parents=True, exist_ok=True)


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")

