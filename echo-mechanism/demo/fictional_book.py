"""《未寄出的四季》完全虚构样本的单一数据源。

本模块的所有人物、信件、日期、地点和经历均为虚构，仅用于本地演示。
不读取任何真实北秋漂流本资料，也不调用 OCR/付费 AI 服务。
"""

from __future__ import annotations

BOOK_TITLE = "未寄出的四季"
DATA_NOTICE = "全虚构演示资料 · 请勿写入真实个人信息"

ADMIN_ACCOUNT = {
    "key": "admin",
    "email": "wjds-admin@wujide.example.test",
    "username": "wjds_admin",
    "display_name": "虚构管理员·云舟（兼档案整理）",
    "label": "管理员（现有 admin 角色，同时承担档案整理；当前无独立档案整理角色）",
}

# 12 名虚构参与者账号（现有模型只有 user/admin 两种角色）。
PARTICIPANTS = [
    {
        "key": "linqiu",
        "email": "linqiu@wujide.example.test",
        "username": "wjds_linqiu",
        "display_name": "虚构·林秋",
        "label": "虚构作者（user）",
    },
    {
        "key": "xiaohe",
        "email": "xiaohe@wujide.example.test",
        "username": "wjds_xiaohe",
        "display_name": "虚构·小禾",
        "label": "普通参与者（user）",
    },
    {
        "key": "xiaosong",
        "email": "xiaosong@wujide.example.test",
        "username": "wjds_xiaosong",
        "display_name": "虚构·小松",
        "label": "无关联用户（user；未参与任何条目或授权）",
    },
    {
        "key": "zhixia",
        "email": "zhixia@wujide.example.test",
        "username": "wjds_zhixia",
        "display_name": "虚构·知夏",
        "label": "参与者/另一作者（user）",
    },
    {
        "key": "guizhou",
        "email": "guizhou@wujide.example.test",
        "username": "wjds_guizhou",
        "display_name": "虚构·归舟",
        "label": "参与者（user）",
    },
    {
        "key": "wanqing",
        "email": "wanqing@wujide.example.test",
        "username": "wjds_wanqing",
        "display_name": "虚构·晚晴",
        "label": "参与者（user）",
    },
    {
        "key": "boyan",
        "email": "boyan@wujide.example.test",
        "username": "wjds_boyan",
        "display_name": "虚构·泊言",
        "label": "参与者（user）",
    },
    {
        "key": "tinglan",
        "email": "tinglan@wujide.example.test",
        "username": "wjds_tinglan",
        "display_name": "虚构·听澜",
        "label": "参与者（user）",
    },
    {
        "key": "zhiwei",
        "email": "zhiwei@wujide.example.test",
        "username": "wjds_zhiwei",
        "display_name": "虚构·知微",
        "label": "参与者（user）",
    },
    {
        "key": "qiaomu",
        "email": "qiaomu@wujide.example.test",
        "username": "wjds_qiaomu",
        "display_name": "虚构·乔木",
        "label": "参与者/虚构绘画者（user）",
    },
    {
        "key": "wenyan",
        "email": "wenyan@wujide.example.test",
        "username": "wjds_wenyan",
        "display_name": "虚构·温言",
        "label": "参与者（user）",
    },
    {
        "key": "shiguang",
        "email": "shiguang@wujide.example.test",
        "username": "wjds_shiguang",
        "display_name": "虚构·拾光",
        "label": "参与者（user）",
    },
]

DISPLAY = {
    "admin": ADMIN_ACCOUNT["display_name"],
    **{p["key"]: p["display_name"] for p in PARTICIPANTS},
}


def _r(author_key, author, text, *, errors=None, label=None):
    return {
        "author_key": author_key,
        "author": author,
        "text": text.strip(),
        "errors": errors or [],
        "label": label or "",
    }


