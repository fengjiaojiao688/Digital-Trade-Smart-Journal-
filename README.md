# 数字贸易规则智能期刊

**AI-Powered Digital Trade Rules Journal**

面向数字贸易、跨境数据流动与平台治理研究的 AI 政策情报工具。系统从中国、欧盟、美国及国际组织的公开来源采集资料，经过去重、清洗、结构化抽取、跨文章议题聚合与案例检索，最终生成带来源引用的 Markdown 智能期刊。

*An AI-powered policy intelligence tool for research on digital trade, cross-border data flows, and platform governance. It collects materials from public sources in China, the European Union, the United States, and international organizations, then performs deduplication, cleaning, structured extraction, cross-document topic synthesis, and case retrieval to produce a source-linked journal in Markdown.*

> 本项目是面向政策研究的原型系统。AI 生成内容仅供研究辅助，重要结论应回到原始来源进行核验。
>
> *This project is a research prototype. AI-generated content is intended for research assistance only; important conclusions should always be verified against the original sources.*

## 核心能力 / Key Features

- **多地区政策采集**：通过 YAML 配置管理中国、欧盟、美国和国际组织的数据源，支持 RSS/Atom、新闻列表页、政策单页和案件列表页。
  
  *Multi-jurisdiction collection: YAML-driven sources covering China, the EU, the US, and international organizations, with support for RSS/Atom feeds, news listings, policy pages, and case listings.*

- **本地语料库**：保存原始内容、清洗文本、JSON 元数据、结构化大纲和分析结果，并使用稳定 ID 自动去重。
  
  *Local corpus: stores raw content, cleaned text, JSON metadata, structured outlines, and analysis results, with stable-ID deduplication.*

- **议题驱动的期刊生成**：不是逐篇拼接摘要，而是跨文章识别共同议题、政策信号和风险等级，再按议题组织期刊。
  
  *Topic-driven journal generation: instead of concatenating document summaries, the system identifies shared themes, policy signals, and risk levels across documents and organizes the journal by topic.*

- **政策与案例双层分析**：根据议题关键词搜索法律案件或执法材料，并将案例作为政策判断的实证支撑。
  
  *Policy-and-case analysis: retrieves legal cases or enforcement materials from topic keywords and uses them as evidence for policy analysis.*

- **DeepSeek 集成与离线降级**：可调用 DeepSeek 兼容的 Chat Completions API；未配置 API Key 时自动使用启发式规则，保证流程可运行。
  
  *DeepSeek integration with offline fallback: uses a DeepSeek-compatible Chat Completions API when configured and falls back to heuristic rules when no API key is available.*

- **可审计的人机协作流程**：用户可在正式写作前修改议题标题、摘要、关键词和风险等级，降低模型误判进入最终期刊的风险。
  
  *Auditable human-in-the-loop workflow: users can revise topic titles, summaries, keywords, and risk levels before writing begins, reducing the chance that model errors reach the final journal.*

- **可视化界面与定时采集**：Streamlit 提供抓取、语料管理、单篇分析和期刊生成界面；独立调度器支持定时更新。
  
  *Visual interface and scheduled collection: Streamlit provides collection, corpus management, document analysis, and journal-generation views, while a separate scheduler supports periodic updates.*

## 工作流 / Workflow

```text
公开政策源 / Public policy sources
        ↓
抓取与正文清洗 / Collection and text cleaning
        ↓
语料去重与归档 / Corpus deduplication and storage
        ↓
大纲抽取与规则分析 / Outline extraction and rule analysis
        ↓
跨文章议题聚合 / Cross-document topic synthesis
        ↓
法律案件检索 / Legal case retrieval
        ↓
逐节写作与人工审核 / Section writing and human review
        ↓
Markdown 智能期刊 / Markdown journal
```

## 技术栈 / Tech Stack

| 中文 | English |
| --- | --- |
| Python 3.12 | Python 3.12 |
| Streamlit 可视化界面 | Streamlit user interface |
| DeepSeek Chat Completions API | DeepSeek Chat Completions API |
| Requests、Beautiful Soup、Feedparser 网络采集 | Web collection with Requests, Beautiful Soup, and Feedparser |
| Tenacity 自动重试 | Automatic retries with Tenacity |
| YAML 配置与文件系统存储 | YAML configuration and file-system storage |
| Schedule 独立定时任务 | Standalone scheduled jobs with Schedule |

## 快速开始 / Quick Start

### 1. 创建环境并安装依赖 / Create an environment and install dependencies

推荐使用 Python 3.12。

*Python 3.12 is recommended.*

