"""Lightweight, hand-curated bilingual lexicons inspired by psycholinguistic work.

These are *not* the LIWC dictionaries and have not been psychometrically
validated.  Categories are intentionally non-overlapping: every lexicon entry
belongs to exactly one category.  Matching uses longest-match-first scanning
and, for English, whole-word boundaries.  Chinese matching is character-based
and therefore approximate; ``ZH_STOP_TERMS`` blocks a number of common
non-category compounds that would otherwise produce obvious false hits.

The vocabulary is deliberately compact and readable so that users can audit,
extend, or replace it for their own research.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Iterable


def _terms(text: str) -> tuple[str, ...]:
    """Split a whitespace-separated term list and remove duplicates."""

    return tuple(dict.fromkeys(text.split()))


def _clean(entries: Iterable[str]) -> tuple[str, ...]:
    """De-duplicate a list of English terms while preserving order."""

    return tuple(dict.fromkeys(e.strip().lower() for e in entries if e and e.strip()))


ZH_LEXICON: "OrderedDict[str, tuple[str, ...]]" = OrderedDict(
    [
        ("pronoun_i", _terms("我")),
        ("pronoun_we", _terms("我们 咱们 咱 我辈 吾辈 我等")),
        ("pronoun_you", _terms("你 您 你们 您们 阁下 诸位 各位")),
        ("pronoun_third", _terms("他 她 它 他们 她们 它们 他人 别人 旁人")),
        (
            "positive_emotion",
            _terms(
                """
                快乐 高兴 欢喜 喜欢 喜爱 热爱 爱 温暖 温柔 幸福 美好 美丽 希望
                愉快 喜悦 欣喜 甜蜜 微笑 笑 欢欣 感动 感激 感谢 满足 宁静 安心
                欣慰 乐观 开朗 明媚 晴朗 鲜艳 灿烂 明亮 光明 自由 可爱 有趣 精彩
                美妙 优美 完美 甜美 快活 欢快 舒畅 舒服 舒心 惬意 陶醉 迷人 动人
                生机 活力 青春 新生 赞叹 赞美 祝福 慈爱 亲切 亲密 恩爱 怜爱 疼爱
                钟爱 喜乐 愉悦 欣然 欣赏 赞颂 歌颂 温情 暖和 和煦 秀美 瑰丽 绚丽
                壮丽 华丽 秀丽 清丽 清秀 雅致 优雅 幽雅 恬静 幽静 安静 平和 和平
                和谐 圆满 美满 顺利 幸运 庆幸 欢迎 可喜 喜庆 欢腾 欢笑 笑容 笑意
                笑眯眯 笑嘻嘻 美滋滋 喜气 喜讯 善意 好意 仁慈 慈悲 温存 温润 清幽
                清静 清爽 清新 亮丽 艳丽 壮美 健美 精美 华美 富丽 辉煌 耀眼 夺目
                悦目 赏心 动听 婉转 悠扬 清脆 嘹亮 温馨 舒坦 畅快 畅然 快意 可亲
                可敬 可佩 可人 感人 撩人 醉人 宜人 热闹 热情 热烈 热心 热忱 欣慰
                喜出望外 心花怒放 赏心悦目 心旷神怡 称心 如意 顺心 甜美 甘美 鲜美
                """
            ),
        ),
        (
            "negative_emotion",
            _terms(
                """
                悲伤 悲哀 悲痛 伤心 难过 痛苦 苦痛 苦恼 苦难 凄惨 凄凉 凄清 凄然
                惨淡 悲惨 哀愁 哀伤 哀怨 忧愁 忧伤 忧郁 抑郁 苦闷 烦闷 烦恼 惆怅
                怅惘 迷惘 失落 绝望 无望 失望 沮丧 消沉 颓废 颓唐 孤独 寂寞 孤寂
                寂寥 冷清 冷漠 残酷 残忍 不幸 泪水 眼泪 泪 哭 哭泣 呜咽 叹息 唉
                沉痛 悲凉 悲苦 悲戚 酸楚 心酸 辛酸 痛楚 哀痛 忧烦 忧闷 郁闷 憋闷
                沉闷 压抑 感伤 多愁善感 闷闷不乐 黯然 黯然神伤 万念俱灰 心灰意冷
                无奈 冷落 凄冷 孤冷 孤单 孤苦 凄苦 悲叹 哀叹 叹气 痛哭 泪下 泪落
                流泪 惨痛 惨苦 苦涩 苦楚 酸辛 悲怆 怆然 怅然 惘然 落寞 自怜 嗟叹
                心痛 心碎 寒心 灰心 消沉 悲伤 愁苦 愁绪 愁闷 忧色 惨然 凄苦 苦水
                苦命 苦处 哀鸣 哀泣 悲泣 泣不成声 泪流满面 痛哭流涕
                """
            ),
        ),
        (
            "anxiety",
            _terms(
                """
                焦虑 焦急 焦躁 不安 忐忑 惶恐 恐慌 恐惧 害怕 惧怕 畏惧 担忧 忧虑
                忧心 担心 紧张 惊慌 惊惶 心惊 胆怯 心悸 战栗 颤抖 神经衰弱 病态
                窒息 焦虑不安 惶恐不安 坐立不安 心惊胆战 提心吊胆 忧心忡忡 不寒而栗
                毛骨悚然 局促 拘束 羞怯 畏缩 疑惧 惊惧 惊恐 畏怯 心慌 发慌 慌乱
                慌张 怔忡 烦躁 焦灼 忧虑重重 担惊受怕 诚惶诚恐 惴惴不安 心神不定
                坐卧不宁 心惊肉跳 疑神疑鬼 忧惧 惊怕 怕人 可怖 恐怖 骇人 骇然
                惊骇 骇怕 心乱 心焦 忧急 忧惶 惊惶失措 手足无措 不知所措 胆战心惊
                """
            ),
        ),
        (
            "anger",
            _terms(
                """
                愤怒 气愤 愤慨 愤恨 愤激 恼怒 恼火 生气 发怒 怒火 怒 恨 憎恨 憎恶
                厌恶 讨厌 痛恨 仇恨 咒骂 诅咒 骂 斥责 埋怨 抱怨 不满 嫉妒 妒忌 愤愤
                愤然 怒目 怒骂 怒吼 咆哮 咬牙切齿 深恶痛绝 可恶 可恨 可憎 气恼 恨恨
                怨恨 怨愤 怨气 愤懑 激愤 公愤 义愤 鄙视 轻蔑 蔑视 嘲讽 讥讽 挖苦
                奚落 痛斥 怒斥 叱骂 恶毒 凶狠 凶恶 残暴 暴虐 专横 霸道 欺凌 侮辱
                羞辱 欺侮 挑衅 敌意 仇视 敌对 反感 憎嫌 恶意 恶念 痛责 责骂 詈骂
                愤恨 气愤 发火 冒火 动怒 激怒 恼恨 痛恶 深恶 厌恶 憎厌 厌恨 怨怼
                怨愤 怒气 怒容 怒色 怒火中烧 暴跳如雷 大发雷霆 咬牙切齿
                """
            ),
        ),
        (
            "cognitive",
            _terms(
                """
                想 觉得 以为 认为 明白 懂得 理解 了解 知道 认识 意识 发现 发觉 记得
                忘记 忘却 记忆 回忆 想起 想到 思索 思考 思量 琢磨 考虑 怀疑 猜疑
                猜想 猜测 想象 幻想 梦想 梦见 领悟 领会 体会 感悟 思忖 思虑 沉思
                省察 反省 料想 意料 预料 推测 推断 判断 分析 研究 观察 注意 关注
                觉察 醒悟 清醒 见解 见识 主见 思辨 推想 寻思 冥想 凝思 遐想 联想
                念及 想念 挂念 惦念 斟酌 权衡 知晓 获悉 得知 构思 设想 料及 想来
                料来 估量 掂量 打量 记住 记起 忆起 忆及 追忆 回想 回味 体味 体察
                洞悉 洞察 看破 看穿 想通 省悟 明了 明晰 清楚 认知 知觉 感觉 猜想
                揣测 揣摩 思谋 谋虑 谋算 盘算 算计 算来 推敲 推求 追究 探究 探讨
                研讨 审视 评判 评价
                """
            ),
        ),
        (
            "causal",
            _terms(
                """
                因为 由于 所以 因此 因而 于是 以致 导致 使得 造成 之所以 既然 缘故
                为的是 为此 从而 进而 于是乎 故此 故而 因之 以至 以至于 原因是
                正因为 由此 由此可见 可见 足见 原来 是因为
                """
            ),
        ),
        (
            "tentative",
            _terms(
                """
                也许 或许 大概 大约 可能 似乎 仿佛 好像 依稀 隐约 差不多 说不定
                未必 不见得 兴许 恐怕 未免 姑且 暂且 大抵 约莫 宛然 俨然 怕是 只怕
                估摸 约摸 大略 粗略 若隐若现 若有若无 也许 或许 难道 莫非
                """
            ),
        ),
        (
            "certainty",
            _terms(
                """
                一定 必定 必然 肯定 当然 确实 的确 绝对 无疑 显然 总是 永远 从来
                始终 必须 务必 千万 绝不 决不 毫无疑问 显而易见 确定 铁定 准保
                势必 定然 自必 明明 分明 着实 实在 毕竟 终究 到底 无论如何 不管怎样
                一直 从来 向来 素来 一贯 始终如一 毫无疑问 不容置疑 毋庸置疑
                """
            ),
        ),
        (
            "negation",
            _terms(
                """
                不 没 没有 无 未 非 莫 勿 毋 无法 不能 不是 不会 不要 不用 不必 不曾
                未曾 并非 并未 毫无 毫不 绝非 无须 无需 未能
                """
            ),
        ),
        (
            "achievement",
            _terms(
                """
                成功 成就 成绩 完成 实现 达到 努力 奋斗 勤奋 刻苦 用功 工作 事业
                目标 计划 打算 责任 负责 认真 仔细 严谨 严格 坚持 决心 毅力 秩序
                纪律 效率 胜利 进步 发展 建设 创造 创立 立功 功业 功名 志愿 志向
                抱负 学业 功课 劳作 勤勉 发奋 发愤 图强 自强 上进 进取 踏实
                务实 细心 用心 尽责 尽职 守时 准时 条理 规矩 规则 制度 组织 管理
                经营 成果 收获 业绩 功绩 伟业 雄心 壮志 立志 确立 达成 完毕 竣工
                筹划 勤苦 发狠 苦干 实干 求实 务本 敬业 忠于职守 尽职尽责 兢兢业业
                任劳任怨 埋头苦干 废寝忘食
                """
            ),
        ),
        (
            "social",
            _terms(
                """
                朋友 友人 知己 同伴 同学 同事 同窗 家人 家庭 亲人 亲属 亲戚 父亲
                母亲 父母 祖母 祖父 外婆 外公 兄弟 姐妹 兄妹 姐姐 妹妹 哥哥 弟弟
                夫妻 妻子 丈夫 儿女 孩子 儿童 保姆 先生 太太 人们 人类 大家 众人
                社会 群众 团体 集体 乡村 故乡 家乡 邻里 街坊 相识 交往 交流 交谈
                说话 谈话 告诉 问候 告别 重逢 相逢 相遇 陪伴 帮助 照料 照顾 关心
                亲情 友情 邻居 老师 学生 伴侣 恋人 情人 爱人 婚事 婚姻 家书 家信
                客人 主人 房东 茶房 车夫 伙伴 玩伴 好友 相处 待人 人情 来往 往来
                探望 拜访 聚会 团圆 亲友 亲朋 父老 乡亲 同胞 世人
                """
            ),
        ),
        (
            "sensory",
            _terms(
                """
                看见 看到 眺望 凝望 凝睇 注视 端详 瞥见 瞥 瞧见 瞧 听见 听到
                倾听 聆听 听 声响 声音 响声 气味 气息 香气 香味 芬芳 芳香 清香 触
                摸 抚摩 抚摸 寒冷 冷 暖 炎热 热 清凉 凉 光线 光彩 光泽 颜色 色彩
                红 白 青 绿 蓝 黄 灰 黑 紫 甜 酸 辣 咸 风 雨 雪 月 月光 月色 花
                花朵 草 树 叶 鸟 虫 鱼 山 河 江 湖 海 水 云 星 星星 天空 大地
                阳光 日光 夕阳 朝阳 晚霞 朝霞 春天 夏天 秋天 冬天 夜色 晨光 雾气
                露水 溪水 河水 海水 山峰 山谷 树林 花园 田野 草地 冰雪 微风 寒风
                细雨 大雨 雷声 嗅 闻到 仰望 俯视 遥望 远眺 近看 细看 美景 香气
                春风 秋风 明月 星空 星光 月色 雪白 碧绿 通红 金黄 漆黑 洁白
                """
            ),
        ),
    ]
)


# Words/phrases that contain a lexicon character but should not be counted as
# that category.  They are matched first in the same longest-match scanner.
ZH_STOP_TERMS: tuple[str, ...] = _terms(
    """
    其他 其她 吉他 吉它 他乡 他日 他年 他处 他国 他方
    不过 不仅 不但 不论 不管 不如 不妨 不久 不少 不错 不断 不禁 不觉 不由得
    不消 不屑 不意 不图 不谓 不止 不只 不同 不一 不时 不单 不光 不外 不无
    不啻 不特 不独 不宁 不若 不似 不胜 不料 不惜 不厌 不倦 不屈 不挠 不羁
    不伦 不类 不肖 不逊 不菲 不亦 不日 不惟 不唯 不然 不期 不虞 不测 不待
    不烦 不劳 不才 不佞 不谷 不吝 不乏 不失 不避 不讳 不揣 不敏 不已
    不约而同 不翼而飞 不速之客 不辞而别 不假思索 不劳而获 不谋而合 不期而遇
    不言而喻 不以为然 不以为意 不足为奇 不可思议 不紧不慢 不慌不忙
    不闻不问 不屈不挠 不三不四 不伦不类 不尴不尬 不卑不亢 不折不扣
    无论 无数 无比 无限 无穷 无边 无际 无端 无妨 无谓 无心 无意 无辜 无愧
    无暇 无误 无缺 无瑕 无双 无上 无名 无尽 无垠 无量 无穷无尽 无边无际
    非常 非但 非凡 非特 是非 非独 非徒 非唯 非惟 除非
    未来 未几 未已 未央 未然 未便 未始 未卜
    淹没 沉没 出没 埋没 没落 没收 没世 没齿 没奈何
    愿望 欲望 声望 威望 名望 盼望 渴望 期望
    时光 光景 风光 风格 风度 作风 风俗 风气 风险 风波 风潮 风头 风趣 风雅
    风韵 风致 风范 风尚 风靡 风闻 风传 风行 风度 风采 风骨 风华 风情
    岁月 月薪 月份
    花费 花招 花样 眼花 花甲 花销 花心 红人 红利 分红 眼红 红火
    空白 白话 表白 辩白 平白 白费 白搭 青年 青睐 青眼 青楼 绿林
    黑心 黑手 雪茄 雪耻 洗雪
    树立 建树 树敌 树人 水平 薪水 风水 口水 墨水 水泥 水货 水分
    云云 人云亦云 云集 云游
    起草 草率 草稿 草案 草创 潦草 草草
    冷静 冷淡 冷酷 冷眼 冷嘲 冷笑 冷遇 冷僻 冷场 冷门
    热门 热潮
    听凭 听任 听差 听候 听众 听天由命
    """
)


EN_LEXICON: "OrderedDict[str, tuple[str, ...]]" = OrderedDict(
    [
        (
            "pronoun_i",
            _clean("i me my mine myself i'm i've i'd i'll".split()),
        ),
        (
            "pronoun_we",
            _clean("we us our ours ourselves we're we've we'd we'll".split()),
        ),
        (
            "pronoun_you",
            _clean("you your yours yourself yourselves you're you've you'd you'll".split()),
        ),
        (
            "pronoun_third",
            _clean(
                """
                he him his himself she her hers herself it its itself they them their
                theirs themselves he's she's it's they're they've they'd they'll
                """.split()
            ),
        ),
        (
            "positive_emotion",
            _clean(
                [
                    "happy", "happiness", "joy", "joyful", "joyfully", "joyous", "glad",
                    "gladly", "love", "loved", "loving", "lovely", "warm", "warmth",
                    "hope", "hopeful", "hopefully", "beautiful", "beauty", "good", "smile",
                    "smiled", "smiles", "smiling", "grateful", "gratitude", "thank", "thanks",
                    "thankful", "sweet", "delight", "delightful", "delighted", "pleasure",
                    "pleasant", "pleased", "please", "enjoy", "enjoys", "enjoyed", "enjoyable",
                    "enjoyment", "fun", "cheerful", "cheer", "cheered", "bright", "brightness",
                    "sunny", "sunshine", "laugh", "laughed", "laughing", "laughter", "excite",
                    "excited", "exciting", "excitement", "content", "contented", "contentment",
                    "calm", "peaceful", "peace", "serene", "serenity", "wonderful", "great",
                    "nice", "fine", "blessed", "bless", "blessing", "relief", "relieved",
                    "relax", "relaxed", "relaxing", "comfort", "comfortable", "cozy", "fond",
                    "fondness", "admire", "admiration", "appreciate", "appreciation", "praise",
                    "welcome", "welcomed", "kind", "kindness", "gentle", "gentleness", "tender",
                    "tenderness", "affection", "affectionate", "carefree", "merry", "jolly",
                    "optimistic", "optimism", "confident", "confidence", "proud", "pride",
                    "satisfying", "satisfied", "satisfaction", "fortunate", "lucky", "luck",
                    "favorite", "favourite", "loveliness", "gladness", "cheerfulness",
                ]
            ),
        ),
        (
            "negative_emotion",
            _clean(
                [
                    "sad", "sadness", "sadly", "unhappy", "sorrow", "sorrows", "sorrowful",
                    "grief", "grieve", "grieved", "grieving", "pain", "pains", "painful",
                    "hurt", "hurts", "hurting", "suffer", "suffers", "suffered", "suffering",
                    "misery", "miserable", "lonely", "loneliness", "lonesome", "cry", "cries",
                    "cried", "crying", "tear", "tears", "weep", "weeps", "weeping", "wept",
                    "despair", "hopeless", "hopelessness", "depressed", "depression", "gloomy",
                    "gloom", "melancholy", "anguish", "agony", "agonizing", "tragic", "tragedy",
                    "unfortunate", "bitter", "bitterness", "heartbroken", "heartache", "mourn",
                    "mourning", "mournful", "sadden", "saddened", "emptiness", "empty", "hollow",
                    "bleak", "dreary", "dismal", "dreadful", "awful", "terrible", "horrible",
                    "distress", "distressed", "upset", "frustrated", "frustration",
                    "disappointed", "disappointing", "disappointment", "regret", "regrets",
                    "regretful", "remorse", "guilty", "guilt", "shame", "ashamed", "worthless",
                    "useless", "meaningless", "helpless", "powerless", "exhausted", "exhaustion",
                    "weary", "weariness", "tired", "fatigue", "desolate", "desolation", "forlorn",
                    "woe", "woeful", "wretched", "sore", "soreness", "troubled", "trouble",
                    "burden", "burdened", "heartbreak", "gloomily", "miserably", "unhappiness",
                    "hopelessly", "painfully", "sorrowfully", "tearful",
                ]
            ),
        ),
        (
            "anxiety",
            _clean(
                [
                    "anxious", "anxiety", "afraid", "fear", "fears", "feared", "fearful",
                    "scared", "worry", "worries", "worried", "worrying", "nervous", "nervously",
                    "panic", "panicked", "tense", "tension", "uneasy", "unease", "dread",
                    "dreaded", "terrified", "terrifying", "terror", "apprehension", "apprehensive",
                    "stress", "stressed", "stressful", "restless", "insecure", "insecurity",
                    "jittery", "shaky", "trembling", "tremble", "nervousness", "phobia", "alarmed",
                    "alarming", "alarm", "foreboding", "misgiving", "misgivings", "horrified",
                    "horrifying", "horror", "frightened", "frightening", "fright", "coward",
                    "cowardly", "timid", "timidity", "fretful", "fret", "worrisome", "edgy",
                    "rattled", "off-balance", "anxiously", "fearfully", "uneasily", "tensely",
                ]
            ),
        ),
        (
            "anger",
            _clean(
                [
                    "angry", "anger", "angrily", "mad", "rage", "raging", "furious", "fury",
                    "hate", "hated", "hatred", "hating", "resent", "resentment", "resentful",
                    "irritated", "irritation", "irritable", "annoyed", "annoying", "annoyance",
                    "disgust", "disgusted", "disgusting", "contempt", "scorn", "scornful",
                    "outrage", "outraged", "hostile", "hostility", "aggressive", "aggression",
                    "violent", "violence", "cruel", "cruelty", "nasty", "provoked", "provoke",
                    "provoking", "offended", "offensive", "insult", "insulted", "insulting",
                    "curse", "cursed", "cursing", "swear", "swore", "swearing", "damn", "damned",
                    "condemn", "condemned", "blame", "blamed", "accuse", "accused", "accusation",
                    "quarrel", "fight", "fought", "fighting", "attack", "attacked", "enemy",
                    "enemies", "revenge", "jealous", "jealousy", "envy", "envious", "fuming",
                    "seething", "hateful", "malicious", "spite", "spiteful", "furiously",
                    "angrily", "resentfully", "contemptuous", "scornfully",
                ]
            ),
        ),
        (
            "cognitive",
            _clean(
                [
                    "think", "thinks", "thought", "thoughts", "thinking", "believe", "believes",
                    "believed", "belief", "beliefs", "understand", "understands", "understood",
                    "understanding", "know", "knows", "knew", "known", "knowledge", "realize",
                    "realizes", "realized", "realizing", "remember", "remembers", "remembered",
                    "memory", "memories", "forget", "forgets", "forgot", "forgotten", "imagine",
                    "imagines", "imagined", "imagination", "dream", "dreams", "dreamed", "dreamt",
                    "wonder", "wonders", "wondered", "consider", "considers", "considered",
                    "considering", "reason", "reasons", "reasoned", "reasoning", "idea", "ideas",
                    "notion", "notions", "insight", "recognize", "recognizes", "recognized",
                    "recognition", "discover", "discovers", "discovered", "discovery", "notice",
                    "notices", "noticed", "learn", "learns", "learned", "learnt", "explore",
                    "explores", "explored", "exploration", "curious", "curiosity", "ponder",
                    "ponders", "pondered", "reflect", "reflects", "reflected", "reflection",
                    "contemplate", "contemplates", "contemplated", "contemplation", "speculate",
                    "speculates", "speculated", "suspect", "suspects", "suspected", "doubt",
                    "doubts", "doubted", "figure", "figures", "figured", "decide", "decides",
                    "decided", "decision", "decisions", "observe", "observes", "observed",
                    "observing", "observation", "observations", "deliberate", "deliberately",
                    "discern", "discerns", "discerned", "comprehend", "comprehends", "comprehended",
                    "comprehension", "recall", "recalls", "recalled", "recollect", "recollects",
                    "recollected", "recollection", "memorize", "memorized", "aware", "awareness",
                    "realization", "conceive", "conceives", "conceived", "reflect",
                ]
            ),
        ),
        (
            "causal",
            _clean(
                [
                    "because", "since", "therefore", "thus", "hence", "consequently",
                    "accordingly", "cause", "causes", "caused", "causing", "due", "owing",
                    "result", "results", "resulted", "resulting", "lead", "leads", "led",
                    "leading", "that's why", "as a result", "because of", "thanks to",
                    "in order to", "so that", "in order that", "for this reason",
                    "on account of", "owing to", "as a consequence", "consequently",
                ]
            ),
        ),
        (
            "tentative",
            _clean(
                [
                    "maybe", "perhaps", "probably", "possibly", "possible", "likely", "unlikely",
                    "seem", "seems", "seemed", "seemingly", "suppose", "supposes", "supposed",
                    "supposing", "roughly", "approximately", "somewhat", "tend", "tends", "tended",
                    "tendency", "guess", "guesses", "guessed", "guessing", "might", "might've",
                    "could", "could've", "would", "would've", "may", "may've", "sort of",
                    "kind of", "more or less", "to some extent", "in a sense", "if possible",
                    "presumably", "presumable", "ostensibly", "apparently", "uncertain",
                    "uncertainty", "unclear", "doubtful", "questionable", "ambivalent",
                    "ambivalence", "tentative", "tentatively", "hesitant", "hesitantly",
                    "hesitation",
                ]
            ),
        ),
        (
            "certainty",
            _clean(
                [
                    "always", "certainly", "certain", "definitely", "definite", "absolutely",
                    "absolute", "surely", "sure", "obviously", "obvious", "clearly", "clear",
                    "undoubtedly", "undoubted", "must", "of course", "indeed", "truly", "true",
                    "truth", "fact", "facts", "actually", "really", "real", "without doubt",
                    "no doubt", "unquestionably", "indisputably", "inevitable", "inevitably",
                    "impossible", "naturally", "unquestionable", "confirmed", "certainty",
                    "decidedly", "assuredly", "for certain", "obviously", "definitely",
                ]
            ),
        ),
        (
            "negation",
            _clean(
                [
                    "no", "not", "never", "none", "nothing", "nobody", "nowhere", "neither",
                    "nor", "without", "cannot", "can't", "won't", "don't", "doesn't", "didn't",
                    "isn't", "aren't", "wasn't", "weren't", "shouldn't", "wouldn't", "couldn't",
                    "hardly", "scarcely", "barely", "rarely", "seldom", "nope", "no one",
                    "ain't", "haven't", "hasn't", "hadn't", "mustn't", "mightn't", "needn't",
                    "shan't", "nothingness",
                ]
            ),
        ),
        (
            "achievement",
            _clean(
                [
                    "achieve", "achieves", "achieved", "achieving", "achievement", "achievements",
                    "success", "successes", "successful", "succeed", "succeeds", "succeeded",
                    "accomplish", "accomplishes", "accomplished", "accomplishing",
                    "accomplishment", "accomplishments", "complete", "completes", "completed",
                    "completing", "completion", "effort", "efforts", "strive", "strives",
                    "strived", "striving", "work", "works", "worked", "working", "career",
                    "careers", "goal", "goals", "target", "targets", "plan", "plans", "planned",
                    "planning", "responsibility", "responsibilities", "responsible", "discipline",
                    "disciplined", "orderly", "organize", "organizes", "organized", "organizing",
                    "organization", "organizations", "task", "tasks", "duty", "duties",
                    "persevere", "perseveres", "persevered", "perseverance", "persistence",
                    "persistent", "determined", "determination", "progress", "productive",
                    "productivity", "efficient", "efficiency", "finish", "finishes", "finished",
                    "finishing", "fulfill", "fulfills", "fulfilled", "fulfilling", "ambition",
                    "ambitions", "ambitious", "diligent", "diligence", "hardworking", "busy",
                    "schedule", "schedules", "scheduled", "punctual", "achiever", "achievers",
                    "productively", "busily", "dutiful", "dutifully",
                ]
            ),
        ),
        (
            "social",
            _clean(
                [
                    "family", "families", "friend", "friends", "friendship", "friendships",
                    "mother", "mothers", "father", "fathers", "parent", "parents", "home", "homes",
                    "neighbor", "neighbors", "neighbour", "neighbours", "colleague", "colleagues",
                    "classmate", "classmates", "teacher", "teachers", "student", "students",
                    "people", "person", "persons", "society", "societies", "community",
                    "communities", "together", "talk", "talks", "talked", "talking", "chat",
                    "chats", "chatted", "chatting", "conversation", "conversations", "converse",
                    "meet", "meets", "met", "meeting", "meetings", "visit", "visits", "visited",
                    "visiting", "help", "helps", "helped", "helping", "care", "cares", "cared",
                    "caring", "share", "shares", "shared", "sharing", "relationship",
                    "relationships", "relate", "related", "trust", "trusts", "trusted",
                    "accompany", "accompanies", "accompanied", "company", "farewell", "goodbye",
                    "goodbyes", "greet", "greets", "greeted", "greeting", "greetings", "child",
                    "children", "wife", "wives", "husband", "husbands", "brother", "brothers",
                    "sister", "sisters", "uncle", "uncles", "aunt", "aunts", "grandmother",
                    "grandfather", "cousin", "cousins", "relative", "relatives", "marriage",
                    "married", "marry", "couple", "couples", "partner", "partners", "companion",
                    "companions", "group", "groups", "team", "teams", "member", "members", "human",
                    "humans", "everyone", "everybody", "someone", "somebody", "anyone", "anybody",
                    "folks", "sociable", "social", "socially", "interpersonal", "intimacy",
                    "intimate", "bond", "bonds", "bonding", "gathering", "gatherings", "reunion",
                ]
            ),
        ),
        (
            "sensory",
            _clean(
                [
                    "see", "sees", "saw", "seen", "seeing", "look", "looks", "looked", "looking",
                    "watch", "watches", "watched", "watching", "gaze", "gazes", "gazed", "gazing",
                    "stare", "stares", "stared", "staring", "glance", "glances", "glanced",
                    "glancing", "glimpse", "glimpses", "glimpsed", "hear", "hears", "heard",
                    "hearing", "listen", "listens", "listened", "listening", "sound", "sounds",
                    "sounded", "sounding", "smell", "smells", "smelled", "scent", "scents",
                    "scented", "fragrance", "fragrant", "perfume", "touch", "touches", "touched",
                    "touching", "feel", "feels", "felt", "feeling", "feelings", "cold", "colder",
                    "coldest", "hot", "hotter", "hottest", "heat", "cool", "cooler", "coolest",
                    "light", "lights", "lighted", "lighting", "colour", "colours", "color", "colors",
                    "colored", "coloured", "red", "white", "green", "blue", "yellow", "gray",
                    "grey", "black", "purple", "orange", "pink", "brown", "wind", "winds", "windy",
                    "rain", "rains", "rained", "raining", "rainy", "snow", "snows", "snowed",
                    "snowing", "snowy", "moon", "moonlight", "flower", "flowers", "flowering",
                    "grass", "grasses", "tree", "trees", "leaf", "leaves", "bird", "birds", "fish",
                    "fishes", "mountain", "mountains", "river", "rivers", "stream", "streams",
                    "lake", "lakes", "sea", "seas", "ocean", "oceans", "water", "waters", "sky",
                    "skies", "cloud", "clouds", "cloudy", "star", "stars", "starry", "sunlight",
                    "sunrise", "sunset", "night", "nights", "evening", "evenings", "morning",
                    "mornings", "dawn", "dusk", "twilight", "season", "seasons", "spring",
                    "summer", "autumn", "winter", "landscape", "scenery", "sensation", "senses",
                    "sight", "smoke", "mist", "fog", "rainbow", "shadow", "shadows", "silver",
                    "golden", "gold", "shine", "shines", "shone", "shining", "glow", "glowing",
                    "glitter", "glittering", "sparkle", "sparkling", "brightly", "dark", "darkness",
                    "silence", "silent", "quiet", "quietly", "murmur", "whisper", "echo", "echoes",
                ]
            ),
        ),
    ]
)

CATEGORIES = tuple(ZH_LEXICON.keys())
if tuple(EN_LEXICON.keys()) != CATEGORIES:
    raise RuntimeError("Chinese and English lexicons define different categories")

SUPPORTED_LANGUAGES = ("zh", "en")


def lexicon_conflicts(language: str) -> dict[str, list[str]]:
    """Return entries that occur in more than one category (should be empty)."""

    lexicon = ZH_LEXICON if language == "zh" else EN_LEXICON
    seen: dict[str, str] = {}
    conflicts: dict[str, list[str]] = {}
    for category, terms in lexicon.items():
        for term in terms:
            if term in seen and seen[term] != category:
                conflicts.setdefault(term, [seen[term]]).append(category)
            else:
                seen[term] = category
    return conflicts


def validate_lexicons() -> None:
    for language in SUPPORTED_LANGUAGES:
        conflicts = lexicon_conflicts(language)
        if conflicts:
            raise RuntimeError(f"duplicate lexicon entries in {language}: {conflicts}")

    # Stop entries must not shadow a real category entry.
    category_terms = {term for terms in ZH_LEXICON.values() for term in terms}
    clashes = sorted(category_terms.intersection(ZH_STOP_TERMS))
    if clashes:
        raise RuntimeError(f"stop terms clash with lexicon terms: {clashes}")


validate_lexicons()