PAGES = [
    {
        "id": "WJDS-P01",
        "chapter": "封面",
        "kind": "cover",
        "page_type": "mixed",
        "date": None,
        "heading": "《未寄出的四季》",
        "title": "未寄出的四季 · 全虚构封面",
        "regions": [
            _r(
                None,
                "全虚构样本",
                "四季漂流本 · 全虚构演示样本\n\n编辑：雾屿镇四季信箱计划（虚构）\n写作与绘画：本册十二位虚构参与者\n\n本册人物、地点、信件与全部经历均为虚构，\n不对应任何真实的人、地点、事件或资料。\n仅用于 Echo Mechanism Alpha 产品体验。",
                errors=[("四季漂流本", "四委漂流本")],
            )
        ],
        "summary": "封面：手绘四季纹样、书名、全虚构声明。",
    },
    {
        "id": "WJDS-P02",
        "chapter": "说明",
        "kind": "notice",
        "page_type": "text",
        "date": "2026-09-23",
        "heading": "漂流说明：如何读一本没有寄出的书",
        "title": "漂流说明",
        "regions": [
            _r(
                "admin",
                "虚构·云舟（整理者）",
                "这本漂流本收集了雾屿镇虚构文学小组二十年的四季留言。每一封信都从未寄出，却被时间好好保存。\n\n阅读时不必按顺序：你可以从春天读到冬天，也可以在某一页停下来，留下一段回声。请只读虚构内容，不要写下真实姓名、住址或联系方式。\n\n本册所有文字和图画都是为演示而编造。愿你在四季之间，听见一段虚构的来信。",
                errors=[("不要写下真实姓名", "不要写下真识姓名")],
            )
        ],
        "summary": "漂流说明；只读、留回声、不得填写真实个人信息的引导。",
    },
    {
        "id": "WJDS-P03",
        "chapter": "春",
        "kind": "letter",
        "page_type": "text",
        "date": "2018-03-21",
        "heading": "惊蛰之后的第一封信",
        "title": "惊蛰之后的第一封信",
        "regions": [
            _r(
                "linqiu",
                "虚构·林秋",
                "阿遥：\n\n昨夜雾屿落了第一场春雨，老槐树把影子投在我的窗上，像一封没有写完的信。我把想说的话写在旧信纸背面，字迹被潮气晕开，倒像春天替我添了几笔墨。\n\n如果你也看见巷口的青苔，请替我向它问好。等风暖一点，我会把这页折成纸船，放进浅溪。\n\n——林秋，虚构于2018年3月21日",
                errors=[("老槐树", "老愧树")],
            )
        ],
        "summary": "春·单人留言；林秋写给虚构的阿遥；公开原声示例。",
    },
    {
        "id": "WJDS-P04",
        "chapter": "春",
        "kind": "letter",
        "page_type": "text",
        "date": "2018-04-02",
        "heading": "给阿远的长信（上）",
        "title": "给阿远的长信（上）",
        "regions": [
            _r(
                "linqiu",
                "虚构·林秋",
                "阿远：\n\n你走后的第一个春天，我把日历翻得很慢。巷口的邮筒已经掉漆，投信口却还认得我的字。起初我每天写一封，后来只在想你的夜里写。信纸从梨花白换成了雾青，信封却一个也没有寄出。\n\n我想告诉你，旧院里的秋千还在，只是没有人再催我回家吃饭。",
                errors=[("邮筒", "由筒")],
            )
        ],
        "summary": "跨页长信 1/3 上半页：林秋给虚构的阿远。",
    },
    {
        "id": "WJDS-P05",
        "chapter": "春",
        "kind": "letter",
        "page_type": "text",
        "date": "2018-04-02",
        "heading": "给阿远的长信（下）",
        "title": "给阿远的长信（下）",
        "regions": [
            _r(
                "linqiu",
                "虚构·林秋",
                "阿远：\n\n昨天我整理抽屉，找到你留下的那枚车票。背面有你画的太阳，圆得不太像太阳，倒像一只刚学会发光的橘子。我笑了很久，然后把票夹回原处。\n\n春天快要结束了。我把这封长信留在漂流本的第四页和第五页之间，等下一个翻开它的人把它读完。\n\n——始终没有署上日期的林秋",
                errors=[("车票", "车栗")],
            )
        ],
        "summary": "跨页长信 1/3 下半页：与 WJDS-P04 合并为一个内容条目/原声。",
    },
    {
        "id": "WJDS-P06",
        "chapter": "春",
        "kind": "guestbook",
        "page_type": "mixed",
        "date": "2018-04-15",
        "heading": "春·檐下留言三则",
        "title": "春·檐下留言三则",
        "regions": [
            _r(
                "zhixia",
                "虚构·知夏",
                "檐下的雨滴答了一夜。我把新折的柳枝插在玻璃瓶里，忽然觉得春天也可以被留在屋里。愿每个晚归的人，都有一盏不灭的灯。",
                errors=[("玻璃瓶", "玻离瓶")],
                label="留言一",
            ),
            _r(
                "guizhou",
                "虚构·归舟",
                "路过雾屿的时候，风把蒲公英吹到我的袖口。我在这里停了一晚，认识了会修钟表的老人，也听见了很远处的火车。原来陌生的小镇，也会替人收藏片刻的安定。",
                label="留言二",
            ),
            _r(
                "wanqing",
                "虚构·晚晴",
                "谢谢上一页留下名字的人。我没见过你，却在这行字里闻到了雨后的泥土香。春天很短，幸好我们还有一本可以慢慢翻的书。",
                label="留言三",
            ),
        ],
        "summary": "多作者页 1：知夏、归舟、晚晴各留一则；分区=r01/r02/r03。",
    },
    {
        "id": "WJDS-P07",
        "chapter": "春",
        "kind": "drawing",
        "page_type": "image",
        "date": "2018-05-04",
        "heading": "春·纸鸢（虚构绘画）",
        "title": "春·纸鸢",
        "regions": [
            _r(
                "qiaomu",
                "虚构·乔木",
                "《纸鸢》\n乔木画\n\n线在手里，风在天上。\n那只没有画眼睛的燕子，\n替我看完了整个春天。",
                errors=[("纸鸢", "纸鸳")],
            )
        ],
        "summary": "虚构绘画页：乔木画纸鸢与手写小诗。",
    },
    {
        "id": "WJDS-P08",
        "chapter": "夏",
        "kind": "letter",
        "page_type": "text",
        "date": "2019-07-14",
        "heading": "梧桐树下的午后",
        "title": "梧桐树下的午后",
        "regions": [
            _r(
                "boyan",
                "虚构·泊言",
                "那年夏天热得早，梧桐叶把阳光筛成一地碎金。我坐在旧书摊旁的长椅上，听完了一卷磁带。卖冰棍的铃铛从巷头响到巷尾，我却舍不得起身。\n\n如果时间一定要往前走，就请把这一刻放在最前面：蝉声很长，风很轻，我们什么都不用急着回答。",
                errors=[("磁带", "磁代")],
            )
        ],
        "summary": "夏·单人留言；泊言写夏日午后；公开原声示例。",
    },
    {
        "id": "WJDS-P09",
        "chapter": "夏",
        "kind": "guestbook",
        "page_type": "mixed",
        "date": "2019-08-01",
        "heading": "夏·蝉声留言簿",
        "title": "夏·蝉声留言簿",
        "regions": [
            _r(
                "tinglan",
                "虚构·听澜",
                "夏夜的风穿过纱窗，把桌上的信纸吹得沙沙响。我写下今天的第一句话：愿你抬头时，刚好看见一颗缓慢的星。",
                errors=[("纱窗", "沙窗")],
                label="留言一",
            ),
            _r(
                "zhiwei",
                "虚构·知微",
                "汽水冒着细小的泡，玻璃杯壁上有水珠往下走。我把没说完的话留在杯底，等下一个读者替我把它喝完。",
                label="留言二",
            ),
            _r(
                "qiaomu",
                "虚构·乔木",
                "画了一扇没有关上的窗。窗外是蝉、月光和一条不知道通向哪里的路。如果你看懂了，就当作我寄给你的明信片。",
                label="留言三",
            ),
        ],
        "summary": "多作者页 2：听澜、知微、乔木。乔木的留言用于预约公开原声示例。",
    },
    {
        "id": "WJDS-P10",
        "chapter": "夏",
        "kind": "letter",
        "page_type": "text",
        "date": "2019-06-30",
        "heading": "寄往潮汐的信（上）",
        "title": "寄往潮汐的信（上）",
        "regions": [
            _r(
                "zhixia",
                "虚构·知夏",
                "给潮汐：\n\n等潮水退下去，我才发现沙滩上留下一圈一圈的纹。像是有人用指头写了什么，又被海轻轻擦掉。我蹲在那里看了很久，直到裤脚被浪花打湿。\n\n你从前总说，没有寄出的信会变成潮汐，在某个夜晚回到写信人的梦里。我一直不信。可今晚窗外的海声，真的很像你的笑声。",
                errors=[("潮水", "朝水")],
            )
        ],
        "summary": "跨页长信 2/3 上半页：知夏给潮汐。",
    },
    {
        "id": "WJDS-P11",
        "chapter": "夏",
        "kind": "letter",
        "page_type": "text",
        "date": "2019-06-30",
        "heading": "寄往潮汐的信（下）",
        "title": "寄往潮汐的信（下）",
        "regions": [
            _r(
                "zhixia",
                "虚构·知夏",
                "若有一天你读到这里，请替我把信折成一只很小的船。它不必抵达港口，只要在月光下漂过一段路，我就算收到了回音。\n\n夏夜太短，长信太长。剩下的半页留给海浪，等你来替我把结尾写完。\n\n——知夏，2019年6月30日",
                errors=[("港口", "港囗")],
            )
        ],
        "summary": "跨页长信 2/3 下半页：与 WJDS-P10 合并为一个内容条目/原声。",
    },
    {
        "id": "WJDS-P12",
        "chapter": "夏",
        "kind": "mixed_art",
        "page_type": "mixed",
        "date": "2019",
        "heading": "玻璃瓶里的夏天",
        "title": "玻璃瓶里的夏天（仅知年份）",
        "regions": [
            _r(
                "wanqing",
                "虚构·晚晴",
                "《玻璃瓶里的夏天》\n\n一只空玻璃瓶，装过橘子汽水，也装过七星瓢虫和一小片榕树叶。\n\n那时我们以为夏天永远不会结束。",
                errors=[("榕树叶", "容树叶")],
            )
        ],
        "summary": "混合图文页：汽水瓶与汽水票插画 + 短诗；历史日期只有年份 2019。",
    },
    {
        "id": "WJDS-P13",
        "chapter": "秋",
        "kind": "letter",
        "page_type": "text",
        "date": "2020-10-03",
        "heading": "桂花开在回信里",
        "title": "桂花开在回信里",
        "regions": [
            _r(
                "wenyan",
                "虚构·温言",
                "拾光：\n\n院子里的桂花开了，香气顺着窗缝钻进屋子。我把晒干的桂花装进小布袋，夹在这封信里。你上次问我秋天是什么味道，我想大概就是：傍晚的粥香、刚翻开的书页，还有一句迟迟没有说出口的谢谢。\n\n——温言，2020年10月3日",
                errors=[("小布袋", "小布代")],
            )
        ],
        "summary": "秋·单人留言；温言给拾光；公开原声示例。",
    },
    {
        "id": "WJDS-P14",
        "chapter": "秋",
        "kind": "guestbook",
        "page_type": "mixed",
        "date": "2020-10-18",
        "heading": "秋·灯下留言三则",
        "title": "秋·灯下留言三则",
        "regions": [
            _r(
                "linqiu",
                "虚构·林秋",
                "秋天来时，窗外的银杏一夜之间全黄了。我拾起最完整的一片，夹进你借给我的那本书里。等到冬天翻到那一页，你就会知道我认真回答了你的来信。",
                errors=[("银杏", "银兴")],
                label="留言一",
            ),
            _r(
                "xiaohe",
                "虚构·小禾",
                "我把第一杯热豆浆捧在手里，忽然想起小时候放学路上的那盏路灯。灯下总有一个等我的人。如今我也愿意做那个为别人留一盏灯的人。",
                label="留言二",
            ),
            _r(
                "boyan",
                "虚构·泊言",
                "来信收到了。我的秋天很简单：一件薄外套、一杯温热的茶，还有一首循环了很多遍的老歌。歌里唱什么我已经忘了，只记得那时的风很慢。",
                label="留言三",
            ),
        ],
        "summary": "多作者页 3：林秋、小禾、泊言；小禾留言将生成一份私有待审核原声。",
    },
    {
        "id": "WJDS-P15",
        "chapter": "秋",
        "kind": "letter",
        "page_type": "text",
        "date": "2020-11-07",
        "heading": "写给冬天的长信（上）",
        "title": "写给冬天的长信（上）",
        "regions": [
            _r(
                "zhiwei",
                "虚构·知微",
                "给冬天：\n\n你还没有来，我已经开始准备围巾和热茶。可我也知道，你一直站在秋天的背后，等最后一枚叶子落下，才肯敲我的窗。\n\n我想和你商量一件事：可不可以慢一点来？让我把尚未看完的晚霞看完，让我给远方的朋友写完回信，再让第一场雪落下。",
                errors=[("围巾", "围今")],
            )
        ],
        "summary": "跨页长信 3/3 上半页：知微给冬天。",
    },
    {
        "id": "WJDS-P16",
        "chapter": "秋",
        "kind": "letter",
        "page_type": "text",
        "date": "2020-11-07",
        "heading": "写给冬天的长信（下）",
        "title": "写给冬天的长信（下）",
        "regions": [
            _r(
                "zhiwei",
                "虚构·知微",
                "如果雪还是如约而至，我想在窗上画一扇小小的门。门里点着灯，桌上放着刚烤好的红薯。晚归的人循着光走到门前，就会发现冬天其实也有柔软的入口。\n\n信就写到这里。下一场雪来的时候，我会把这一页读给你听。\n\n——知微，虚构于2020年11月7日",
                errors=[("红薯", "红暑")],
            )
        ],
        "summary": "跨页长信 3/3 下半页：与 WJDS-P15 合并为一个内容条目/原声。",
    },
    {
        "id": "WJDS-P17",
        "chapter": "秋",
        "kind": "undated",
        "page_type": "text",
        "date": None,
        "heading": "没有日期的便笺",
        "title": "没有日期的便笺",
        "regions": [
            _r(
                "shiguang",
                "虚构·拾光",
                "我不知道这封信写于哪一天。\n只记得那天的水壶刚刚烧开，窗台上的薄荷绿得很亮。我把电视的声音调小，听见楼下有人骑车经过，车铃响了两声。\n\n后来我再也没有见过那样的下午。所以我没有写日期，请你替我记得。",
                errors=[("薄荷", "薄何")],
            )
        ],
        "summary": "无日期内容：拾光的便笺；历史日期保持“不详”，不猜测。",
    },
    {
        "id": "WJDS-P18",
        "chapter": "秋",
        "kind": "guestbook",
        "page_type": "mixed",
        "date": "2022",
        "heading": "秋·只记得年份的留言",
        "title": "秋·只记得年份的留言",
        "regions": [
            _r(
                "wenyan",
                "虚构·温言",
                "这一年只记得秋天特别长。我把落叶扫成一堆，却舍不得点火。风吹过来的时候，它们像一群终于肯停下来的蝴蝶。",
                errors=[("落叶", "落页")],
                label="留言一",
            ),
            _r(
                "qiaomu",
                "虚构·乔木",
                "画了一盏放在窗台的旧台灯。灯罩有一条裂痕，是搬家时留下的。我没有把它修好，因为灯光漏出来的样子，像一小束温柔的月光。",
                label="留言二",
            ),
        ],
        "summary": "多作者页 4：温言、乔木；历史日期只有年份 2022。",
    },
    {
        "id": "WJDS-P19",
        "chapter": "冬",
        "kind": "restricted",
        "page_type": "text",
        "date": "2023-12-02",
        "heading": "冬·未获公开授权的手记",
        "title": "冬·未获公开授权的手记",
        "regions": [
            _r(
                "guizhou",
                "虚构·归舟",
                "冬至那天，我在旧书店角落里找到一本没有封面的书。第一页写着一句话：不是所有被写下来的事，都适合被所有人看见。我把它抄在这里，只想留给自己。\n\n有些记忆像冬天的河面，远远看着结了冰，走近才知道底下仍有水声。",
                errors=[("旧书店", "旧书电")],
            )
        ],
        "summary": "未获公开授权内容：归舟手记；档案授权只许内部查看/生成草稿，不含 public_display。",
    },
    {
        "id": "WJDS-P20",
        "chapter": "冬",
        "kind": "partial_authorized",
        "page_type": "text",
        "date": "2023-12-21",
        "heading": "十二月的手写明信片",
        "title": "十二月的手写明信片",
        "regions": [
            _r(
                "linqiu",
                "虚构·林秋",
                "林秋：\n\n冬至前后，雾屿下了第一场小雪。我把温热的牛奶放在窗边，很快结了一层薄薄的奶皮。街角面包店亮着橘色的灯，玻璃上全是白雾。\n\n如果这一年有什么值得留下，大概就是这些普通又明亮的小事。\n\n——林秋，2023年12月21日",
                errors=[("奶皮", "奶波")],
            )
        ],
        "summary": "部分授权内容：林秋的手写明信片；档案授权 8 项中仅 4 项开启（含 public_display）。",
    },
    {
        "id": "WJDS-P21",
        "chapter": "冬",
        "kind": "guestbook",
        "page_type": "mixed",
        "date": "2024-01-06",
        "heading": "冬·雪夜留言两则",
        "title": "冬·雪夜留言两则",
        "regions": [
            _r(
                "zhixia",
                "虚构·知夏",
                "雪落在屋檐上，没有一点声音。我把围巾往上拉了拉，却还是站在楼下看了一会儿。也许明天太阳出来，它们就会消失。可此刻的白，是真的。",
                errors=[("屋檐", "屋沿")],
                label="留言一",
            ),
            _r(
                "tinglan",
                "虚构·听澜",
                "我把手套忘在了长椅上，回去找的时候已经积了薄薄一层雪。没关系，就当是冬天借走了我的手套。下次见面，我会重新送你一双暖和的。",
                label="留言二",
            ),
        ],
        "summary": "多作者页 5：知夏、听澜；听澜的留言将用于“来源授权已撤回”的隐藏原声示例。",
    },
    {
        "id": "WJDS-P22",
        "chapter": "冬",
        "kind": "anonymous",
        "page_type": "mixed",
        "date": "2024-12-31",
        "heading": "未寄出的第八封信",
        "title": "未寄出的第八封信（匿名）",
        "regions": [
            _r(
                None,
                "匿名旅人（虚构）",
                "给读到这里的陌生人：\n\n我不知道你是谁，也不知道这封信会在什么时候被翻开。写它的时候，窗外刚下过一场雨，屋里只剩一盏灯和一支笔。\n\n我把自己藏进了没有署名的字里。如果你也曾在某个夜晚，对一封没有地址的信说过“我收到了”，请留一段回声给我。",
                errors=[("署名", "暑名")],
            )
        ],
        "summary": "匿名留言：作者显示为“匿名旅人（虚构）”，不绑定真实账号；公开原声以匿名显示。",
    },
    {
        "id": "WJDS-P23",
        "chapter": "空白",
        "kind": "blank",
        "page_type": "blank",
        "date": None,
        "heading": "空白页（有意留白）",
        "title": "空白页（有意留白）",
        "regions": [
            _r(
                None,
                "全虚构样本",
                "（本页有意留白，给未来的读者写下自己的四季。）",
                errors=[("留白", "留自")],
            )
        ],
        "summary": "空白页：只有页眉页脚、淡格线与全虚构提示；不建立内容条目。",
    },
    {
        "id": "WJDS-P24",
        "chapter": "后记",
        "kind": "afterword",
        "page_type": "text",
        "date": "2026-09-23",
        "heading": "后记：让四季继续漂流",
        "title": "后记：让四季继续漂流",
        "regions": [
            _r(
                "admin",
                "虚构·云舟（整理者）",
                "亲爱的读者：\n\n感谢你翻开《未寄出的四季》。这不是一本需要从头读到尾的书，也不是一本属于某个真实人的日记。十二位虚构参与者把春夏秋冬写进了同一本漂流本，又把它交给下一位陌生人。\n\n合上它之前，请留下一点回声，再把它传给下一个人。愿每一封没有寄出的信，都能在某个时刻被认真读到。\n\n——虚构整理者 云舟，2026年9月23日",
                errors=[("漂流本", "漂流木")],
            )
        ],
        "summary": "后记与致谢；云舟整理；演示档案授权全部 8 项与完整授权标签。",
    },
]


