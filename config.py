# ==========================================
#  核心配置中心 (AutoWeChat v2.0)
# ==========================================

import os
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()


def _env_first(*names: str, default: str = "") -> str:
    for name in names:
        val = os.getenv(name)
        if val is not None and val.strip() != "":
            return val.strip()
    return default

# 1. 微信公众号配置
WECHAT_APP_ID = os.getenv("WECHAT_APP_ID", "")
WECHAT_APP_SECRET = os.getenv("WECHAT_APP_SECRET", "")

# 2. AI 配置 (DeepSeek)
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_API_KEYS = [k.strip() for k in os.getenv("LLM_API_KEYS", "").split(",") if k.strip()]  # 多 Key 轮询（逗号分隔）
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")

# 3. 视觉评估：统一走 DashScope 千问（见下方 QWEN_VL_* 配置）

# 4. 企业微信机器人 (选填，留空则跳过通知)
QYWECHAT_WEBHOOK = os.getenv("QYWECHAT_WEBHOOK", "")

# 5. 品牌信息
BRAND_NAME = os.getenv("BRAND_NAME", "").strip() or "AutoWeChat"
BRAND_SLOGAN = "只讲有出处的科技门道与深度拆解"
BRAND_DESC = (
    "终极钻研前沿 AI、硬核科技与产业政策变局，只讲有出处的科技门道与深度拆解。"
)
ARTICLE_AUTHOR = os.getenv("ARTICLE_AUTHOR", "").strip() or BRAND_NAME
ARTICLE_SIGNATURE = (
    os.getenv("ARTICLE_SIGNATURE", "").strip()
    or f"**关注「{BRAND_NAME}」，只讲有出处的科技门道与深度拆解。**"
)

# 6. 超时设置 (秒)
LLM_TIMEOUT = 180
IMAGE_TIMEOUT = 15
WECHAT_API_TIMEOUT = 30
HOTSPOT_CACHE_TTL_SECONDS = int(os.getenv("HOTSPOT_CACHE_TTL_SECONDS", "60"))
HTTP_RETRY_TOTAL = int(os.getenv("HTTP_RETRY_TOTAL", "3"))
HTTP_RETRY_BACKOFF = float(os.getenv("HTTP_RETRY_BACKOFF", "0.8"))

# 7. LLM 模型参数 (可配置)
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-v4-flash")
LLM_RESEARCH_MODEL = os.getenv("LLM_RESEARCH_MODEL", "deepseek-flash")
LLM_WRITER_MODEL = os.getenv("LLM_WRITER_MODEL", "deepseek-v4-pro")
LLM_WRITER_REASONING_EFFORT = os.getenv("LLM_WRITER_REASONING_EFFORT", "low").strip().lower()
LLM_FORMATTER_MODEL = os.getenv("LLM_FORMATTER_MODEL", "").strip()
LLM_ENABLE_WEB_SEARCH = os.getenv("LLM_ENABLE_WEB_SEARCH", "True").lower() == "true"
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.75"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "16384"))
LLM_ENABLE_THINKING = os.getenv("LLM_ENABLE_THINKING", "False").lower() == "true"
LLM_MAX_RETRIES = 3          # API 调用最大重试次数

# 8. 微信发布规范限制
WECHAT_TITLE_MAX_LEN = 64    # 标题最大字数
WECHAT_DIGEST_MAX_LEN = 120  # 摘要最大字数 (微信限制 120 字)
WECHAT_DRAFT_SCAN_COUNT = int(os.getenv("WECHAT_DRAFT_SCAN_COUNT", "50"))
TITLE_DUPLICATE_RATIO = int(float(os.getenv("TITLE_DUPLICATE_RATIO", "88")))

# 9. 新闻采集源配置
NEWS_SOURCES = [
    "hackernews",
    "wallstreetcn",
    "ithome",
    "rss",
    "36kr",
    "weibo",
    "baidu",
    "zhihu",
    "csdn",
    "politics",
    "toutiao",
    "thepaper",
    "huxiu",
    "douyin",
]
NEWS_FRESHNESS_HOURS = 24     # 仅保留 N 小时内的热点 (0 = 不限)
NEWS_MAX_PER_SOURCE = 15      # 每源最大条数
SOURCE_CIRCUIT_COOLDOWN_SECONDS = int(os.getenv("SOURCE_CIRCUIT_COOLDOWN_SECONDS", "1800"))  # 信源连续失败熔断后的自动恢复冷却(秒)

