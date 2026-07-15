from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urljoin

import feedparser
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.text_cleaner import html_to_text


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
    "Cache-Control": "no-cache",
    "Sec-Ch-Ua": (
        '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"'
    ),
}

BAD_LINK_TITLES = {
    # 英文
    "skip to main content",
    "en",
    "english",
    "select your language",
    "close",
    "search",
    "menu",
    "home",
    # 中文
    "跳转到主要内容",
    "关闭",
    "搜索",
    "首页",
    "返回首页",
    "更多",
    "查看详情",
    "点击查看",
    "阅读全文",
    "上一页",
    "下一页",
    "末页",
    "无障碍",
    "长辈版",
    "繁體",
    "简体",
}


# 中英文月份名映射
_EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}


def _extract_date(html: str) -> str:
    """从 HTML 中提取发布日期，返回 ISO 格式字符串 (YYYY-MM-DD) 或空字符串。"""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n")

    # 1) meta 标签
    for meta in soup.find_all("meta"):
        prop = (meta.get("property") or "").lower()
        name = (meta.get("name") or "").lower()
        content = (meta.get("content") or "").strip()
        if not content:
            continue
        if any(tag in prop or tag in name for tag in (
            "article:published_time", "publishdate", "pubdate", "dc.date",
            "citation_publication_date", "date",
        )):
            parsed = _try_iso_date(content)
            if parsed:
                return parsed

    # 2) <time> 标签
    for t in soup.find_all("time"):
        dt = t.get("datetime", "")
        if dt:
            parsed = _try_iso_date(dt)
            if parsed:
                return parsed

    # 3) 中文：YYYY年MM月DD日
    m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    # 4) 英文：DD Month YYYY
    m = re.search(
        r"(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})",
        text, re.IGNORECASE,
    )
    if m:
        day, month_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        month = _EN_MONTHS.get(month_name, 1)
        return f"{year:04d}-{month:02d}-{day:02d}"

    # 5) 英文：Month DD, YYYY
    m = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})",
        text, re.IGNORECASE,
    )
    if m:
        month_name, day, year = m.group(1).lower(), int(m.group(2)), int(m.group(3))
        month = _EN_MONTHS.get(month_name, 1)
        return f"{year:04d}-{month:02d}-{day:02d}"

    # 6) ISO: YYYY-MM-DD
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    return ""


def _try_iso_date(raw: str) -> str:
    """尝试从 ISO 格式或类 ISO 字符串中提取日期。"""
    raw = raw.strip()
    # 2026-06-12 或 2026-06-12T17:00:00
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    # 2026/06/12
    m = re.match(r"(\d{4})/(\d{2})/(\d{2})", raw)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


def build_proxies(proxy_url: str | None = None) -> dict[str, str] | None:
    if not proxy_url:
        return None
    return {"http": proxy_url, "https": proxy_url}