def day(y, m, d):
    return {"precision": "day", "year": y, "month": m, "day": d}


def year(y):
    return {"precision": "year", "year": y, "month": None, "day": None}


def now():
    return {"precision": "unknown", "year": None, "month": None, "day": None}


def _e(
    key,
    title,
    pages,
    author_key,
    entry_type,
    date,
    *,
    region=None,
    notes=None,
    summary="",
):
    """pages: [page_id, ...]; region: optional [(page_id, ordinal)] for regional entries."""
    return {
        "key": key,
        "title": title,
        "pages": pages,
        "author_key": author_key,
        "entry_type": entry_type,
        "date": date,
        "region": region,
        "notes": notes,
        "summary": summary,
    }


ENTRIES = [
    _e(
        "e01",
        "写在最前面的话",
        ["WJDS-P02"],
        "admin",
        "handwritten_note",
        day(2026, 9, 23),
        summary="整理者说明",
    ),
    _e(
        "e02",
        "惊蛰之后的第一封信",
        ["WJDS-P03"],
        "linqiu",
        "letter",
        day(2018, 3, 21),
        summary="春·单人留言",
    ),
    _e(
        "e03",
        "给阿远的长信",
        ["WJDS-P04", "WJDS-P05"],
        "linqiu",
        "letter",
        day(2018, 4, 2),
        summary="跨页1（WJDS-P04+05）",
    ),
    _e(
        "e04",
        "檐下春雨",
        ["WJDS-P06"],
        "zhixia",
        "handwritten_note",
        day(2018, 4, 15),
        region=[("WJDS-P06", 1)],
        summary="多作者页1 r1",
    ),
    _e(
        "e05",
        "路过雾屿的风",
        ["WJDS-P06"],
        "guizhou",
        "handwritten_note",
        day(2018, 4, 15),
        region=[("WJDS-P06", 2)],
        summary="多作者页1 r2",
    ),
    _e(
        "e06",
        "春雨里的泥土香",
        ["WJDS-P06"],
        "wanqing",
        "handwritten_note",
        day(2018, 4, 15),
        region=[("WJDS-P06", 3)],
        summary="多作者页1 r3；私有待审草稿",
    ),
    _e(
        "e07",
        "纸鸢飞过春天",
        ["WJDS-P07"],
        "qiaomu",
        "drawing",
        day(2018, 5, 4),
        summary="虚构绘画",
    ),
    _e(
        "e08",
        "梧桐树下的午后",
        ["WJDS-P08"],
        "boyan",
        "handwritten_note",
        day(2019, 7, 14),
        summary="夏·单人留言",
    ),
    _e(
        "e09",
        "夏夜的第一颗星",
        ["WJDS-P09"],
        "tinglan",
        "handwritten_note",
        day(2019, 8, 1),
        region=[("WJDS-P09", 1)],
        summary="多作者页2 r1",
    ),
    _e(
        "e10",
        "汽水杯底的话",
        ["WJDS-P09"],
        "zhiwei",
        "handwritten_note",
        day(2019, 8, 1),
        region=[("WJDS-P09", 2)],
        summary="多作者页2 r2",
    ),
    _e(
        "e11",
        "一扇没有关上的窗",
        ["WJDS-P09"],
        "qiaomu",
        "mixed",
        day(2019, 8, 1),
        region=[("WJDS-P09", 3)],
        summary="多作者页2 r3；未来预约公开原声",
    ),
    _e(
        "e12",
        "寄往潮汐的信",
        ["WJDS-P10", "WJDS-P11"],
        "zhixia",
        "long_text",
        day(2019, 6, 30),
        summary="跨页2（WJDS-P10+11）",
    ),
    _e(
        "e13",
        "玻璃瓶里的夏天",
        ["WJDS-P12"],
        "wanqing",
        "mixed",
        year(2019),
        summary="混合图文；仅年份2019",
    ),
    _e(
        "e14",
        "桂花开在回信里",
        ["WJDS-P13"],
        "wenyan",
        "letter",
        day(2020, 10, 3),
        summary="秋·单人留言",
    ),
    _e(
        "e15",
        "秋天第一封回信",
        ["WJDS-P14"],
        "linqiu",
        "handwritten_note",
        day(2020, 10, 18),
        region=[("WJDS-P14", 1)],
        summary="多作者页3 r1",
    ),
    _e(
        "e16",
        "热豆浆与路灯",
        ["WJDS-P14"],
        "xiaohe",
        "handwritten_note",
        day(2020, 10, 18),
        region=[("WJDS-P14", 2)],
        summary="多作者页3 r2；私有待审草稿",
    ),
    _e(
        "e17",
        "薄外套与老歌",
        ["WJDS-P14"],
        "boyan",
        "handwritten_note",
        day(2020, 10, 18),
        region=[("WJDS-P14", 3)],
        summary="多作者页3 r3；保留为已审核未登记授权条目",
    ),
    _e(
        "e18",
        "写给冬天的长信",
        ["WJDS-P15", "WJDS-P16"],
        "zhiwei",
        "long_text",
        day(2020, 11, 7),
        summary="跨页3（WJDS-P15+16）",
    ),
    _e(
        "e19",
        "没有日期的便笺",
        ["WJDS-P17"],
        "shiguang",
        "handwritten_note",
        now(),
        summary="无日期/不详",
    ),
    _e(
        "e20",
        "只记得2022年的秋天",
        ["WJDS-P18"],
        "wenyan",
        "handwritten_note",
        year(2022),
        region=[("WJDS-P18", 1)],
        summary="多作者页4 r1；仅年份2022",
    ),
    _e(
        "e21",
        "窗台上的旧台灯",
        ["WJDS-P18"],
        "qiaomu",
        "drawing",
        year(2022),
        region=[("WJDS-P18", 2)],
        summary="多作者页4 r2；保留为已审核未登记授权条目",
    ),
    _e(
        "e22",
        "冬至的旧书页",
        ["WJDS-P19"],
        "guizhou",
        "handwritten_note",
        day(2023, 12, 2),
        summary="未获公开授权内容",
    ),
    _e(
        "e23",
        "十二月的手写明信片",
        ["WJDS-P20"],
        "linqiu",
        "handwritten_note",
        day(2023, 12, 21),
        summary="部分授权内容",
    ),
    _e(
        "e24",
        "雪落之前",
        ["WJDS-P21"],
        "zhixia",
        "handwritten_note",
        day(2024, 1, 6),
        region=[("WJDS-P21", 1)],
        summary="多作者页5 r1",
    ),
    _e(
        "e25",
        "雪夜借走的手套",
        ["WJDS-P21"],
        "tinglan",
        "handwritten_note",
        day(2024, 1, 6),
        region=[("WJDS-P21", 2)],
        summary="多作者页5 r2；之后撤回档案授权",
    ),
    _e(
        "e26",
        "未寄出的第八封信",
        ["WJDS-P22"],
        "匿名旅人（虚构）",
        "mixed",
        day(2024, 12, 31),
        summary="匿名留言/匿名原声；无关联账号",
    ),
    _e(
        "e27",
        "后记：让四季继续漂流",
        ["WJDS-P24"],
        "admin",
        "long_text",
        day(2026, 9, 23),
        summary="后记；完整 8 项档案授权示例",
    ),
]