```powershell
git clone <your-repository-url>
cd <your-repository-directory>

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. 配置 DeepSeek / Configure DeepSeek

复制环境变量示例文件：

*Copy the example environment file:*

```powershell
Copy-Item .env.example .env
```

编辑 `.env`：

*Edit `.env`:*

```dotenv
DEEPSEEK_API_KEY=your-deepseek-api-key
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
```

也可以在 Streamlit 左侧栏临时输入 API Key、模型和 Base URL。请勿将真实的 `.env` 或 API Key 提交到 GitHub。

*You can also enter the API key, model, and base URL temporarily in the Streamlit sidebar. Never commit a real `.env` file or API key to GitHub.*

> 未配置 API Key 时，系统会启用启发式降级模式。此模式可以跑通流程，但不具备完整的跨文章综合分析能力。
>
> *Without an API key, the application runs in heuristic fallback mode. The workflow remains usable, but full cross-document synthesis is not available.*

### 3. 配置网络代理（可选）/ Configure a proxy (optional)

部分境外数据源可能需要代理。可在 Streamlit 左侧栏设置 HTTP 或 SOCKS5 代理；界面默认示例为 `127.0.0.1:7897`。请根据本机环境修改。

*Some overseas sources may require a proxy. Configure an HTTP or SOCKS5 proxy in the Streamlit sidebar; the example default is `127.0.0.1:7897`. Adjust it for your local environment.*

### 4. 启动应用 / Run the application

```powershell
streamlit run app.py
```

默认访问地址通常为 [http://localhost:8501](http://localhost:8501)。如果端口被占用，请以终端输出为准。

*The default local address is usually [http://localhost:8501](http://localhost:8501). If the port is unavailable, use the address shown in the terminal.*

## 使用方法 / How to Use

### 资料抓取 / Data Collection

选择每个数据源的最大抓取数量，然后抓取最新资料。系统会自动清洗正文、提取发布日期、过滤低质量内容并去重入库。网络不可用时，可先写入演示语料测试完整流程。

*Choose the maximum number of records per source and collect the latest materials. The system cleans article text, extracts publication dates, filters low-quality content, and deduplicates records before storage. If network access is unavailable, seed demo data to test the complete workflow.*

### 语料库 / Corpus

查看全部资料的标题、来源、管辖区、发布日期和 URL，并检查 JSON 元数据与清洗后的正文。可使用清理功能移除低质量条目。

*Review titles, sources, jurisdictions, publication dates, URLs, JSON metadata, and cleaned text. Low-quality records can be removed from the interface.*

### 抽取与分析 / Extraction and Analysis

选择一篇或多篇语料，生成结构化大纲和规则解读。配置 LLM 时使用模型分析，否则使用关键词启发式分析。

*Select one or more records to generate structured outlines and rule analysis. The configured LLM is used when available; otherwise, keyword-based heuristics are applied.*

### 期刊生成 / Journal Generation

1. 设置期号、研究管辖区和起始日期。
2. 抓取或选择宏观政策资料。
3. 提取关键议题，并人工审查标题、摘要、关键词和风险等级。
4. 按议题搜索相关法律案件或执法材料。
5. 构建大纲、逐节写作并组装完整期刊。
6. 在界面中预览或下载 Markdown 文件。

*1. Set the issue number, target jurisdictions, and optional start date.*  
*2. Collect or select policy materials.*  
*3. Extract key topics and review their titles, summaries, keywords, and risk levels.*  
*4. Search for related legal cases or enforcement materials by topic.*  
*5. Build the outline, write each section, and assemble the complete journal.*  
*6. Preview or download the Markdown file from the interface.*

生成结果保存在 `outputs/journals/issue_<期号>.md`。

*Generated journals are saved to `outputs/journals/issue_<issue-number>.md`.*

## 定时抓取 / Scheduled Collection

编辑 `config/scheduler.yaml`，设置执行频率、时间、代理和每个数据源的抓取上限，然后在独立终端运行：

*Edit `config/scheduler.yaml` to set the interval, execution time, proxy, and per-source limit, then run the scheduler in a separate terminal:*

```powershell
python run_scheduler.py
```

调度器与 Streamlit 分开运行，日志写入 `outputs/scheduler.log`。支持 `hourly`、`daily` 和 `weekly`。

*The scheduler runs independently from Streamlit and writes logs to `outputs/scheduler.log`. Supported intervals are `hourly`, `daily`, and `weekly`.*

## 项目结构 / Project Structure

```text
.
├── app.py                       # Streamlit 前端 / Streamlit UI
├── run_scheduler.py             # 调度器入口 / Scheduler entry point
├── requirements.txt             # Python 依赖 / Python dependencies
├── .env.example                 # 环境变量示例 / Environment example
├── config/
│   ├── keywords.yaml            # 主题关键词 / Topic keywords
│   ├── scheduler.yaml           # 定时任务配置 / Scheduler settings
│   └── sources.*.yaml           # 各地区数据源 / Jurisdiction source lists
├── prompts/                     # LLM 提示词模板 / LLM prompt templates
├── src/
│   ├── collect.py               # 采集编排 / Collection orchestration
│   ├── fetchers.py              # 抓取器与日期提取 / Fetchers and date extraction
│   ├── text_cleaner.py          # 文本清洗与压缩 / Text cleaning and compaction
│   ├── corpus_store.py          # 语料库读写与去重 / Corpus storage and deduplication
│   ├── extract.py               # 结构化抽取 / Structured extraction
│   ├── analyze.py               # 规则分析 / Rule analysis
│   ├── cases.py                 # 案件搜索 / Case retrieval
│   ├── journal.py               # 期刊生成管道 / Journal-generation pipeline
│   ├── deepseek_client.py       # DeepSeek API 客户端 / DeepSeek API client
│   ├── scheduler.py             # 定时抓取逻辑 / Scheduled collection logic
│   └── config.py                # 路径与配置加载 / Paths and configuration loading
├── corpus/                      # 本地语料库 / Local corpus
└── outputs/journals/            # Markdown 期刊 / Generated journals
```

## 配置说明 / Configuration

- `config/sources.*.yaml`：新增、启用或停用数据源，设置管辖区、抓取器类型、链接规则和关键词。
  
  *Add, enable, or disable sources and configure jurisdictions, fetcher types, link rules, and keywords.*

- `config/keywords.yaml`：配置数字贸易、跨境数据、数据治理、平台、AI 和云服务等主题词。
  
  *Configure topic keywords for digital trade, cross-border data, data governance, platforms, AI, and cloud services.*

- `config/scheduler.yaml`：配置定时抓取频率、执行时间、代理和抓取上限。
  
  *Configure the collection interval, execution time, proxy, and per-source limit.*

- `prompts/*.md`：配置大纲抽取、规则分析、议题聚合、期刊大纲和逐节写作提示词。
  
  *Configure prompts for outline extraction, rule analysis, topic synthesis, journal outlining, and section writing.*