def build_session(proxy_url: str | None = None, accept: str | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    if accept:
        session.headers["Accept"] = accept
    session.proxies.update(build_proxies(proxy_url) or {})
    retry = Retry(
        total=2,
        connect=2,
        read=2,
        backoff_factor=0.7,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def fetch_url(
    url: str,
    timeout: int = 25,
    proxy_url: str | None = None,
    accept: str | None = None,
) -> tuple[str, str]:
    response = build_session(proxy_url, accept=accept).get(url, timeout=timeout)
    response.raise_for_status()
    # 始终使用 chardet 自动检测编码（apparent_encoding），
    # 优先于服务器声明的编码。EU 网站偶尔会误报 encoding。
    if response.apparent_encoding:
        response.encoding = response.apparent_encoding
    elif response.encoding is None or response.encoding.lower() == "iso-8859-1":
        response.encoding = "utf-8"
    content_type = response.headers.get("content-type", "")
    return response.text, content_type


def collect_rss(source: dict, limit: int = 20, proxy_url: str | None = None) -> list[dict]:
    raw_feed, _ = fetch_url(source["url"], proxy_url=proxy_url, accept="application/rss+xml")
    feed = feedparser.parse(raw_feed)
    records = []
    for entry in feed.entries[:limit]:
        title = entry.get("title", "Untitled")
        if not title or str(title).strip().startswith("$"):
            continue
        url = entry.get("link", source["url"])
        summary = entry.get("summary", "")
        published = entry.get("published", entry.get("updated", ""))
        raw = summary
        text = html_to_text(summary) if summary else title
        records.append(
            {
            "title": html_to_text(title),
                "url": url,
                "published_date": published,
                "raw_content": raw,
                "text": text,
                "source": source,
                "collected_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return records


def collect_cellar_rss(source: dict, limit: int = 20, proxy_url: str | None = None) -> list[dict]:
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=30)
    params = urlencode(
        {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "type": "UPDATE",
            "wemiClasses": "work,event",
        }
    )
    rss_source = {**source, "url": f"{source['url']}?{params}"}
    return collect_rss(rss_source, limit=limit, proxy_url=proxy_url)


def collect_policy_page(source: dict, limit: int = 12, proxy_url: str | None = None) -> list[dict]:
    html, _ = fetch_url(source["url"], proxy_url=proxy_url)
    soup = BeautifulSoup(html, "html.parser")
    page_title = soup.title.get_text(" ", strip=True) if soup.title else source["name"]
    page_text = html_to_text(html)
    pub_date = _extract_date(html)
    return [_record(page_title, source["url"], pub_date, html, page_text, source)]


def collect_news_listing(source: dict, limit: int = 12, proxy_url: str | None = None) -> list[dict]:
    html, _ = fetch_url(source["url"], proxy_url=proxy_url)
    soup = BeautifulSoup(html, "html.parser")
    links = _extract_relevant_links(
        soup, source["url"], source.get("link_pattern", ""), limit,
        filter_keywords=source.get("filter_keywords", True),
        link_keywords=source.get("link_keywords"),
    )
    # 并发抓取文章（ThreadPoolExecutor，最多 4 线程）
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _fetch_one(title_url):
        title, url = title_url
        try:
            article_html, _ = fetch_url(url, proxy_url=proxy_url)
            article_soup = BeautifulSoup(article_html, "html.parser")
            article_title = article_soup.title.get_text(" ", strip=True) if article_soup.title else title
            article_text = html_to_text(article_html)
            pub_date = _extract_date(article_html)
            if len(article_text) >= 200:
                return _record(article_title, url, pub_date, article_html, article_text, source)
        except Exception as exc:
            return {"_error": f"{url}: {exc}"}
        return None

    records = []
    article_errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_fetch_one, item): item for item in links}
        for f in as_completed(futures):
            result = f.result()
            if result is None:
                continue
            if isinstance(result, dict) and "_error" in result:
                article_errors.append(result["_error"])
            else:
                records.append(result)

    # 如果全失败，向上报告
    if article_errors and not records:
        raise RuntimeError(
            f"{source['name']}: all {len(article_errors)} article fetches failed. "
            f"First error: {article_errors[0][:120]}"
        )
    return records


def _extract_relevant_links(
    soup: BeautifulSoup,
    base_url: str,
    link_pattern: str,
    limit: int,
    filter_keywords: bool = True,
    link_keywords: list[str] | None = None,
) -> list[tuple[str, str]]:
    keywords = link_keywords if link_keywords else [
        # 英文关键词（数字贸易 / 数据治理 / 平台监管 / AI）
        "digital", "data", "trade", "privacy", "platform",
        "ai act", "data act", "cross-border", "e-commerce", "cybersecurity",
        "internet", "online", "algorithm", "cloud", "semiconductor", "chip",
        "governance", "regulation", "enforcement", "GDPR", "DMA", "DSA",
        "telecom", "broadband", "innovation", "artificial intelligence",
        "generative", "sovereignty", "electronic",
        # 中文关键词
        "数字", "数据", "跨境", "贸易", "电子商务", "隐私",
        "个人信息", "平台", "人工智能", "AI", "云", "安全",
        "标准", "法规", "条例", "出境", "评估", "保护",
        "合规", "通知", "公告", "意见", "网络", "互联网",
        "信息化", "监管", "执法", "算法", "生成式",
        "数字中国", "数据要素", "主权", "清朗", "治理",
        "处罚", "约谈", "通报", "指导", "指南", "规范",
        "创新", "传输", "模型", "技术", "密码", "关键信息",
        "网信", "数字经济",
    ]
    seen = set()
    results = []
    for a in soup.find_all("a", href=True):
        title = a.get_text(" ", strip=True)
        href = urljoin(base_url, a["href"])
        normalized_title = title.strip().lower()
        haystack = f"{title} {href}".lower()
        if not title or href in seen or normalized_title in BAD_LINK_TITLES:
            continue
        if link_pattern and link_pattern not in href:
            continue
        if not filter_keywords or any(keyword in haystack for keyword in keywords):
            seen.add(href)
            results.append((title, href))
        if len(results) >= limit:
            break
    return results


def _record(
    title: str,
    url: str,
    published_date: str,
    raw_content: str,
    text: str,
    source: dict,
) -> dict:
    return {
        "title": title,
        "url": url,
        "published_date": published_date,
        "raw_content": raw_content,
        "text": text,
        "source": source,
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


# ---- collector (dispatcher) ----

def collect_source(source: dict, limit: int = 20, proxy_url: str | None = None) -> list[dict]:
    if source["type"] == "rss":
        return collect_rss(source, limit=limit, proxy_url=proxy_url)
    if source["type"] == "cellar_rss":
        return collect_cellar_rss(source, limit=limit, proxy_url=proxy_url)
    if source["type"] == "policy_page":
        return collect_policy_page(source, limit=limit, proxy_url=proxy_url)
    if source["type"] == "news_listing":
        return collect_news_listing(source, limit=limit, proxy_url=proxy_url)
    if source["type"] == "case_listing":
        # case_listing 与 news_listing 共用同一抓取逻辑：
        # 从列表页提取链接 → 逐篇抓取正文
        return collect_news_listing(source, limit=limit, proxy_url=proxy_url)
    raise ValueError(f"Unsupported source type: {source['type']}")


def collect_all(
    sources: list[dict],
    limit_per_source: int = 20,
    proxy_url: str | None = None,
) -> tuple[list[dict], list[str]]:
    records = []
    errors = []
    for source in sources:
        if source.get("enabled") is False:
            continue
        try:
            records.extend(collect_source(source, limit=limit_per_source, proxy_url=proxy_url))
        except Exception as exc:
            errors.append(f"{source['name']}: {exc}")
    return records, errors