# origin state:
# public: review+auth+public visibility -> public
# private_pending: generated but no origin moderation/auth, private
# scheduled: public scope but publish_at future
# unauthorized_private: archive auth has generate_origin but no public_display; private pending
# revoked: public then archive entry auth revoked -> anonymous hidden
# partial_public: archive auth is partially granted with public_display
# anonymous_public: generated with is_anonymous true
ORIGINS = [
    {"entry": "e01", "state": "public_full", "title": "写在最前面的话"},
    {"entry": "e02", "state": "public", "title": "惊蛰之后的第一封信"},
    {"entry": "e03", "state": "public", "title": "给阿远的长信"},
    {"entry": "e04", "state": "public", "title": "檐下春雨"},
    {"entry": "e05", "state": "public", "title": "路过雾屿的风"},
    {"entry": "e06", "state": "private_pending", "title": "春雨里的泥土香（待审草稿）"},
    {"entry": "e07", "state": "public", "title": "纸鸢飞过春天"},
    {"entry": "e08", "state": "public", "title": "梧桐树下的午后"},
    {"entry": "e09", "state": "public", "title": "夏夜的第一颗星"},
    {"entry": "e10", "state": "public", "title": "汽水杯底的话"},
    {"entry": "e11", "state": "scheduled", "title": "一扇没有关上的窗（预约）"},
    {"entry": "e12", "state": "public", "title": "寄往潮汐的信"},
    {"entry": "e13", "state": "public", "title": "玻璃瓶里的夏天"},
    {"entry": "e14", "state": "public", "title": "桂花开在回信里"},
    {"entry": "e15", "state": "public", "title": "秋天第一封回信"},
    {"entry": "e16", "state": "private_pending", "title": "热豆浆与路灯（待审草稿）"},
    {"entry": "e18", "state": "public", "title": "写给冬天的长信"},
    {"entry": "e19", "state": "public", "title": "没有日期的便笺"},
    {"entry": "e20", "state": "public", "title": "只记得2022年的秋天"},
    {
        "entry": "e22",
        "state": "unauthorized_private",
        "title": "冬至的旧书页（未获公开授权）",
    },
    {"entry": "e23", "state": "partial_public", "title": "十二月的手写明信片"},
    {"entry": "e24", "state": "public", "title": "雪落之前"},
    {"entry": "e25", "state": "revoked", "title": "雪夜借走的手套"},
    {"entry": "e26", "state": "anonymous_public", "title": "未寄出的第八封信"},
    {"entry": "e27", "state": "public_full", "title": "后记：让四季继续漂流"},
]

