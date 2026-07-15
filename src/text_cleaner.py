from __future__ import annotations

import hashlib
import re

from bs4 import BeautifulSoup


# EU 官方网站常见的导航/无障碍样板文字行（精确匹配，不区分大小写）
BOILERPLATE_LINES = {
    "skip to main content",
    "en",
    "english",
    "close",
    "select your language",
    "menu",
    "home",
    "search",
    "share this page",
    "european commission",
    "this site is managed by",
    "follow us",
    "about this site",
    "contact the european commission",
    "accessibility",
    "legal notice",
    "cookies policy",
    "top",
    "back to top",
    "previous",
    "next",
    "print",
    "pdf",
    "share",
    # 中文网站常见
    "跳转到主要内容",
    "无障碍",
    "长辈版",
    "繁體",
    "简体",
    "关闭",
    "搜索",
    "首页",
    "返回首页",
    "上一页",
    "下一页",
    "更多",
    "设为首页",
    "加入收藏",
    "网站地图",
    "联系我们",
    "关于我们",
    "法律声明",
    "隐私声明",
    "京icp备",
    "政府网站标识码",
    "公安机关备案号",
    "主办单位",
    # 中国政府网站面包屑导航 & 操作按钮
    "手机版",
    "繁体",
    "首 页",
    "当前位置：",
    "正文",
    "时政要闻",
    "网信政务",
    "互动服务",
    "热点专题",
    "来源：",
    "【打印】",
    "【纠错】",
    "打印本页",
    "关闭窗口",
    "微信",
    "微博",
    "分享：",
    "放大",
    "缩小",
    "默认",
    "语音播报",
    "中央精神",
    "网信要闻",
    "政策文件",
    "标准规范",
    "工作动态",
}


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()
    text = soup.get_text("\n")
    return normalize_text(text)


def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    # 过滤空行和导航样板文字
    lines = [
        line
        for line in lines
        if line and line.lower().strip() not in BOILERPLATE_LINES
    ]
    # 合并连续空行
    result = "\n".join(lines)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result


def compact_for_llm(text: str, max_chars: int = 12000) -> str:
    """简单头尾截取策略（保留作为 fallback）。"""
    text = normalize_text(text)
    if len(text) <= max_chars:
        return text
    head = text[: max_chars // 2]
    tail = text[-max_chars // 2 :]
    return f"{head}\n\n[...中间内容已省略...]\n\n{tail}"


def compact_for_llm_smart(
    text: str,
    keywords: dict[str, list[str]] | None = None,
    max_chars: int = 14000,
) -> str:
    """智能压缩：优先保留关键词命中段落 + 开头 + 结尾。

    策略：
    1. 开头部分（前 ~15%，通常是摘要/背景）始终保留
    2. 结尾部分（后 ~10%，通常是结论/生效日期）始终保留
    3. 正文部分按段落切分，关键词命中段落优先保留
    4. 剩余空间用非命中段落填充（保持上下文连贯）
    5. 总字符数不超过 max_chars

    Args:
        text: 原始文本
        keywords: {主题: [关键词列表]}，来自 keywords.yaml
        max_chars: 最大保留字符数

    Returns:
        压缩后的文本
    """
    text = normalize_text(text)
    if len(text) <= max_chars:
        return text

    # 收集所有关键词
    all_keywords: list[str] = []
    if keywords:
        for words in keywords.values():
            all_keywords.extend(w.lower() for w in words)

    # 按段落切分（空行分隔）
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    if len(paragraphs) <= 1:
        # 单段落文本，直接用旧策略
        return compact_for_llm(text, max_chars)

    n = len(paragraphs)

    # 开头保留：前 15% 段落（至少 1 段，最多 3 段）
    head_count = max(1, min(3, n // 7))
    head_paras = paragraphs[:head_count]

    # 结尾保留：后 10% 段落（至少 1 段，最多 2 段）
    tail_count = max(1, min(2, n // 10))
    tail_paras = paragraphs[-tail_count:] if n > head_count + tail_count else []

    # 中间段落：按关键词命中分类
    middle_start = head_count
    middle_end = n - tail_count if tail_paras else n
    middle_paras = paragraphs[middle_start:middle_end]

    if all_keywords:
        middle_lower = [(p.lower(), p) for p in middle_paras]
        # 命中段落（至少命中 1 个关键词）
        hit_paras = [
            orig
            for lower, orig in middle_lower
            if any(kw in lower for kw in all_keywords)
        ]
        # 未命中段落
        miss_paras = [
            orig
            for lower, orig in middle_lower
            if not any(kw in lower for kw in all_keywords)
        ]
    else:
        hit_paras = []
        miss_paras = list(middle_paras)

    # 组装：开头 + 命中段落 + 未命中段落（直到填满）+ 结尾
    result_parts: list[str] = []
    char_budget = max_chars

    # 开头（必须保留）
    for p in head_paras:
        if char_budget <= 0:
            break
        result_parts.append(p)
        char_budget -= len(p) + 2  # +2 for separator

    # 分隔标记
    if hit_paras or miss_paras:
        result_parts.append("\n[...正文内容...]\n")
        char_budget -= 20

    # 命中段落（优先，放在未命中段落之前——LLM 更关注 prompt 前部）
    for p in hit_paras:
        cost = len(p) + 2
        if char_budget >= cost:
            result_parts.append(p)
            char_budget -= cost
        elif char_budget > 200:
            result_parts.append(p[: char_budget - 4] + "...")
            char_budget = 0
            break

    # 未命中段落（填充剩余空间，从中间均匀采样以保持上下文）
    if char_budget > 200 and miss_paras:
        result_parts.append("\n[...补充背景...]\n")
        char_budget -= 20

        # 均匀采样未命中段落
        sample_count = min(len(miss_paras), 10)
        step = max(1, len(miss_paras) // sample_count) if sample_count else 1
        sampled_miss = miss_paras[::step]

        for p in sampled_miss:
            cost = len(p) + 2
            if char_budget >= cost:
                result_parts.append(p)
                char_budget -= cost
            elif char_budget > 100:
                result_parts.append(p[: char_budget - 4] + "...")
                char_budget = 0
                break

    # 结尾（必须保留）
    if tail_paras and char_budget > 100:
        result_parts.append("\n[...结尾部分...]\n")
        char_budget -= 20
        for p in tail_paras:
            if char_budget >= len(p) + 2:
                result_parts.append(p)
                char_budget -= len(p) + 2
            elif char_budget > 100:
                result_parts.append(p[: char_budget - 4] + "...")
                break

    return "\n\n".join(result_parts)


# ---- dedup ----

def slugify(text: str, max_len: int = 72) -> str:
    text = text.lower()
    text = re.sub(r"https?://", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text[:max_len].strip("-") or "document"


_JURISDICTION_PREFIX = {
    "EU": "eu", "China": "cn", "United States": "us",
    "International": "int", "Cross-border": "xbr",
}


def stable_id(source_id: str, url: str, title: str, jurisdiction: str = "EU") -> str:
    payload = f"{source_id}|{url}|{title}".encode("utf-8", errors="ignore")
    digest = hashlib.sha1(payload).hexdigest()[:12]
    prefix = _JURISDICTION_PREFIX.get(jurisdiction, "xx")
    return f"{prefix}_{slugify(source_id, 24)}_{digest}"