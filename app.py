from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from src.config import PROJECT_ROOT, ensure_project_dirs, load_sources
from src.deepseek_client import DeepSeekClient
from src.analyze import analyze_document
from src.collect import run_collection, seed_demo_data
from src.extract import extract_outline
from src.cases import attach_cases_to_topics, search_cases_for_topic
from src.journal import (
    assemble_journal,
    extract_journal_topics,
    generate_journal,
    generate_journal_outline,
    write_journal_section,
)
from src.scheduler import get_last_run_info
from src.corpus_store import CorpusStore


st.set_page_config(
    page_title="数字贸易规则智能期刊",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_project_dirs()
store = CorpusStore()
default_llm = DeepSeekClient()


def refresh_docs() -> list[dict]:
    return store.list_metadata()


# ── 全局样式 ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;600;700&family=Inter:wght@300;400;500;600&display=swap');

/* 根变量 */
:root {
    --navy:      #0A1628;
    --navy-mid:  #112240;
    --navy-lite: #1A3258;
    --gold:      #C9A84C;
    --gold-dim:  #8B6914;
    --surface:   #F0F4FF;
    --surface2:  #E4EAFC;
    --ink:       #0D1117;
    --ink-muted: #4A5568;
    --blue:      #4A6FA5;
    --blue-lite: #6B8CBE;
    --risk-hi:   #C0392B;
    --risk-mid:  #D68910;
    --risk-lo:   #1E8449;
    --border:    #D0D9EE;
    --radius:    8px;
}

/* 全局重置 */
html, body, [class*="css"] {
    font-family: 'Inter', 'Noto Serif SC', sans-serif;
}
.stApp {
    background: var(--surface);
}

/* ── 侧边栏 ─────────────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background: var(--navy) !important;
    border-right: 1px solid var(--navy-lite);
}
[data-testid="stSidebar"] * {
    color: #C8D6EF !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: var(--gold) !important;
    font-family: 'Noto Serif SC', serif !important;
    letter-spacing: 0.04em;
}
[data-testid="stSidebar"] .stMarkdown p {
    font-size: 0.82rem;
    line-height: 1.6;
    color: #8FA8CC !important;
}
[data-testid="stSidebar"] .stTextInput input,
[data-testid="stSidebar"] .stSelectbox select,
[data-testid="stSidebar"] .stNumberInput input {
    background: var(--navy-mid) !important;
    border: 1px solid var(--navy-lite) !important;
    color: #E2EAF8 !important;
    border-radius: var(--radius);
}
[data-testid="stSidebar"] .stCheckbox label {
    color: #A8C0E0 !important;
}
[data-testid="stSidebar"] hr {
    border-color: var(--navy-lite) !important;
    margin: 0.8rem 0;
}
[data-testid="stSidebar"] .stAlert {
    background: var(--navy-mid) !important;
    border-left: 3px solid var(--gold) !important;
}

/* ── 主区域 ─────────────────────────────────────────────────── */
.block-container {
    padding: 0 !important;
    max-width: 100% !important;
}

/* ── 报头 ── */
.masthead {
    background: var(--navy);
    color: white;
    padding: 2rem 2.5rem 1.6rem;
    border-bottom: 3px solid var(--gold);
    display: flex;
    align-items: flex-end;
    gap: 2.5rem;
}
.masthead-title {
    font-family: 'Noto Serif SC', serif;
    font-size: 2rem;
    font-weight: 700;
    color: white;
    letter-spacing: 0.06em;
    line-height: 1.1;
    white-space: nowrap;
}
.masthead-sub {
    font-size: 0.75rem;
    color: var(--gold);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    font-family: 'Inter', sans-serif;
    font-weight: 500;
    margin-top: 0.3rem;
}
.masthead-rule {
    border: none;
    border-top: 1px solid var(--navy-lite);
    flex: 1;
    margin-bottom: 0.6rem;
}
.masthead-meta {
    display: flex;
    gap: 2rem;
    align-items: center;
    flex-shrink: 0;
}
.masthead-stat {
    text-align: center;
}
.masthead-stat-num {
    font-size: 1.6rem;
    font-weight: 600;
    color: var(--gold);
    font-family: 'Inter', sans-serif;
    line-height: 1;
}
.masthead-stat-label {
    font-size: 0.68rem;
    color: #6B8CBE;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-top: 0.2rem;
}

/* ── 选项卡 ─────────────────────────────────────────────────── */
.stTabs {
    padding: 0 2.5rem;
}
[data-testid="stTab"] {
    padding: 0.75rem 1.5rem !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    color: var(--ink-muted) !important;
    border-bottom: 2px solid transparent !important;
    letter-spacing: 0.02em;
}
[data-testid="stTab"][aria-selected="true"] {
    color: var(--navy) !important;
    border-bottom-color: var(--gold) !important;
    font-weight: 600 !important;
}
[data-testid="stTabContent"] {
    padding: 2rem 0;
}

/* ── 卡片 ── */
.card {
    background: white;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1.4rem 1.6rem;
    margin-bottom: 1.2rem;
    box-shadow: 0 1px 4px rgba(10,22,40,0.06);
}
.card-title {
    font-family: 'Noto Serif SC', serif;
    font-size: 1rem;
    font-weight: 700;
    color: var(--navy);
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}
.card-body {
    font-size: 0.85rem;
    color: var(--ink-muted);
    line-height: 1.7;
}

/* ── 节标题 ── */
.section-eyebrow {
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--gold-dim);
    margin-bottom: 0.4rem;
    font-family: 'Inter', sans-serif;
}
.section-heading {
    font-family: 'Noto Serif SC', serif;
    font-size: 1.25rem;
    font-weight: 700;
    color: var(--navy);
    margin-bottom: 0.3rem;
    line-height: 1.3;
}
.section-caption {
    font-size: 0.82rem;
    color: var(--ink-muted);
    margin-bottom: 1.4rem;
    line-height: 1.6;
}