# 60s API 配置（用于微博/知乎/抖音/头条，比直接爬更稳定）
API_60S_BASE = "https://60s.viki.moe/v2"

# 自定义 RSS 订阅源 (中国大陆服务器直连可用，不依赖 rsshub 或代理)
RSS_FEEDS = [
    "https://www.infoq.cn/feed",          # InfoQ 中文（前沿架构与 AI 工程）
    "https://www.solidot.org/index.rss",  # Solidot 奇客资讯（开源与硬核科技）
    "https://www.oschina.net/news/rss",   # 开源中国（开源生态与基础软件）
    "https://www.qbitai.com/feed",        # 量子位（AI 前沿）
    "https://www.ifanr.com/feed",         # 爱范儿（消费科技与硬件）
    "https://www.geekpark.net/rss",       # 极客公园（AI 与科技商业）
    "https://www.tmtpost.com/rss.xml",    # 钛媒体（科技产业与资本）
    "https://www.leiphone.com/feed",      # 雷峰网（AI / 半导体 / 产业深度）
    "https://sspai.com/feed",             # 少数派（数字工具与科技趋势）
    "https://github.blog/feed/",          # GitHub 官方博客（一手工程与 AI 动态）
]

# 9c. 知识体系连载（原 AI 科普技能树）主题包配置
KNOWLEDGE_TREES_DIR = os.path.join("data", "knowledge_trees")
KNOWLEDGE_TREE = os.getenv("KNOWLEDGE_TREE", "aikepu")  # 默认激活的主题包名

# 10. 热点筛选优先级梯队（唯一事实来源：filter_tech_hotspots 直接读取此配置）
#    第一梯队：AI + 科技政策与产业博弈（宏观格局）
#    第二梯队：硬核 AI / 开源工程与前沿科技（技术突破）
#    第三梯队：高校科研、升学与科技财经（科研受众 + 强相关资本动向）
HOTSPOT_TIERS = [
    {
        "name": "第一优先级 - AI + 科技政策与产业博弈",
        "description": "有具体政策出台、监管细则、算力/芯片管制、数据中心政策或重大巨头合规动作的科技与政策交叉话题。",
        "keywords": [
            "AI监管", "AI治理", "AI安全", "AI军事", "AI版权",
            "芯片封锁", "出口管制", "实体清单", "技术封锁", "科技制裁",
            "数据安全", "数字主权", "网络安全", "算力主权",
            "科技政策", "产业政策", "科技自主", "国产替代", "国产算力",
            "中美科技", "中美博弈", "反垄断",
            "华为", "台积电", "ASML", "英伟达", "NVIDIA",
            "SpaceX", "星链", "北斗",
        ],
    },
    {
        "name": "第二优先级 - 硬核 AI / 开源工程与前沿科技",
        "description": "有明确技术节点、新模型发布、开源权重、基准评测或工程落地的硬核 AI 与计算机前沿突破。",
        "keywords": [
            "AI", "人工智能", "大模型", "推理模型", "多模态", "视频生成",
            "OpenAI", "GPT", "DeepSeek", "Gemini", "Claude", "Qwen", "通义千问",
            "开源模型", "AI Agent", "Coding Agent", "AI编程", "MCP",
            "具身智能", "人形机器人", "机器人", "端侧AI", "AI硬件",
            "半导体", "芯片", "GPU", "AI芯片", "算力集群", "数据中心", "核电算力",
            "操作系统", "编译器", "数据库", "计算机网络", "开源项目",
            "商业航天", "量子计算", "智能驾驶", "脑机接口",
        ],
    },
    {
        "name": "第三优先级 - 高校科研、考研升学与科技财经",
        "description": "面向高校计算机/理工科学生与技术从业者的科研、考研升学、校招就业政策，以及与科技产业高度相关的资本与宏观财经大事。",
        "keywords": [
            "考研", "研究生", "推免", "保研", "博士", "硕士扩招", "教育部",
            "408", "计算机考研", "高校实验室", "顶会", "论文", "Nature", "Science",
            "学科调整", "人工智能学院", "双一流", "校招", "秋招", "春招", "程序员就业", "AI人才",
            "AI融资", "独角兽", "硅谷", "创投", "科技股", "IPO",
            "关税", "贸易战", "美联储", "数字经济", "稳定币", "加密货币监管",
        ],
    },
]