E = {}


def _echo(
    key,
    origin,
    author,
    body,
    *,
    parent=None,
    visibility="public",
    moderation="approved",
    capsule_days=None,
):
    E[key] = {
        "key": key,
        "origin": origin,
        "author": author,
        "body": body.strip(),
        "parent": parent,
        "visibility": visibility,
        "moderation": moderation,
        "capsule_days": capsule_days,
    }


# 4 组多层回声关系（根→回复→再回复，最深3层）。
_echo(
    "g1a",
    "e02",
    "xiaohe",
    "读完这封写给春天的信，我仿佛也闻到了雨后槐花的香气。谢谢你没有把想念藏起来。",
)
_echo(
    "g1b",
    "e02",
    "zhixia",
    "看见“等风暖一点”，我也想去看看那条浅溪。愿你的信有一天真的抵达。",
)
_echo(
    "g1c",
    "e02",
    "linqiu",
    "谢谢知夏。若有一日纸船真的靠岸，我会替你在船头写上一句平安。",
    parent="g1b",
)
_echo(
    "g1d",
    "e02",
    "zhixia",
    "那我就等那一天的到来。也愿你春天有花，冬天有灯。",
    parent="g1c",
)
_echo(
    "g1e",
    "e02",
    "wenyan",
    "春天会记得每一个认真写下名字的人。",
)
_echo(
    "g2a",
    "e03",
    "guizhou",
    "长信读到“秋千还在”，我忽然想起外婆家的旧院子。谢谢你替我把那阵风留住。",
)
_echo(
    "g2b",
    "e03",
    "wanqing",
    "第四页和第五页合起来才是一封完整的信。这样的读法，像慢慢拆开一个季节。",
    parent="g2a",
)
_echo(
    "g2c",
    "e03",
    "boyan",
    "如果信纸会一直等，那么想念也一定有自己的归途。",
    parent="g2b",
)
_echo(
    "g2d",
    "e03",
    "linqiu",
    "谢谢你们把我的信读完。原来没有寄出的字，也可以被陌生人好好接住。",
    parent="g2c",
)
_echo(
    "g2e", "e03", "tinglan", "喜欢那句“圆得不太像太阳”。有些笨拙的记得，比准确更珍贵。"
)
_echo("g3a", "e12", "tinglan", "潮水退去后留下的纹，大概就是海写给沙滩的回信。")
_echo(
    "g3b",
    "e12",
    "zhiwei",
    "“今晚窗外的海声，真的很像你的笑声。”这一句让我停下来听了很久。",
    parent="g3a",
)
_echo(
    "g3c",
    "e12",
    "xiaohe",
    "读完上页再翻下页，我也想把结尾留给海浪。谢谢知夏的夏天。",
    parent="g3b",
)
_echo(
    "g3d", "e12", "qiaomu", "我画不出潮汐，但可以画一艘很小的船，替它记住港口的方向。"
)
_echo(
    "g3e",
    "e12",
    "zhixia",
    "谢谢你们替我把信折成船。若它真的漂过月光，我会在岸上向你们挥手。",
    parent="g3d",
)
_echo(
    "g4a",
    "e26",
    "zhiwei",
    "亲爱的陌生人，我收到了。你没有署名，可我还是从字里听见了那盏灯。",
)
_echo(
    "g4b",
    "e26",
    "tinglan",
    "我也曾经对一封没有地址的信说过“我收到了”。原来回声真的会绕回来。",
    parent="g4a",
)
_echo(
    "g4c",
    "e26",
    "shiguang",
    "谢谢你写下雨后的那盏灯。愿每一个没有署名的人，都被温柔地读到。",
    parent="g4b",
)
_echo("g4d", "e26", "xiaohe", "我把这一段回声留给你，不留姓名也可以。")