/* ── 按钮 ── */
.stButton > button {
    border-radius: var(--radius) !important;
    font-weight: 500 !important;
    font-size: 0.84rem !important;
    letter-spacing: 0.02em !important;
    transition: all 0.15s ease !important;
    border: 1px solid var(--border) !important;
    background: white !important;
    color: var(--navy) !important;
    padding: 0.5rem 1.1rem !important;
}
.stButton > button:hover {
    background: var(--surface2) !important;
    border-color: var(--blue-lite) !important;
    color: var(--navy) !important;
}
.stButton > button[kind="primary"] {
    background: var(--navy) !important;
    color: white !important;
    border-color: var(--navy) !important;
}
.stButton > button[kind="primary"]:hover {
    background: var(--navy-mid) !important;
    border-color: var(--gold) !important;
}

/* ── 风险徽章 ── */
.badge {
    display: inline-block;
    padding: 0.18rem 0.6rem;
    border-radius: 4px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    font-family: 'Inter', sans-serif;
}
.badge-hi  { background: #FCE8E6; color: var(--risk-hi); }
.badge-mid { background: #FEF3CD; color: var(--risk-mid); }
.badge-lo  { background: #E8F8EE; color: var(--risk-lo); }
.badge-jur { background: var(--surface2); color: var(--navy); }

/* ── 议题卡片 ── */
.topic-card {
    background: white;
    border: 1px solid var(--border);
    border-left: 4px solid var(--gold);
    border-radius: 0 var(--radius) var(--radius) 0;
    padding: 1rem 1.3rem;
    margin-bottom: 0.8rem;
    transition: box-shadow 0.15s;
}
.topic-card:hover {
    box-shadow: 0 2px 12px rgba(10,22,40,0.10);
}
.topic-card-title {
    font-family: 'Noto Serif SC', serif;
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--navy);
    margin-bottom: 0.35rem;
}
.topic-card-summary {
    font-size: 0.82rem;
    color: var(--ink-muted);
    line-height: 1.65;
    margin-bottom: 0.6rem;
}
.topic-card-meta {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    align-items: center;
}

/* ── 数据源徽标行 ── */
.source-row {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.6rem 0;
    border-bottom: 1px solid var(--border);
    font-size: 0.83rem;
}
.source-row:last-child { border-bottom: none; }
.source-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
}
.dot-on  { background: #27AE60; }
.dot-off { background: #BDC3C7; }
.source-name { font-weight: 500; color: var(--navy); flex: 1; }
.source-jur  { font-size: 0.73rem; color: var(--ink-muted); }

/* ── 进度条美化 ── */
.stProgress > div > div {
    background: linear-gradient(90deg, var(--navy), var(--blue)) !important;
    border-radius: 4px !important;
}

/* ── 数据框 ── */
.stDataFrame {
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
}

/* ── 分割线 ── */
.divider {
    border: none;
    border-top: 1px solid var(--border);
    margin: 1.8rem 0;
}

/* ── 步骤指示器 ── */
.step-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin-bottom: 1.4rem;
}
.step-pill {
    background: var(--navy);
    color: var(--gold);
    font-size: 0.7rem;
    font-weight: 700;
    padding: 0.15rem 0.55rem;
    border-radius: 20px;
    font-family: 'Inter', sans-serif;
    letter-spacing: 0.06em;
    flex-shrink: 0;
}
.step-title {
    font-family: 'Noto Serif SC', serif;
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--navy);
}
.step-caption {
    font-size: 0.81rem;
    color: var(--ink-muted);
    margin-top: 0.1rem;
    line-height: 1.55;
}

/* ── 信息提示框 ── */
.info-box {
    background: #EEF4FF;
    border: 1px solid #C5D8F8;
    border-radius: var(--radius);
    padding: 0.85rem 1.1rem;
    font-size: 0.83rem;
    color: var(--navy);
    line-height: 1.6;
    margin: 0.8rem 0;
}
.warn-box {
    background: #FFF8EC;
    border: 1px solid #FAD894;
    border-radius: var(--radius);
    padding: 0.85rem 1.1rem;
    font-size: 0.83rem;
    color: #7D5A00;
    line-height: 1.6;
    margin: 0.8rem 0;
}

/* ── 期刊预览 ── */
.journal-preview {
    background: white;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 2rem 2.4rem;
    font-family: 'Noto Serif SC', serif;
    line-height: 1.85;
    color: var(--ink);
    max-height: 600px;
    overflow-y: auto;
}

/* ── JSON 代码块 ── */
.stCodeBlock {
    border-radius: var(--radius) !important;
    font-size: 0.8rem !important;
}

/* ── 隐藏 Streamlit 默认元素 ── */
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }
</style>
""", unsafe_allow_html=True)


# ── 辅助渲染函数 ────────────────────────────────────────────────────────────────

def risk_badge(level: str) -> str:
    mapping = {"高": "badge-hi", "中": "badge-mid", "低": "badge-lo"}
    return f'<span class="badge {mapping.get(level, "badge-lo")}">{level}风险</span>'


def jur_badge(jur: str) -> str:
    icons = {"EU": "🇪🇺", "China": "🇨🇳", "United States": "🇺🇸", "International": "🌐"}
    icon = icons.get(jur, "🌐")
    return f'<span class="badge badge-jur">{icon} {jur}</span>'


def step_header(num: str, title: str, caption: str = ""):
    st.markdown(f"""