# 扁平化热点关键词总表（由 HOTSPOT_TIERS 自动汇总，保持向后兼容）
FILTER_CATEGORIES = [
    kw for tier in HOTSPOT_TIERS for kw in tier["keywords"]
]

# 11. 微信图片规格
WECHAT_COVER_WIDTH = 900
WECHAT_COVER_HEIGHT = 383
WECHAT_BODY_WIDTH = 900
WECHAT_BODY_HEIGHT = 500
WECHAT_BODY_MAX_MB = 2

# 12. 本地 Stable Diffusion & 云端 AI 生图通用配置
IMAGE_GEN_MODEL = os.getenv("IMAGE_GEN_MODEL", "gemini-nano-banana-2.1")
IMAGE_PROVIDER = os.getenv("IMAGE_PROVIDER", "auto").strip().lower()  # auto | gemini | qwen
MAX_AI_IMAGES_PER_ARTICLE = int(os.getenv("MAX_AI_IMAGES_PER_ARTICLE", "4"))  # 单篇文章 AI 生图硬上限（默认 1 张封面 + 2~3 张正文图）
AI_IMAGE_DAILY_LIMIT = int(_env_first("AI_IMAGE_DAILY_LIMIT", "QWEN_IMAGE_DAILY_LIMIT", default="6"))        # 每日云端 AI 生图硬上限（0 表示禁用云端生图）
AI_IMAGE_MIN_INTERVAL = float(_env_first("AI_IMAGE_MIN_INTERVAL", "QWEN_IMAGE_MIN_INTERVAL", default="4"))   # 云端生图最小间隔秒（防突发限流）
AI_IMAGE_MAX_CONCURRENCY = int(_env_first("AI_IMAGE_MAX_CONCURRENCY", "QWEN_IMAGE_MAX_CONCURRENCY", default="1"))  # 云端生图并发上限

# Google Gemini Nano Banana 生图配置
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_API_KEYS = [k.strip() for k in os.getenv("GEMINI_API_KEYS", "").split(",") if k.strip()]
GEMINI_API_BASE = os.getenv("GEMINI_API_BASE", "https://generativelanguage.googleapis.com").strip().rstrip("/")
GEMINI_IMAGE_SERVICE_URL = os.getenv("GEMINI_IMAGE_SERVICE_URL", "").strip()
GEMINI_PROXY_TOKEN = os.getenv("GEMINI_PROXY_TOKEN", "").strip()
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1").strip()
GEMINI_IMAGE_SIZE = os.getenv("GEMINI_IMAGE_SIZE", "1K").strip().upper()
GEMINI_IMAGE_BODY_ASPECT_RATIO = os.getenv("GEMINI_IMAGE_BODY_ASPECT_RATIO", "16:9").strip()
GEMINI_IMAGE_COVER_ASPECT_RATIO = os.getenv("GEMINI_IMAGE_COVER_ASPECT_RATIO", "21:9").strip()
GEMINI_IMAGE_TIMEOUT = int(os.getenv("GEMINI_IMAGE_TIMEOUT", "120"))
GEMINI_IMAGE_THINKING_LEVEL = os.getenv("GEMINI_IMAGE_THINKING_LEVEL", "minimal").strip().lower()
GEMINI_IMAGE_FALLBACK_TO_QWEN = os.getenv("GEMINI_IMAGE_FALLBACK_TO_QWEN", "True").lower() == "true"