# 额外回声：让其余公开原声也有真实互动（包含一条待审核、一条私有已审核回声）。
_echo("x1", "e01", "xiaohe", "谢谢整理者写下阅读说明。我会只留下虚构的回声。")
_echo("x2", "e04", "linqiu", "春雨落在檐下的声音，被这一页写得很近。")
_echo("x3", "e04", "zhixia", "谢谢林秋，我也喜欢雨后屋檐那一点点亮。", parent="x2")
_echo("x4", "e07", "zhiwei", "那只没有画眼睛的燕子，好像真的还在风里飞。")
_echo("x5", "e08", "wanqing", "梧桐树影、旧书摊和很长的蝉声，我都看见了。")
_echo("x6", "e08", "boyan", "谢谢你替我记住了那个下午。", parent="x5")
_echo("x7", "e09", "zhiwei", "抬头刚好看见一颗缓慢的星，这就是夏夜最好的回信。")
_echo(
    "x8",
    "e10",
    "xiaohe",
    "这杯汽水的气泡好像还没散，我先留下一个待审核的回声。",
    moderation="pending",
)
_echo("x9", "e14", "linqiu", "桂花的香气被这一页装进了小布袋里。")
_echo(
    "x10",
    "e15",
    "guizhou",
    "这是一条只有我自己能看到的私有已审核回声，留给旧院子的秋千。",
    visibility="private",
)
_echo("x11", "e18", "wanqing", "读完整封给冬天的长信，我开始期待第一场雪了。")
_echo("x12", "e19", "tinglan", "没有日期也没关系，有些下午本来就不该被钟表催着走。")
_echo("x13", "e23", "shiguang", "普通的、明亮的小事，原来就是一年里最值得留下的东西。")
_echo(
    "x14",
    "e23",
    "linqiu",
    "谢谢拾光读完这张明信片。愿你的冬天也有橘色的灯。",
    parent="x13",
)
_echo("x15", "e27", "xiaohe", "合上漂流本之前，我把回声留下：愿四季继续漂流。")
_echo("x16", "e27", "zhiwei", "愿每一封没有寄出的信，都被认真读到。", parent="x15")