<div class="step-row">
    <span class="step-pill">STEP {num}</span>
    <div>
        <div class="step-title">{title}</div>
        {'<div class="step-caption">' + caption + '</div>' if caption else ''}
    </div>
</div>
""", unsafe_allow_html=True)


def card(title: str, body: str, icon: str = ""):
    st.markdown(f"""
<div class="card">
    <div class="card-title">{icon + ' ' if icon else ''}{title}</div>
    <div class="card-body">{body}</div>
</div>
""", unsafe_allow_html=True)


def divider():
    st.markdown('<hr class="divider">', unsafe_allow_html=True)


# ── 数据 ────────────────────────────────────────────────────────────────────────
docs_all = refresh_docs()
sources_all = load_sources()
enabled_count = sum(1 for s in sources_all if s.get("enabled") is not False)
scheduler_info = get_last_run_info()


# ── 报头 ────────────────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="masthead">
    <div>
        <div class="masthead-title">数字贸易规则智能期刊</div>
        <div class="masthead-sub">Digital Trade Rules · AI-Powered Policy Intelligence</div>
    </div>
    <hr class="masthead-rule">
    <div class="masthead-meta">
        <div class="masthead-stat">
            <div class="masthead-stat-num">{len(docs_all)}</div>
            <div class="masthead-stat-label">语料条目</div>
        </div>
        <div class="masthead-stat">
            <div class="masthead-stat-num">{enabled_count}</div>
            <div class="masthead-stat-label">活跃数据源</div>
        </div>
        <div class="masthead-stat">
            <div class="masthead-stat-num">{len(sources_all)}</div>
            <div class="masthead-stat-label">总数据源</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)


# ── 侧边栏 ──────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ 系统配置")

    # DeepSeek
    st.markdown("**🤖 DeepSeek 模型**")
    deepseek_api_key = st.text_input(
        "API Key",
        value="",
        type="password",
        placeholder="留空则读取 .env 中的 DEEPSEEK_API_KEY",
    )
    deepseek_model = st.selectbox(
        "模型",
        options=["deepseek-chat", "deepseek-v4-pro"],
        index=0 if (default_llm.model or "deepseek-chat") == "deepseek-chat" else 1,
        help="deepseek-chat = V3 快速版；deepseek-v4-pro = V4 Pro 旗舰版（支持推理加强 + 思考模式）",
    )
    deepseek_base_url = st.text_input(
        "Base URL",
        value=default_llm.base_url or "https://api.deepseek.com/v1",
    )

    # V4 Pro 专属选项
    reasoning_effort = "high"
    use_thinking = False
    if deepseek_model == "deepseek-v4-pro":
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            reasoning_effort = st.selectbox(
                "推理强度",
                options=["high", "medium", "low"],
                index=0,
                help="high = 最深推理（更准确但更慢）；low = 快速推理",
            )
            use_reasoning = True
        with col_r2:
            use_thinking = st.checkbox(
                "思考模式 (thinking)",
                value=False,
                help="启用后模型会输出思考链（reasoning tokens），提高复杂分析质量但消耗更多 token",
            )

    is_v4 = deepseek_model == "deepseek-v4-pro"
    llm = DeepSeekClient(
        api_key=deepseek_api_key.strip() or None,
        model=deepseek_model.strip() or None,
        base_url=deepseek_base_url.strip() or None,
        reasoning_effort=reasoning_effort if is_v4 else None,
        enable_thinking=use_thinking if is_v4 else False,
    )
    if llm.enabled:
        extra = " + thinking" if (is_v4 and use_thinking) else ""
        st.markdown(
            f'<div class="info-box">✅ {deepseek_model}{extra} 已连接</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="warn-box">⚠️ 未配置 API Key，将使用启发式降级</div>', unsafe_allow_html=True)

    st.divider()

    # 代理
    st.markdown("**🌐 网络代理**")
    proxy_enabled = st.checkbox("启用爬虫代理", value=True)
    if proxy_enabled:
        c1, c2 = st.columns([2, 1])
        with c1:
            proxy_host = st.text_input("地址", value="127.0.0.1", label_visibility="collapsed")
        with c2:
            proxy_port = st.number_input("端口", min_value=1, max_value=65535, value=7897, step=1, label_visibility="collapsed")
        proxy_scheme = st.selectbox("协议", ["http", "socks5"], index=0, label_visibility="collapsed")
        proxy_url = f"{proxy_scheme}://{proxy_host.strip()}:{int(proxy_port)}"
        st.markdown(f'<div class="step-caption">当前代理：`{proxy_url}`</div>', unsafe_allow_html=True)
    else:
        proxy_url = None
        st.markdown('<div class="step-caption">代理未启用</div>', unsafe_allow_html=True)

    st.divider()

    # 数据源状态
    st.markdown("**📡 数据源状态**")
    jur_colors = {"EU": "#4A6FA5", "China": "#C0392B", "United States": "#27AE60", "International": "#8E44AD"}
    shown = 0
    for source in sources_all[:12]:
        is_on = source.get("enabled") is not False
        dot_cls = "dot-on" if is_on else "dot-off"
        jur = source.get("jurisdiction", "")
        st.markdown(f"""