# 国内生图模型：通义万相 qwen-image-3.0 (DashScope/百炼, OpenAI 兼容接口)
QWEN_IMAGE_API_KEY = os.getenv("QWEN_IMAGE_API_KEY", os.getenv("DASHSCOPE_API_KEY", ""))
DASHSCOPE_API_KEYS = [k.strip() for k in os.getenv("DASHSCOPE_API_KEYS", "").split(",") if k.strip()]  # 多 Key 轮询（逗号分隔，可跨账号提并发上限）
QWEN_IMAGE_API_BASE = os.getenv(
    "QWEN_IMAGE_API_BASE",
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
)
QWEN_IMAGE_MODEL = os.getenv("QWEN_IMAGE_MODEL", "qwen-image-3.0")
QWEN_IMAGE_TIMEOUT = int(os.getenv("QWEN_IMAGE_TIMEOUT", "120"))
QWEN_IMAGE_PROMPT_EXTEND = os.getenv("QWEN_IMAGE_PROMPT_EXTEND", "1") == "1"
QWEN_IMAGE_SIZE = os.getenv("QWEN_IMAGE_SIZE", "1280*720")  # 锁 720p 控成本（≈¥0.18/张），微信配图够用
QWEN_IMAGE_REDRAW_MODEL = os.getenv("QWEN_IMAGE_REDRAW_MODEL", "qwen-image-3.0-pro")  # 参考图重绘用 Pro（质量优先）
# 向后兼容旧配置名（通用每日限额与流控已统一为 AI_IMAGE_*）
QWEN_IMAGE_MIN_INTERVAL = AI_IMAGE_MIN_INTERVAL
QWEN_IMAGE_MAX_CONCURRENCY = AI_IMAGE_MAX_CONCURRENCY
QWEN_IMAGE_DAILY_LIMIT = AI_IMAGE_DAILY_LIMIT

# 国内识图模型：通义千问 Qwen-VL（图片质量 AI 评估，OpenAI 兼容接口）
QWEN_VL_MODEL = os.getenv("QWEN_VL_MODEL", "qwen-vl-max")
QWEN_VL_API_BASE = os.getenv("QWEN_VL_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")
SD_ENABLED = os.getenv("SD_ENABLED", "True").lower() == "true"
SD_API_URL = os.getenv("SD_API_URL", "http://127.0.0.1:7860")
SD_TIMEOUT = int(os.getenv("SD_TIMEOUT", "120"))        # 单次生图超时秒数
SD_STEPS = int(os.getenv("SD_STEPS", "15"))              # 采样步数（15 兼顾速度与质量）
SD_MAX_RETRIES = int(os.getenv("SD_MAX_RETRIES", "2"))   # 最大重试次数（不含首次）

# 12b. 图源说明：默认链路为 Gemini Nano Banana 2.1 AI 生图 → Qwen-Image-3.0 自动降级 → 本地 Stable Diffusion → Pillow Linear Light 矢量卡片兜底（已禁用 Bing 爬虫抓图）

# 13. 微信敏感词列表 (部分示例，根据实际情况补充)
SENSITIVE_WORDS = []  # 留空则跳过敏感词过滤

# 15. 工作流参数
MAX_TOPICS_PER_RUN = int(os.getenv("MAX_TOPICS_PER_RUN", "1"))      # 每次运行最多发布文章数（热点/GitHub，默认 1 篇控成本）
MAX_AIKEPU_PER_RUN = int(os.getenv("MAX_AIKEPU_PER_RUN", "1"))     # AI科普每次最多发布数（默认1篇，技能树逐日推进）
MAX_TOPIC_CANDIDATES = int(os.getenv("MAX_TOPIC_CANDIDATES", "5"))  # 候选话题上限
ASSET_RETENTION_DAYS = int(os.getenv("ASSET_RETENTION_DAYS", "5"))  # 素材保留天数
DIAGRAM_PARALLEL_WORKERS = int(os.getenv("DIAGRAM_PARALLEL_WORKERS", "5"))  # 图表并行生成线程数（Chrome+API）
HISTORY_MAX_ENTRIES = int(os.getenv("HISTORY_MAX_ENTRIES", "2000")) # 历史记录最大条数

# 16. GitHub 搜索配置
GITHUB_SEARCH_STARS_THRESHOLDS = [200, 500, 1000, 5000, 10000]  # 星数阈值梯度
GITHUB_SEARCH_LANGUAGES = ["Python", "JavaScript", "TypeScript", "Go", "Rust", "Java", "C++"]

# 17. 专题固定封面
GITHUB_FIXED_COVER = os.path.join("static", "images", "github_fixed_cover.png")

# 18. 云端部署配置
CLOUD_MODE = os.getenv("CLOUD_MODE", "").strip() == "1"
WEBUI_TOKEN = os.getenv("WEBUI_TOKEN", "").strip()

# 19. 事实核验与外部检索配置
ENABLE_FACT_SEARCH = os.getenv("ENABLE_FACT_SEARCH", "True").lower() == "true"
MAX_FACT_SNIPPETS = int(os.getenv("MAX_FACT_SNIPPETS", "4"))