# 5 条时间胶囊：当前模型的“时间胶囊”是未来公开的回声（非原声、非新功能）。
_echo(
    "cap1",
    "e03",
    "linqiu",
    "【未来回声·第1枚】等明年春天再打开：给阿远，也给读到这里的你。",
    capsule_days=3,
)
_echo(
    "cap2",
    "e08",
    "xiaohe",
    "【未来回声·第2枚】等蝉声再起，我想告诉自己，慢一点也没关系。",
    capsule_days=7,
)
_echo(
    "cap3",
    "e18",
    "xiaohe",
    "【未来回声·第3枚】等下雪的时候，请替我向冬天的门问好。",
    capsule_days=12,
)
_echo(
    "cap4",
    "e24",
    "zhixia",
    "【未来回声·第4枚】雪会停，灯会亮，我们会在春天再翻到这一页。",
    capsule_days=20,
)
_echo(
    "cap5",
    "e27",
    "shiguang",
    "【未来回声·第5枚】给下一个冬天：请继续相信一封没有寄出的信。",
    capsule_days=30,
)

ECHOES = list(E.values())


def apply_errors(text: str, pairs: list[tuple[str, str]]) -> str:
    for right, wrong in pairs:
        if text.count(right) != 1:
            raise AssertionError(f"用于模拟 OCR 错误的文字必须恰出现一次：{right!r}")
        text = text.replace(right, wrong, 1)
    return text