<div class="source-row">
    <span class="source-dot {dot_cls}"></span>
    <span class="source-name">{source['name']}</span>
    <span class="source-jur">{jur}</span>
</div>""", unsafe_allow_html=True)
        shown += 1
    if len(sources_all) > 12:
        st.markdown(f'<div class="step-caption">…及另外 {len(sources_all)-12} 个数据源</div>', unsafe_allow_html=True)

    st.divider()

    # 调度器
    st.markdown("**⏰ 定时调度器**")
    if scheduler_info.get("last_run"):
        st.markdown(f'<div class="info-box">最近运行：{scheduler_info["last_run"]}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="warn-box">尚未运行定时抓取<br><code>python run_scheduler.py</code></div>', unsafe_allow_html=True)

    st.divider()
    st.markdown(f'<div class="step-caption">项目目录：<code>{PROJECT_ROOT}</code></div>', unsafe_allow_html=True)


# ── 主内容区 ────────────────────────────────────────────────────────────────────
st.markdown('<div style="padding: 0 2.5rem;">', unsafe_allow_html=True)

tab_collect, tab_corpus, tab_analyze, tab_journal = st.tabs([
    "📥  资料抓取",
    "📚  语料库",
    "🔍  抽取与分析",
    "📰  期刊生成",
])


# ════════════════════════════════════════════════════════════════════
# Tab 1 · 资料抓取
# ════════════════════════════════════════════════════════════════════
with tab_collect:
    step_header("1", "抓取最新政策资料",
                "从欧盟、中国、美国、WTO 等官方数据源抓取数字贸易规则更新，自动去重并存入语料库。")

    col_l, col_r = st.columns([1, 1], gap="large")

    with col_l:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("#### 抓取参数")
        limit = st.slider("每个数据源最多抓取条数", min_value=1, max_value=30, value=8,
                          help="建议首次运行设置为 5–10 条，验证数据源可达性后再增加。")

        colA, colB = st.columns(2)
        with colA:
            if st.button("🔄 抓取最新资料", type="primary", use_container_width=True):
                with st.spinner("正在连接数据源并抓取…"):
                    saved, errors = run_collection(limit_per_source=limit, proxy_url=proxy_url)
                if saved:
                    st.success(f"✅ 新增 **{len(saved)}** 条语料")
                else:
                    st.info("本次未发现新资料（已全部去重）")
                if errors:
                    with st.expander(f"⚠️ {len(errors)} 个数据源抓取失败"):
                        for e in errors:
                            st.markdown(f"- `{e}`")
        with colB:
            if st.button("📝 写入演示语料", use_container_width=True, key="demo_tab1"):
                seed_demo_data(store)
                st.success("✅ 演示语料已写入")

        st.markdown('</div>', unsafe_allow_html=True)

    with col_r:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("#### 使用说明")
        st.markdown("""
