"""回声池与发现机制的固定规则、默认权重和公式参数。"""

from __future__ import annotations

WEIGHT_FIELDS = (
    "unanswered",
    "historical_distance",
    "topic_preference",
    "long_undiscovered",
    "anniversary",
    "random_exploration",
)

DEFAULT_DISCOVERY_WEIGHTS: dict[str, int] = {
    "unanswered": 30,
    "historical_distance": 20,
    "topic_preference": 15,
    "long_undiscovered": 15,
    "anniversary": 10,
    "random_exploration": 10,
}

WEIGHT_LABELS: dict[str, str] = {
    "unanswered": "尚未收到公开回声",
    "historical_distance": "历史时间距离",
    "topic_preference": "主题偏好",
    "long_undiscovered": "公开已久、尚未广泛被发现",
    "anniversary": "时间纪念意义",
    "random_exploration": "随机探索",
}

WEIGHT_DESCRIPTIONS: dict[str, str] = {
    "unanswered": "没有任何当前公开可见回声（不含私有、待审核、未到期回声）时得 1 分。",
    "historical_distance": "当前年份与原声历史内容年份之差 ÷ 50，封顶 1；历史时间不详或未来年份得 0 分。",
    "topic_preference": "当前账号选择的偏好标签命中数 ÷ min(偏好标签数, 3)，封顶 1；未登录或未设置偏好得 0 分。",
    "long_undiscovered": "自实际公开时间起经过的天数 ÷ 90，封顶 1；不用点赞、浏览量或人气数据。",
    "anniversary": "历史日期精确到日、月日与参照日期相同且年份早于参照年份时得 1 分（历史上的今天）。",
    "random_exploration": "SHA-256(seed + ':' + origin_id) 转成 [0,1) 的稳定伪随机数；不调用随机模型或外部服务。",
}

DISCOVERY_ALGORITHM_VERSION = "phase3-v1"
RECENT_VIEW_WINDOW_HOURS = 72
LONG_UNDISCOVERED_DAYS = 90
HISTORY_DISTANCE_YEARS = 50
MAX_TOPIC_PREFERENCES = 10
MAX_ORIGIN_TAGS = 8
MAX_TAG_LENGTH = 30
MAX_EXCLUDE_IDS = 100
DEFAULT_POOL_LIMIT = 9
MAX_POOL_LIMIT = 30