def clean_page_text(page: dict) -> str:
    return (
        page["heading"]
        + "\n\n"
        + "\n\n".join(region["text"] for region in page["regions"])
    )


def page_errors(page: dict) -> list[tuple[str, str]]:
    return [pair for region in page["regions"] for pair in region["errors"]]


def raw_page_text(page: dict) -> str:
    # 模拟 OCR 错误只植入正文分区，不改变派生的页眉标题；避免标题与正文中的同一词被重复计数。
    return (
        page["heading"]
        + "\n\n"
        + "\n\n".join(raw_region_text(region) for region in page["regions"])
    )


def raw_region_text(region: dict) -> str:
    return apply_errors(region["text"], region["errors"])


def all_ocr_errors() -> list[dict]:
    result = []
    for page in PAGES:
        for region in page["regions"]:
            for right, wrong in region["errors"]:
                result.append(
                    {
                        "page_id": page["id"],
                        "region": region["ordinal"]
                        if "ordinal" in region
                        else page["regions"].index(region) + 1,
                        "correct": right,
                        "simulated_ocr_wrong": wrong,
                    }
                )
    return result


def fixture_summary() -> dict:
    return {
        "title": BOOK_TITLE,
        "pages": len(PAGES),
        "regions": sum(len(p["regions"]) for p in PAGES),
        "entries": len(ENTRIES),
        "origins": len(ORIGINS),
        "echoes": len(ECHOES),
        "time_capsules": sum(1 for e in ECHOES if e["capsule_days"] is not None),
        "cross_page_entries": sum(1 for e in ENTRIES if len(e["pages"]) > 1),
        "multi_author_pages": [p["id"] for p in PAGES if len(p["regions"]) > 1],
        "ocr_errors": len(all_ocr_errors()),
        "page_types": {
            t: sum(1 for p in PAGES if p["page_type"] == t)
            for t in ("text", "mixed", "image", "blank")
        },
        "all_fictional": True,
    }