<div class="card-body">
<b>建议流程：</b><br>
① 确保代理已配置（欧盟/WTO 数据源需要）<br>
② 点击「抓取最新资料」，首次建议抓取 5–8 条<br>
③ 在「语料库」标签确认内容质量<br>
④ 如网络不可用，先用「演示语料」跑通流程<br><br>
<b>定时抓取：</b><br>
运行 <code>python run_scheduler.py</code> 启动后台调度器，每日自动抓取无需手动操作。
</div>
""", unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    divider()

    # 数据源概览
    st.markdown('<div class="section-eyebrow">数据源概览</div>', unsafe_allow_html=True)
    jur_groups: dict[str, list[dict]] = {}
    for s in sources_all:
        jur = s.get("jurisdiction", "其他")
        jur_groups.setdefault(jur, []).append(s)

    cols = st.columns(len(jur_groups))
    for col, (jur, srcs) in zip(cols, jur_groups.items()):
        with col:
            on = sum(1 for s in srcs if s.get("enabled") is not False)
            st.markdown(f"""
<div class="card" style="text-align:center;">
    <div class="masthead-stat-num" style="font-size:1.4rem;">{on}/{len(srcs)}</div>
    <div class="masthead-stat-label">{jur}</div>
    <div style="margin-top:.6rem;">{jur_badge(jur)}</div>
</div>
""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════
# Tab 2 · 语料库
# ════════════════════════════════════════════════════════════════════
with tab_corpus:
    docs = refresh_docs()
    step_header("2", "查看与管理语料库",
                f"当前共 {len(docs)} 条语料，按采集时间倒序排列。")

    if not docs:
        st.markdown('<div class="warn-box">⚠️ 语料库为空。请先在「资料抓取」标签中抓取数据，或写入演示语料。</div>',
                    unsafe_allow_html=True)
    else:
        # 顶部统计
        dated = [d for d in docs if d.get("published_date")]
        dates = sorted(set(d["published_date"] for d in dated)) if dated else []

        col1, col2, col3 = st.columns(3)
        with col1:
            card("语料总数", f"<b style='font-size:1.6rem;color:var(--navy)'>{len(docs)}</b> 条", "📄")
        with col2:
            card("有日期语料", f"<b style='font-size:1.6rem;color:var(--navy)'>{len(dated)}</b> 条", "📅")
        with col3:
            date_range = f"{dates[0]} ~ {dates[-1]}" if dates else "暂无日期数据"
            card("日期跨度", f"<b>{date_range}</b>", "📆")

        divider()

        # 表格
        table_rows = [{
            "ID": doc["id"][:16] + "…",
            "标题": doc["title"][:40] + ("…" if len(doc["title"]) > 40 else ""),
            "来源": doc["source_name"],
            "管辖区": doc.get("jurisdiction", ""),
            "发布日期": doc["published_date"] or "未知",
        } for doc in docs]
        st.dataframe(table_rows, use_container_width=True, hide_index=True)

        divider()

        # 详情查看
        col_sel, col_act = st.columns([3, 1])
        with col_sel:
            selected_id = st.selectbox(
                "查看条目详情",
                [doc["id"] for doc in docs],
                format_func=lambda doc_id: next(d["title"] for d in docs if d["id"] == doc_id),
                label_visibility="collapsed",
            )
        with col_act:
            if st.button("🧹 清理无效条目", use_container_width=True):
                removed = store.remove_low_quality_records()
                st.success(f"已清理 {removed} 条" if removed else "无需清理")

        selected_doc = next(doc for doc in docs if doc["id"] == selected_id)

        col_meta, col_text = st.columns([1, 1], gap="large")
        with col_meta:
            st.markdown('<div class="section-eyebrow">元数据</div>', unsafe_allow_html=True)
            st.json(selected_doc)
        with col_text:
            st.markdown('<div class="section-eyebrow">正文预览</div>', unsafe_allow_html=True)
            text_content = store.read_text(selected_id)
            st.markdown(f'<div class="journal-preview">{text_content[:2000].replace(chr(10), "<br>")}</div>',
                        unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════
# Tab 3 · 抽取与分析
# ════════════════════════════════════════════════════════════════════
with tab_analyze:
    docs = refresh_docs()
    step_header("3", "信息抽取与规则分析",
                "对每篇语料运行 LLM 结构化抽取（生成大纲）和规则解读（生成分析报告）。")

    if not docs:
        st.markdown('<div class="warn-box">⚠️ 语料库为空，请先抓取数据。</div>', unsafe_allow_html=True)
    else:
        col_sel2, col_btn = st.columns([3, 1])
        with col_sel2:
            selected_ids = st.multiselect(
                "选择要处理的语料（可多选）",
                [doc["id"] for doc in docs],
                default=[docs[0]["id"]] if docs else [],
                format_func=lambda doc_id: next(d["title"] for d in docs if d["id"] == doc_id),
                label_visibility="collapsed",
            )
        with col_btn:
            run_btn = st.button("🔍 运行抽取与分析", type="primary", use_container_width=True)

        if run_btn and selected_ids:
            progress = st.progress(0)
            status_box = st.empty()
            for index, doc_id in enumerate(selected_ids, start=1):
                doc = next(d for d in docs if d["id"] == doc_id)
                status_box.markdown(
                    f'<div class="info-box">⚙️ 正在处理（{index}/{len(selected_ids)}）：{doc["title"][:50]}</div>',
                    unsafe_allow_html=True)
                extract_outline(doc, store, llm)
                analyze_document(doc, store, llm)
                progress.progress(index / max(len(selected_ids), 1))
            status_box.markdown('<div class="info-box">✅ 抽取与分析完成</div>', unsafe_allow_html=True)

        divider()

        # 结果预览
        st.markdown('<div class="section-eyebrow">分析结果预览</div>', unsafe_allow_html=True)
        preview_id = st.selectbox(
            "选择条目",
            [doc["id"] for doc in docs],
            format_func=lambda doc_id: next(d["title"] for d in docs if d["id"] == doc_id),
            label_visibility="collapsed",
        )
        outline = store.read_outline(preview_id)
        analysis = store.read_analysis(preview_id)

        col_left, col_right = st.columns(2, gap="large")
        with col_left:
            st.markdown('<div class="section-eyebrow">结构化大纲（JSON）</div>', unsafe_allow_html=True)
            if outline:
                st.code(json.dumps(outline, ensure_ascii=False, indent=2), language="json")
            else:
                st.markdown('<div class="warn-box">暂无大纲，请先运行抽取。</div>', unsafe_allow_html=True)
        with col_right:
            st.markdown('<div class="section-eyebrow">规则分析（Markdown）</div>', unsafe_allow_html=True)
            if analysis:
                st.markdown(f'<div class="journal-preview">{analysis[:1500]}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="warn-box">暂无分析，请先运行分析。</div>', unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════
# Tab 4 · 期刊生成
# ════════════════════════════════════════════════════════════════════
with tab_journal:
    step_header("4", "智能期刊生成向导",
                "按步骤完成：选定范围 → 爬取宏观政策 → AI 提取议题 → 搜索案件 → 逐节写作 → 下载期刊")

    # ── Step 4-1: 期刊设置 ──
    st.markdown('<div class="section-eyebrow" style="margin-top:0.5rem;">Step 1 · 期刊基本设置</div>',
                unsafe_allow_html=True)

    col_iss, col_jur, col_date = st.columns([1, 2, 2], gap="medium")
    with col_iss:
        issue = st.text_input("期号", value="001", max_chars=10)
    with col_jur:
        jurisdictions = st.multiselect(
            "管辖区（留空则全部抓取）",
            options=["EU", "China", "United States", "International"],
            default=["EU", "China"],
            format_func=lambda x: {"EU": "🇪🇺 欧盟", "China": "🇨🇳 中国",
                                    "United States": "🇺🇸 美国", "International": "🌐 国际"}[x],
        )
    with col_date:
        since_date = st.date_input("仅保留此日期之后的资料", value=None,
                                   help="留空不过滤；设置后会排除无日期条目")
    since_date_str = since_date.isoformat() if since_date else None

    divider()

    # ── Step 4-2: 宏观爬取 ──
    st.markdown('<div class="section-eyebrow">Step 2 · 宏观政策爬取</div>', unsafe_allow_html=True)
    if since_date_str:
        st.markdown(f'<div class="info-box">📅 日期过滤已启用：仅保留 {since_date_str} 之后发布的资料</div>',
                    unsafe_allow_html=True)

    col_c1, col_c2, col_c3 = st.columns([1, 1, 2], gap="medium")
    with col_c1:
        if st.button("🔄 按管辖区抓取", type="primary", use_container_width=True):
            with st.spinner(f"正在抓取 {', '.join(jurisdictions) or '全部'} 数据源…"):
                saved, errors = run_collection(limit_per_source=5, proxy_url=proxy_url,
                                               jurisdictions=jurisdictions or None,
                                               since_date=since_date_str)
            st.success(f"✅ 新增 {len(saved)} 条宏观政策语料")
            if errors:
                with st.expander(f"⚠️ {len(errors)} 个数据源失败"):
                    for e in errors:
                        st.markdown(f"- `{e[:120]}`")
    with col_c2:
        if st.button("📝 写入演示语料", use_container_width=True, key="demo_tab4"):
            seed_demo_data(store)
            st.success("✅ 演示语料已写入")

    docs = refresh_docs()
    if docs:
        dated_docs = [d for d in docs if d.get("published_date")]
        st.markdown(f'<div class="step-caption" style="margin-top:.5rem;">当前语料库共 <b>{len(docs)}</b> 条，其中 <b>{len(dated_docs)}</b> 条有发布日期</div>',
                    unsafe_allow_html=True)

    divider()

    # ── Step 4-3: 议题提取 ──
    st.markdown('<div class="section-eyebrow">Step 3 · AI 议题提取</div>', unsafe_allow_html=True)
    st.markdown('<div class="step-caption">AI 对所有宏观资料进行跨文章综合分析，提取 5–8 个关键议题，每个议题将成为期刊的一节。</div>',
                unsafe_allow_html=True)

    if docs:
        macro_ids = st.multiselect(
            "纳入本期分析的资料",
            [doc["id"] for doc in docs],
            default=[doc["id"] for doc in docs[:min(8, len(docs))]],
            format_func=lambda doc_id: (
                f"[{next(d['published_date'] for d in docs if d['id'] == doc_id) or '无日期'}] "
                f"[{next(d['source_name'] for d in docs if d['id'] == doc_id)}] "
                f"{next(d['title'] for d in docs if d['id'] == doc_id)[:45]}"
            ),
        )
    else:
        macro_ids = []

    if macro_ids and st.button("🧠 提取关键议题", type="primary"):
        selected_docs = [doc for doc in docs if doc["id"] in macro_ids]
        missing = [doc for doc in selected_docs if not store.read_analysis(doc["id"])]
        if missing:
            st.markdown(f'<div class="info-box">⚙️ 有 {len(missing)} 篇尚未分析，正在自动处理…</div>',
                        unsafe_allow_html=True)
            prog = st.progress(0)
            for i, doc in enumerate(missing, 1):
                if not store.read_outline(doc["id"]):
                    extract_outline(doc, store, llm)
                analyze_document(doc, store, llm)
                prog.progress(i / len(missing))

        with st.spinner("AI 正在进行跨文章综合分析，提取关键议题…"):
            topics_data = extract_journal_topics(selected_docs, store, issue=issue, llm=llm)
        st.session_state["topics_data"] = topics_data
        st.session_state["macro_docs"] = selected_docs
        st.success(f"✅ 提取完成，共 {len(topics_data.get('topics', []))} 个议题")

    # 议题展示 & 编辑
    if "topics_data" in st.session_state:
        topics_data = st.session_state["topics_data"]
        divider()

        # 整体态势
        st.markdown('<div class="section-eyebrow">本期整体态势</div>', unsafe_allow_html=True)
        overview = st.text_area("", value=topics_data.get("overview", ""), height=80, key="topics_overview",
                                label_visibility="collapsed")
        topics_data["overview"] = overview

        # 议题卡片
        st.markdown(f'<div class="section-eyebrow" style="margin-top:1rem;">关键议题（{len(topics_data.get("topics",[]))} 个）</div>',
                    unsafe_allow_html=True)

        edited_topics = []
        for i, topic in enumerate(topics_data.get("topics", [])):
            with st.expander(
                f"议题 {i+1}：{topic.get('title', '(无标题)')}  ·  {topic.get('risk_level', '中')}风险",
                expanded=(i < 2),
            ):
                # 简要卡片 header
                jur = topic.get("jurisdiction", "")
                rl = topic.get("risk_level", "中")
                st.markdown(f"""
<div style="display:flex;gap:.5rem;margin-bottom:.8rem;">
    {jur_badge(jur)}{risk_badge(rl)}
</div>
""", unsafe_allow_html=True)

                col_t, col_r2 = st.columns([2, 1])
                with col_t:
                    topic["title"] = st.text_input("议题标题", value=topic.get("title", ""),
                                                    key=f"topic_{i}_title")
                with col_r2:
                    topic["risk_level"] = st.selectbox("风险等级", ["高", "中", "低"],
                                                        index=["高", "中", "低"].index(topic.get("risk_level", "中")),
                                                        key=f"topic_{i}_risk")
                topic["summary"] = st.text_area("摘要", value=topic.get("summary", ""), height=70,
                                                 key=f"topic_{i}_summary")
                kw_str = ", ".join(topic.get("keywords", []))
                new_kw = st.text_input("关键词（逗号分隔，用于搜索案件）", value=kw_str, key=f"topic_{i}_kw")
                topic["keywords"] = [k.strip() for k in new_kw.split(",") if k.strip()]
                edited_topics.append(topic)

        topics_data["topics"] = edited_topics

        divider()

        # ── Step 4-4: 法律案件搜索 ──
        st.markdown('<div class="section-eyebrow">Step 4 · 搜索相关法律案件</div>', unsafe_allow_html=True)
        st.markdown('<div class="step-caption">根据每个议题的关键词，从商务部、EU DSA 等案件数据库中搜索真实执法案例。</div>',
                    unsafe_allow_html=True)

        if st.button("⚖️ 按议题搜索案件", use_container_width=False):
            with st.spinner("正在搜索案件数据库…"):
                edited_topics = attach_cases_to_topics(edited_topics, proxy_url=proxy_url)
            st.session_state["topics_with_cases"] = edited_topics
            topics_data["topics"] = edited_topics
            total_cases = sum(len(t.get("case_sources", [])) for t in edited_topics)
            st.success(f"✅ 案件搜索完成，共找到 {total_cases} 个相关案例")
            if total_cases:
                for t in edited_topics:
                    cases = t.get("case_sources", [])
                    if cases:
                        st.markdown(f"- **{t.get('title','')}**：{len(cases)} 个案例")

        if "topics_with_cases" in st.session_state:
            edited_topics = st.session_state["topics_with_cases"]

        divider()

        # ── Step 4-5: 逐节写作 ──
        st.markdown('<div class="section-eyebrow">Step 5 · 逐节写作 & 期刊组装</div>', unsafe_allow_html=True)
        st.markdown('<div class="step-caption">基于议题构建大纲，AI 逐节撰写期刊正文，引用宏观政策资料和法律案件，最终组装完整期刊。</div>',
                    unsafe_allow_html=True)

        if st.button("✍️ 开始写作并生成期刊", type="primary", use_container_width=False):
            selected_docs = st.session_state.get("macro_docs", [])
            outline_data = generate_journal_outline(
                selected_docs, store, issue=issue, llm=llm, topics=edited_topics
            )
            st.session_state["journal_outline"] = outline_data
            data_items = outline_data.pop("_data_items", [])
            st.session_state["journal_data_items"] = data_items

            sections = outline_data.get("sections", [])
            st.session_state["written_sections"] = {}
            progress_bar = st.progress(0)
            status_ph = st.empty()

            for i, section in enumerate(sections):
                sec_title = section.get("title", f"第{i+1}节")
                status_ph.markdown(
                    f'<div class="info-box">✍️ 正在写作第 {i+1}/{len(sections)} 节：{sec_title}</div>',
                    unsafe_allow_html=True)
                content = write_journal_section(section, data_items, llm)
                st.session_state["written_sections"][sec_title] = content
                progress_bar.progress((i + 1) / len(sections))

            status_ph.markdown('<div class="info-box">✅ 全部章节写作完成，正在组装期刊…</div>',
                               unsafe_allow_html=True)

            sections_content = [
                st.session_state["written_sections"].get(sec.get("title", ""), "")
                for sec in sections
            ]
            outline_data["_data_items"] = data_items
            full_journal = assemble_journal(outline_data, sections_content)

            journal_path = Path(PROJECT_ROOT) / "outputs" / "journals" / f"issue_{issue}.md"
            journal_path.parent.mkdir(parents=True, exist_ok=True)
            journal_path.write_text(full_journal, encoding="utf-8")
            st.session_state["full_journal"] = full_journal
            st.session_state["journal_path"] = str(journal_path)

            status_ph.markdown(f'<div class="info-box">✅ 期刊已保存至 <code>{journal_path}</code></div>',
                               unsafe_allow_html=True)

        # 期刊下载 & 预览
        if "full_journal" in st.session_state:
            full_journal = st.session_state["full_journal"]
            divider()
            st.markdown('<div class="section-eyebrow">期刊预览 & 下载</div>', unsafe_allow_html=True)

            col_dl, col_info = st.columns([1, 2])
            with col_dl:
                st.download_button(
                    "📥 下载期刊 Markdown",
                    full_journal,
                    file_name=f"issue_{issue}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
            with col_info:
                word_count = len(full_journal)
                sections_count = full_journal.count("\n## ")
                st.markdown(f'<div class="info-box">📄 期刊字数约 <b>{word_count:,}</b> 字符 · <b>{sections_count}</b> 个章节</div>',
                            unsafe_allow_html=True)

            with st.expander("📄 完整期刊正文预览", expanded=False):
                st.markdown(f'<div class="journal-preview">{full_journal[:4000].replace("<", "&lt;")}</div>',
                            unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)  # close padding wrapper
