"""明日方舟wiki插件：罗德岛「PRTS Night-Ops」2x 高清黑曜战术终端卡片 HTML 渲染器。

设计特色：
1. 鹰角工业风全出血黑曜战术基底 + 4K 去雾零模糊引擎 + 瑞士网格底线悬浮标 + 四角十字准星 + LED 分段进度条 + 分场景 6 动作高清 Q 版阿米娅贴纸与暖心动态页脚语录；
2. 零 backdrop-filter、零 filter:blur、零 drop-shadow、零外链资源，保证 Chromium 无头软件渲染极速落图且边缘刀锋清晰；
3. 按星级跳过必不存在的 1★~3★ 精二立绘/头像查询，按用途精确匹配最优 Retina 缩图宽度，
   同一图标/半身像通过 CSS class 去重复用，极大缩小 HTML 体积与渲染延迟。
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import html
from pathlib import Path
from typing import Any

from .prts import PRTSClient

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"

try:
    _CSS = (_ASSETS_DIR / "card.css").read_text(encoding="utf-8")
except (OSError, UnicodeError):
    _CSS = ""

_AMIYA_POSES = ("wink", "cheer", "sparkle", "oracle", "tactical", "farm")
_AMIYA_DATA_URIS: dict[str, str] = {}
for _pose in _AMIYA_POSES:
    for _ext, _mime in (("webp", "image/webp"), ("png", "image/png")):
        _fp = _ASSETS_DIR / f"amiya_{_pose}.{_ext}"
        if _fp.exists():
            try:
                _AMIYA_DATA_URIS[_pose] = f"data:{_mime};base64,{base64.b64encode(_fp.read_bytes()).decode('ascii')}"
                break
            except OSError:
                pass

THEME_VERSION = "night-ops-v9"
_ASSET_DIGEST = hashlib.md5(
    _CSS.encode("utf-8") + b"".join(f"{k}:{len(v)}".encode("ascii") for k, v in sorted(_AMIYA_DATA_URIS.items()))
).hexdigest()[:8]
CSS_HASH = _ASSET_DIGEST if _CSS else "empty"

# (主强调色 --ac, 柔和流光 --as, 高对比深色文字 --ac2) —— Night-Ops 稀有度战术色盘
_PALETTE: dict[int, tuple[str, str, str]] = {
    6: ("#DF7C26", "rgba(223,124,38,.15)", "#B2570D"),
    5: ("#C9901A", "rgba(201,144,26,.14)", "#966608"),
    4: ("#7C60DA", "rgba(124,96,218,.14)", "#5539B5"),
    3: ("#2788D1", "rgba(39,136,209,.14)", "#12619E"),
    2: ("#309B6D", "rgba(48,155,109,.14)", "#1B704B"),
    1: ("#4D7BA3", "rgba(77,123,163,.14)", "#2D567B"),
}

# ============================================================
# 全彩温润精致 Q 版阿米娅矢量小人徽章（暖棕长兔耳 × 蜜桃圆脸 × 青蓝大眼 × 藏蓝外套，零外链、淡淡一圈外发光）
# ============================================================

_AMIYA_COLOR_SVG = (
    "<svg class='hr-ico' data-amiya='color' viewBox='0 0 64 64' fill='none' stroke-linecap='round' stroke-linejoin='round' xmlns='http://www.w3.org/2000/svg'>"
    # 后层飘逸暖棕侧马尾
    "<path d='M44 37 C51 40 54.5 46 55.5 53 C51 53.5 47.5 50 45 45 Z' fill='#7A5A46' stroke='#2B1F1B' stroke-width='2'/>"
    # 罗德岛藏蓝小外套 + 针织白内搭 + 青蓝翻领
    "<path d='M23 48 C21 53 20.5 57.5 22 59 L42 59 C43.5 57.5 43 53 41 48 Z' fill='#232D3F' stroke='#2B1F1B' stroke-width='2'/>"
    "<path d='M27.5 49.5 L28.5 59 L35.5 59 L36.5 49.5 Z' fill='#ECE5D8'/>"
    "<path d='M25 48.5 L28.5 55.5 M39 48.5 L35.5 55.5' stroke='#35C6EA' stroke-width='2.3'/>"
    "<path d='M26.5 48.8 Q32 51.8 37.5 48.8' fill='#4B5580' stroke='#2B1F1B' stroke-width='1.5'/>"
    # 标志性不对称暖棕长兔耳 + 柔粉内耳
    "<path d='M23.5 23 C19.5 13 21 5 25.8 4.4 C30.4 4 31.8 12.5 30 22 Z' fill='#7E5D48' stroke='#2B1F1B' stroke-width='2.1'/>"
    "<path d='M24.8 20 C23.2 14.5 23.8 9.2 26 8.4 C27.8 8 28.4 13.5 27.6 19.5 L26.2 17.8 Z' fill='#C89E8E'/>"
    "<path d='M36 22 C39.5 11.5 47 5.5 52 8.2 C55.4 10.2 50.8 18.8 42.2 25 Z' fill='#7E5D48' stroke='#2B1F1B' stroke-width='2.1'/>"
    "<path d='M39.5 21.5 C42 15.5 46.5 11.2 49 12 C50.5 12.8 47.8 17.5 42.5 22 L42.2 19.8 Z' fill='#C89E8E'/>"
    # 暖棕蓬松后发轮廓
    "<path d='M18.2 35 C17.2 24 23.5 19.2 32.2 19.2 C41 19.2 47.4 24.5 46.4 35 C47.2 40.5 45.8 45.2 43 47.5 C41 45.5 40 42 40.2 38 L24 38 C24.2 42 23.2 45.5 21.2 47.5 C18.5 45.2 17.4 40.5 18.2 35 Z' fill='#7E5D48' stroke='#2B1F1B' stroke-width='2.1'/>"
    # 软糯蜜桃圆脸蛋
    "<path d='M21 34.5 C21 43.8 25.6 48.2 32.2 48.2 C38.8 48.2 43.4 43.8 43.4 34.5 C43.4 29 38.8 26.5 32.2 26.5 C25.6 26.5 21 29 21 34.5 Z' fill='#FBE5D6' stroke='#2B1F1B' stroke-width='1.9'/>"
    # 前层蓬松中分斜刘海 + 额前青蓝水滴高光
    "<path d='M18.6 34 C18.4 24 23.8 19.2 32.2 19.2 C40.6 19.2 46.2 24 46 34 C44 33 42.5 31.2 40.5 29.2 L38 33.4 L35.2 27.6 L31.2 33.8 L27.8 27.8 C25.6 30.2 22.8 32.5 18.6 34 Z' fill='#7E5D48' stroke='#2B1F1B' stroke-width='2'/>"
    "<ellipse cx='26.8' cy='24.2' rx='3.4' ry='1.7' transform='rotate(-16 26.8 24.2)' fill='#5CD6EC'/>"
    "<circle cx='31.6' cy='23.3' r='1.05' fill='#5CD6EC'/>"
    # 澄澈青蓝大圆眼 + 亮白星光点 + 柔粉腮红 + 开心甜笑小嘴
    "<ellipse cx='26.8' cy='38.6' rx='2.8' ry='3.4' fill='#1E4B6E' stroke='#2B1F1B' stroke-width='1.2'/>"
    "<ellipse cx='26.8' cy='39.4' rx='2.2' ry='2.1' fill='#46C8EC'/>"
    "<circle cx='25.9' cy='37.3' r='1.15' fill='#FFFFFF'/>"
    "<ellipse cx='37.8' cy='38.6' rx='2.8' ry='3.4' fill='#1E4B6E' stroke='#2B1F1B' stroke-width='1.2'/>"
    "<ellipse cx='37.8' cy='39.4' rx='2.2' ry='2.1' fill='#46C8EC'/>"
    "<circle cx='36.9' cy='37.3' r='1.15' fill='#FFFFFF'/>"
    "<ellipse cx='22.8' cy='42.2' rx='1.8' ry='1.0' fill='#F59BA8' opacity='.65'/>"
    "<ellipse cx='41.6' cy='42.2' rx='1.8' ry='1.0' fill='#F59BA8' opacity='.65'/>"
    "<path d='M30.4 43.2 Q32.2 46.2 34.0 43.2 Z' fill='#E8838E' stroke='#2B1F1B' stroke-width='1.2'/>"
    # 左侧高举元气小右拳（外深描边 + 内藏蓝袖子 + 青蓝袖环 + 暖肤小拳头，圆润饱满无中缝）
    "<path d='M22.5 52 C17 50.5 14 46 14 40.5' stroke='#2B1F1B' stroke-width='7.6'/>"
    "<path d='M22.5 52 C17 50.5 14 46 14 40.5' stroke='#232D3F' stroke-width='4.2'/>"
    "<path d='M12 41.2 L16.2 41.2' stroke='#35C6EA' stroke-width='1.9'/>"
    "<circle cx='14' cy='37.2' r='3.6' fill='#FBE5D6' stroke='#2B1F1B' stroke-width='2'/>"
    # 克制的暖琥珀小元气短线
    "<path d='M6.5 28 L10 30 M5.8 34 L9 34.4' stroke='#F2B352' stroke-width='2' opacity='.9'/>"
    "</svg>"
)

# ============================================================
# 分场景动态阿米娅可爱页脚语录池（按「场景 + 对象 + 北京时间日期」自然轮换，既丰富不死板又保持同日缓存命中）
# ============================================================

_AMIYA_FOOTER_QUOTES: dict[str, tuple[str, ...]] = {
    "help": (
        "博士今天也要理智在线哦~",
        "博士，有什么想查的都可以交给阿米娅哦~",
        "罗德岛终端随时待命，博士随时叫我就好~",
        "别太累啦博士，查资料的事交给我吧~",
        "阿米娅已经把指令手册整理好啦，博士请看~",
    ),
    "operator": (
        "博士今天也要理智在线哦~",
        "每一位干员都是罗德岛珍贵的伙伴呢，博士~",
        "这份干员档案阿米娅已经仔细核对过啦~",
        "博士，要和大家一起迎接接下来的挑战哦~",
        "有这样可靠的伙伴在身边，阿米娅很安心呢~",
        "博士，工作之余也要常和干员们聊聊天哦~",
    ),
    "farm": (
        "理智有限，阿米娅陪博士刷最高效的本哦~",
        "博士，理智快溢出啦，快挑一关去刷材料吧~",
        "精二和专三的路虽然漫长，阿米娅会一直陪着博士的~",
        "合成材料时别忘了放副产物加成干员哦，博士~",
        "每一份理智都要精打细算呢，博士加油哦~",
        "今天的养成规划也很清晰呢，博士真厉害~",
    ),
    "recruit": (
        "博士，高资一定就在下一次刷新里哦~",
        "小车记得拉 3:50，阿米娅帮博士盯着时间呢~",
        "愿罗德岛的招募通道今天也能闪耀金光哦，博士~",
        "博士别着急，好词条总会敲响罗德岛大门的~",
        "祝博士公招顺顺利利，把心仪的干员接回家~",
    ),
    "enemy": (
        "前方高危目标接近，博士，请一定要小心指挥哦！",
        "知己知彼才能百战不殆，阿米娅会守在博士身边的！",
        "就算强敌在前，只要跟着博士的指挥就一定能赢！",
        "阿米娅已经把敌方弱点整理好啦，博士请过目~",
        "博士别紧张，罗德岛的大家都会为你开辟道路的！",
    ),
    "events": (
        "新活动开启啦，博士记得合理安排理智和任务哦~",
        "快截止的活动和寻访别错过啦，阿米娅帮你记着呢~",
        "祝博士活动首通顺利、搬空商店轻轻松松哦~",
        "博士，有空也一起去看看当期的新故事吧~",
        "罗德岛的每一天都很充实呢，博士今天也要加油哦~",
    ),
    "fortune": (
        "今天也要元气满满哦，博士~",
        "不管签文如何，阿米娅都会把好运分给博士的~",
        "博士，今天也要按时吃饭、好好休息哦~",
        "只要博士在罗德岛，今天就是最好的一天呢~",
        "愿今天的罗德岛也有好心情和好手气陪伴博士~",
    ),
    "gacha": (
        "祝博士实战十连双黄、一发入魂哦~",
        "拉链拉开一定冒金光！阿米娅在旁边替博士祈祷~",
        "哇，快把这波欧气存进实战卡池里吧，博士~",
        "别灰心别灰心，模拟把非气用光，实战就能出金啦~",
        "博士，阿米娅偷偷帮你把保底运气加满啦~",
    ),
    "compare": (
        "两位干员各有所长呢，博士可以根据关卡灵活编队哦~",
        "数据对比整理完毕！博士心里的最佳人选是谁呢~",
        "不同战场有不同的解法，博士的战术眼光最厉害啦~",
        "如果难选的话……不如两位都一起带上吧，博士~",
        "阿米娅把面板和机制并排好啦，方便博士排兵布阵哦~",
    ),
}


def _ami_svg(pose: str = "cheer") -> str:
    p = pose if pose in _AMIYA_POSES else "cheer"
    uri = _AMIYA_DATA_URIS.get(p) or _AMIYA_DATA_URIS.get("cheer") or _AMIYA_DATA_URIS.get("wink") or ""
    if uri:
        return f"<img class='hr-ico' data-amiya='color' data-pose='{p}' src='{uri}' alt=''/>"
    return _AMIYA_COLOR_SVG


def _ami_footer(scene: str, seed: str = "", *, prefix: str = "AMIYA") -> str:
    """按场景与轮换种子挑一句贴合阿米娅人设的可爱页脚叮嘱。"""
    pool = _AMIYA_FOOTER_QUOTES.get(scene) or _AMIYA_FOOTER_QUOTES["operator"]
    if not seed:
        quote = pool[0]
    else:
        tz_cn = datetime.timezone(datetime.timedelta(hours=8))
        day = datetime.datetime.now(tz_cn).strftime("%Y-%m-%d")
        digest = hashlib.sha256(f"{scene}:{seed}:{day}".encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % len(pool)
        quote = pool[idx]
    return f"{prefix} · {quote} ✦" if prefix else f"{quote} ✦"


# 页脚源石晶核微芒小矢量（深曜底栏上亮金 × 冰蓝发光）
_ORIGINIUM_SPARK_SVG = (
    "<svg width='13' height='13' viewBox='0 0 16 16' fill='none' xmlns='http://www.w3.org/2000/svg'>"
    "<polygon points='8,1.2 14.2,8 8,14.8 1.8,8' fill='rgba(255,201,120,.22)' stroke='#ffc978' stroke-width='1.4'/>"
    "<polygon points='8,4.6 11,8 8,11.4 5,8' fill='#74c6ff'/>"
    "</svg>"
)

# 按材料名推断游戏内稀有度底条色（T5金 / T4紫 / T3蓝 / T2绿 / T1浅钢 / 特殊）
_MAT_T5 = ("D32钢", "双极纳米片", "聚合剂", "晶体电子单元", "烧结核凝晶", "重相位对映体", "模组数据块", "数据增补仪")
_MAT_T4 = (
    "提纯源岩", "糖聚块", "聚酸酯块", "异铁块", "酮阵列", "改量装置", "三水锰矿", "白马醇",
    "五水研磨石", "RMA70-24", "聚合凝胶", "炽合金块", "晶体电路", "精炼溶剂", "切削原液",
    "转质盐聚块", "固化纤维板", "环烃预制体", "手性屈光体", "液化醚吸聚体", "聚能动力单元",
    "双芯片", "技巧概要·卷3", "数据增补条",
)
_MAT_T3 = (
    "固源岩组", "糖组", "聚酸酯组", "异铁组", "酮凝集组", "全新装置", "轻锰矿", "扭转醇",
    "研磨石", "RMA70-12", "凝胶", "炽合金", "晶体元件", "半自然溶剂", "化合切削液",
    "转质盐组", "褐素纤维", "环烃聚质", "类凝结核", "液化高能气体", "电极单元",
    "芯片组", "芯片助剂", "技巧概要·卷2", "龙门币",
)
_MAT_T2 = ("固源岩", "糖", "聚酸酯", "异铁", "酮凝集", "装置", "芯片", "技巧概要·卷1")


def _mat_tier_color(name: str) -> str:
    n = str(name or "")
    if any(k in n for k in _MAT_T5):
        return "#F07C1E"
    if any(k in n for k in _MAT_T4):
        return "#8660E8"
    if any(k in n for k in _MAT_T3):
        return "#1D8FE1"
    if any(k in n for k in _MAT_T2):
        return "#2EA66B"
    return "#7D96B2"


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _stars(op: dict[str, Any]) -> int:
    return max(1, min(6, int(op.get("stars") or 6)))


def _av_candidates(op: dict[str, Any]) -> list[str]:
    """1★~3★ 干员无精二头像，直接跳过必 404 的 _2.png 查询提速。"""
    name = op["name"]
    if _stars(op) <= 3:
        return [f"头像_{name}.png"]
    return [f"头像_{name}_2.png", f"头像_{name}.png"]


def _pt_candidates(op: dict[str, Any]) -> list[str]:
    name = op["name"]
    if _stars(op) <= 3:
        return [f"半身像_{name}_1.png"]
    return [f"半身像_{name}_2.png", f"半身像_{name}_1.png"]


def _doc(
    title: str,
    body: str,
    accent: str,
    soft: str,
    width: int,
    extra_css: str = "",
    *,
    accent_deep: str = "",
    footer_left: str = "DATA: PRTS WIKI (CC BY-NC-SA 4.0)",
    footer_right: str = "AMIYA · 博士今天也要理智在线哦~ ✦",
) -> str:
    if not _CSS.strip():
        raise RuntimeError("卡片样式表未加载")
    ac2 = accent_deep or accent
    return (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'/>"
        f"<title>{_esc(title)}</title><style>{_CSS}{extra_css}</style></head><body>"
        f"<div class='card' style='--ac:{accent};--ac2:{ac2};--as:{soft};width:{width}px'>"
        f"<div class='cr-tl'></div>{body}"
        f"<div class='ft'><span class='ft-l'>{_ORIGINIUM_SPARK_SVG}{_esc(footer_left)}</span>"
        f"<span class='ft-r'>{_esc(footer_right)}</span></div></div></body></html>"
    )


class _Icons:
    """把图标 Data URI 收敛为 CSS class：同一图标无论出现多少次，只内嵌一份。"""

    def __init__(self, uris: dict[str, str]) -> None:
        self.uris = uris
        self._cls: dict[str, str] = {}
        self._rules: list[str] = []

    def cls(self, name: str) -> str:
        uri = self.uris.get(f"道具_带框_{name}.png") or self.uris.get(f"道具_{name}.png") or ""
        if not uri:
            return ""
        c = self._cls.get(uri)
        if c is None:
            c = f"m{len(self._cls)}"
            self._cls[uri] = c
            self._rules.append(f".{c}{{background-image:url({uri})}}")
        return c

    @property
    def css(self) -> str:
        return "".join(self._rules)


def _mats(items: list[tuple[str, str]], icons: _Icons) -> str:
    cells = []
    for name, cnt in items:
        c = icons.cls(name)
        mc_b = _mat_tier_color(name)
        cnt_disp = str(cnt).replace("万", "w")
        face = f"<i class='{c}'></i>" if c else f"<b>{_esc(name[:4])}</b>"
        cells.append(
            f"<div class='mi'><div class='ib' style='--mc-b:{mc_b}'>{face}<span class='mc'>×{_esc(cnt_disp)}</span></div>"
            f"<div class='mn'>{_esc(name)}</div></div>"
        )
    return f"<div class='mg'>{''.join(cells)}</div>"


def _rows(stages: list[dict[str, Any]], icons: _Icons) -> str:
    return "".join(
        f"<div class='sr'><div class='sl'>{_esc(s['stage'])}</div>{_mats(s['items'], icons)}</div>"
        for s in stages
    )


def _sec(idx: str, title: str, hint: str, inner: str) -> str:
    return (
        f"<div class='sc'><div class='st'><i>{_esc(idx)}</i><b>{_esc(title)}</b>"
        f"<s>{_esc(hint)}</s></div>{inner}</div>"
    )


def _hr_badge(tag: str, label: str, *, pose: str = "cheer") -> str:
    return (
        f"<div class='hr'><div class='hr-top'>{_ami_svg(pose)}<b>{_esc(tag)}</b></div>"
        f"<span>{_esc(label)}</span></div>"
    )


def _hdr(op: dict[str, Any], label: str, av_uri: str, *, pose: str = "cheer") -> str:
    av = f"<img src='{av_uri}'/>" if av_uri else f"<i>{_esc(op['name'][:1])}</i>"
    tags = []
    if op.get("profession"):
        sub = op.get("sub_profession") or ""
        tags.append(f"<span class='t a'>{_esc(op['profession'])}{f' · {_esc(sub)}' if sub else ''}</span>")
    if op.get("position"):
        tags.append(f"<span class='t'>{_esc(op['position'])}</span>")
    if op.get("org"):
        tags.append(f"<span class='t b'>{_esc(op['org'])}</span>")
    wm = _esc(str(op.get("en_name") or "PRTS").upper())
    return (
        f"<div class='hd' data-w='{wm}'><div class='av'>{av}</div>"
        f"<div class='hm'><div class='nm'><span class='on'>{_esc(op['name'])}</span>"
        f"<span class='en'>{_esc(op.get('en_name'))}</span></div>"
        f"<div class='rs'>{'★' * _stars(op)}</div><div class='tg'>{''.join(tags)}</div></div>"
        f"{_hr_badge('PRTS // TERMINAL', label, pose=pose)}</div><div class='hz'></div>"
    )


def _files(stage_lists: list[list[dict[str, Any]]]) -> list[str]:
    names = [f"道具_带框_{m}.png" for stages in stage_lists for st in stages for m, _ in st.get("items", [])]
    return list(dict.fromkeys(names))


async def build_operator_card_html(
    prts: PRTSClient,
    op: dict[str, Any],
    *,
    section: str = "materials",
    detail: str = "",
) -> tuple[str, int, int, bool]:
    """返回 HTML、宽度、预估高度，以及本次渲染是否可缓存。"""
    ac, soft, ac2 = _PALETTE.get(_stars(op), _PALETTE[6])
    name = op["name"]
    sec = (section or "materials").strip().lower()
    focus = (detail or "").strip().lower()
    av = _av_candidates(op)
    need = list(av)
    width = 680
    is_mod = sec in ("modules", "module", "模组")
    is_mat = sec in ("materials", "material", "材料", "升级材料", "专精材料")

    if is_mod or is_mat:
        elite, skill_base, groups, mods = [], [], [], []
        label = "专属模组档案"
        if is_mod:
            mods = op.get("modules") or []
            # 支持单独筛选某套模组（如 1模 / 2模 / X模 / Y模 / Δ模）
            if focus:
                pick_m = []
                for idx_m, m in enumerate(mods, 1):
                    mt = str(m.get("type") or "").lower()
                    mn = str(m.get("name") or "").lower()
                    if (
                        f"{idx_m}模" in focus
                        or f"模组{idx_m}" in focus
                        or (mt and any(tk in focus and tk in mt for tk in ("x", "y", "δ", "α", "d")))
                        or (mn and focus in mn)
                    ):
                        pick_m.append(m)
                if pick_m:
                    mods = pick_m
        else:
            fc = focus.replace("精一", "").replace("精二", "").replace("精1", "").replace("精2", "")
            e_kw = any(k in focus for k in ("精", "elite"))
            b_kw = any(k in focus for k in ("7级", "七级", "基础", "技能7"))
            s_kw = any(k in fc for k in ("技", "专", "skill", "1", "2", "3", "一", "二", "三")) and not b_kw
            m_kw = any(k in focus for k in ("模组", "mod"))
            every = not (e_kw or b_kw or s_kw or m_kw) or "全" in focus
            if every or e_kw:
                elite = op.get("elite_mats") or []
                only_e1 = ("精一" in focus or "精1" in focus) and not ("精二" in focus or "精2" in focus)
                only_e2 = ("精二" in focus or "精2" in focus) and not ("精一" in focus or "精1" in focus)
                if only_e1 and not only_e2:
                    elite = [s for s in elite if s.get("stage") == "精1"]
                elif only_e2 and not only_e1:
                    elite = [s for s in elite if s.get("stage") == "精2"]
            if every or b_kw:
                skill_base = op.get("skill_base_mats") or []
            if every or s_kw:
                pick = [n for cn, n in (("一", 1), ("二", 2), ("三", 3)) if cn in fc or str(n) in fc]
                groups = [g for g in (op.get("skill_mastery_mats") or []) if not pick or g["index"] in pick]
            if every or m_kw:
                mods = op.get("modules") or []
            label = f"材料清单 · {detail}" if detail.strip() else "养成升级材料"

        need += _files([elite, skill_base, *[g.get("stages", []) for g in groups], *[m.get("stages", []) for m in mods]])
        # 120px 对应 2x Retina 60px 道具图标，体积比 160px 降约 40%，渲染明显提速
        uris, complete = await prts.fetch_file_data_uris(need, thumb_width=120)
        icons = _Icons(uris)
        av_uri = next((uris.get(x) for x in av if uris.get(x)), "")
        parts: list[str] = []
        if elite:
            parts.append(_sec(f"{len(parts) + 1:02d}", "精英化消耗", "ELITE PROMOTION", _rows(elite, icons)))
        if skill_base:
            parts.append(_sec(f"{len(parts) + 1:02d}", "技能通用升级 · Lv.2 至 Lv.7", "SKILL BASE", _rows(skill_base, icons)))
        for g in groups:
            gi, gn = g["index"], g["name"]
            parts.append(_sec(f"{len(parts) + 1:02d}", f"{gi}技能 · {gn}", "MASTERY I ~ III", _rows(g.get("stages", []), icons)))
        for i, m in enumerate(mods, 1):
            rows = _rows(m.get("stages", []), icons)
            if is_mod:
                kv = []
                if m.get("stats"):
                    kv.append(
                        "<div class='tg' style='margin:0 0 9px'>"
                        + "".join(f"<span class='t a'>{_esc(s)}</span>" for s in m["stats"])
                        + "</div>"
                    )
                for key, lbl in (("trait", "Lv.1 特性"), ("talent2", "Lv.2 天赋"), ("talent3", "Lv.3 天赋")):
                    if m.get(key):
                        kv.append(f"<div class='kv'><span class='kt'>{lbl}</span>{_esc(m[key])}</div>")
                if m.get("tasks"):
                    kv.append(f"<div class='kv'><span class='kt b'>解锁任务</span>{_esc('；'.join(m['tasks']))}</div>")
                rows = "".join(kv) + rows
            elif not m.get("stages"):
                continue
            mt = " [" + m["type"] + "]" if m.get("type") else ""
            head = f"模组 {i} · " if is_mod else "专属模组 · "
            parts.append(_sec(f"{len(parts) + 1:02d}", head + m["name"] + mt, "MODULE Lv.1 ~ Lv.3", rows))
        if not parts:
            parts.append(
                _sec(
                    "--",
                    "养成材料",
                    "NO DATA",
                    "<div class='em'>" + ("该干员暂未实装专属模组。" if is_mod else "未匹配到对应阶段的养成材料数据。") + "</div>",
                )
            )
        rc = (
            len(elite)
            + len(skill_base)
            + sum(len(g.get("stages", [])) for g in groups)
            + sum(len(m.get("stages", [])) for m in mods)
        )
        est = 280 + max(1, rc) * 108 + (len(mods) * 165 if is_mod else 0)
        pose = "cheer" if is_mod else "farm"
        f_scene = "operator" if is_mod else "farm"
        body = _hdr(op, label, av_uri, pose=pose) + "<div class='bd'>" + "".join(parts) + "</div>"
        return (
            _doc(
                f"{name} 模组" if is_mod else f"{name} 材料",
                body,
                ac,
                soft,
                width,
                icons.css,
                accent_deep=ac2,
                footer_right=_ami_footer(f_scene, f"{name}:{sec}:{label}"),
            ),
            width,
            est,
            complete,
        )

    is_skills_only = sec in ("skills", "skill", "技能")
    st = op.get("stats") or {}

    def _build_skill_cards() -> list[str]:
        picked_skills = list(op.get("skills") or [])
        if is_skills_only and focus:
            want_idx = [n for cn, n in (("一", 1), ("二", 2), ("三", 3)) if cn in focus or str(n) in focus]
            filtered = [
                sk for sk in picked_skills
                if (want_idx and sk.get("index") in want_idx)
                or (focus and focus in str(sk.get("name") or "").lower())
            ]
            if filtered:
                picked_skills = filtered
        out: list[str] = []
        for sk in picked_skills:
            sp_init = f"初 {sk['init_sp']}" if sk.get("init_sp") not in (None, "", "-") else ""
            sp_cost = f"消 {sk['cost_sp']}" if sk.get("cost_sp") else ""
            du = f"持 {sk['duration']}" if sk.get("duration") else ""
            pl = "".join(
                f"<span class='p {c}'>{_esc(v)}</span>"
                for c, v in (
                    ("g", sk.get("level")),
                    ("", sk.get("recovery")),
                    ("", sk.get("trigger")),
                    ("s", sp_init),
                    ("s", sp_cost),
                    ("s", du),
                )
                if v
            )
            out.append(
                f"<div class='sk'><div class='sh'><span class='sn'>{_esc(sk.get('index'))}. {_esc(sk.get('name'))}</span>"
                f"<div class='sp'>{pl}</div></div><div class='sd'>{_esc(sk.get('desc'))}</div></div>"
            )
        return out

    # 专三技能专卡：采用紧凑高信息密度的技能聚焦布局（不再和总览卡一模一样，且省去半身像拉取更快！）
    if is_skills_only:
        uris, complete = await prts.fetch_file_data_uris(av, thumb_width=140)
        av_uri = next((uris.get(x) for x in av if uris.get(x)), "")
        stat_strip = "".join(
            f"<span class='t'>{k} <b>{_esc(st.get(f, '-'))}</b></span>"
            for k, f in (("生命", "hp"), ("攻击", "atk"), ("防御", "def"), ("法抗", "res"), ("费用", "cost"), ("攻速", "speed"))
            if st.get(f)
        )
        strip_html = f"<div class='sk-banner'><span class='kt b'>满级面板</span>{stat_strip}</div>" if stat_strip else ""
        cards = _build_skill_cards()
        sk_sec = _sec("01", "技能机制详卡 · 满级专三", "SKILLS FOCUS", "".join(cards) if cards else "<div class='em'>该干员暂无主动技能数据。</div>")
        talents = "".join(
            f"<div class='kv'><span class='kt'>{_esc(t['name'])}</span>{_esc(t['effect'])}</div>"
            for t in (op.get("talents") or [])
        )
        tl_sec = _sec("02", "联动特性与天赋", "TRAIT & TALENTS", f"<div class='kv'><span class='kt b'>特性</span>{_esc(op.get('trait'))}</div>{talents}")
        body = _hdr(op, "专三技能详卡", av_uri, pose="cheer") + "<div class='bd'>" + strip_html + sk_sec + tl_sec + "</div>"
        return (
            _doc(
                f"{name} 技能详卡",
                body,
                ac,
                soft,
                width,
                accent_deep=ac2,
                footer_right=_ami_footer("operator", f"{name}:skills:{focus}"),
            ),
            width,
            400 + len(cards) * 125,
            complete,
        )

    # 干员总览卡：黑曜战术半身像舞台 + 白值 + 特性天赋 + 核心技能
    pt = _pt_candidates(op)
    need += pt
    uris, complete = await prts.fetch_file_data_uris(need, thumb_width=240)
    av_uri = next((uris.get(x) for x in av if uris.get(x)), "")
    pt_uri = next((uris.get(x) for x in pt if uris.get(x)), "")
    boxes = "".join(
        f"<div class='sb'><i>{k}</i><b>{_esc(st.get(f, '-'))}</b></div>"
        for k, f in (("生命上限", "hp"), ("攻击", "atk"), ("防御", "def"), ("法术抗性", "res"))
    )
    pills = "".join(
        f"<span class='t'>{k} {_esc(st.get(f))}</span>"
        for k, f in (("费用", "cost"), ("阻挡", "block"), ("攻速", "speed"), ("再部署", "redeploy"))
        if st.get(f)
    )
    talents = "".join(
        f"<div class='kv'><span class='kt'>{_esc(t['name'])}</span>{_esc(t['effect'])}</div>"
        for t in (op.get("talents") or [])
    )
    traits = _sec(
        "01",
        "特性与满级天赋",
        "TRAIT & TALENTS",
        f"<div class='kv'><span class='kt b'>特性</span>{_esc(op.get('trait'))}</div>{talents}",
    )
    portrait = f"<div class='pt'><img src='{pt_uri}'/></div>" if pt_uri else ""
    top = (
        f"<div class='ov'>{portrait}"
        f"<div class='or'><div class='sg'>{boxes}</div><div class='tg' style='margin:0'>{pills}</div>{traits}</div></div>"
    )
    cards = _build_skill_cards()
    skills = _sec("02", "核心技能 · 满级专三", "SKILLS", "".join(cards)) if cards else ""
    body = _hdr(op, "干员战术档案", av_uri, pose="cheer") + "<div class='bd'>" + top + skills + "</div>"
    return (
        _doc(
            f"{name} 档案",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("operator", f"{name}:overview"),
        ),
        width,
        500 + len(cards) * 120,
        complete,
    )


def build_help_card_html() -> tuple[str, int, int]:
    """构建 Night-Ops 黑曜战术风格帮助手册 HTML，返回 (html, width, est_height)。"""
    ac, soft, ac2 = "#F07C1E", "rgba(240,124,30,.16)", "#C25608"
    width = 740

    def hero(num: str, title: str, color: str, cmd: str, arg: str, desc_html: str, ex: str) -> str:
        arg_html = f"<u>{_esc(arg)}</u>" if arg else ""
        return (
            f"<div class='hf' style='--fc:{color}'>"
            f"<div class='hf-t'><b>{_esc(title)}</b><i>{num}</i></div>"
            f"<div class='hc'>{_esc(cmd)}{arg_html}</div>"
            f"<div class='hf-d'>{desc_html}</div>"
            f"<div class='hf-e'>{_esc(ex)}</div>"
            f"</div>"
        )

    heroes = "<div class='h3'>" + "".join((
        hero(
            "01", "干员与技能模组", "#F07C1E",
            "/方舟", "干员 [板块]",
            "支持 <b>总览 · 技能 · 模组 · 材料 · 档案</b> 与黑话外号，秒出高清卡片。",
            "▸ /方舟 ew 模组",
        ),
        hero(
            "02", "刷材效率推荐", "#1D8FE1",
            "/方舟 刷取", "材料名",
            "融合 <b>企鹅物流 × 明日方舟一图流</b>，实时算效率、活动 UP 与合成配方。",
            "▸ /方舟 刷取 固源岩组",
        ),
        hero(
            "03", "公招保底识图", "#7E5CE6",
            "/公招", "词条 或 附图",
            "自动算 <b>6★/5★/1★小车/4★</b> 保底，支持带图、回复或先发图识词。",
            "▸ /公招 资深 控场",
        ),
    )) + "</div>"

    def section_box(title: str, tag: str, rows_data: list[tuple[str, str, str]]) -> str:
        rows = "".join(
            f"<div class='hl'><span class='hl-c'>{_esc(cmd)}"
            f"{f'<u>{_esc(arg)}</u>' if arg else ''}</span>"
            f"<span class='hl-d'>{_esc(desc)}</span></div>"
            for cmd, arg, desc in rows_data
        )
        return f"<div class='hb'><div class='hh'><span>{_esc(title)}</span><s>{tag}</s></div>{rows}</div>"

    boxes = "<div class='hg'>" + "".join((
        section_box("情报 · 图鉴 · 对比", "ARCHIVE", [
            ("/方舟 敌人", "名称 [满级]", "BOSS 数值、天赋、抗性与技能"),
            ("/方舟 对比", "干员A 干员B", "双栏面板进度条与技能模组对比"),
            ("/方舟 总计", "干员 [范围]", "精二 / 专一至专三 / 模组总账"),
            ("/立绘", "干员 [版本]", "高清精二 · 初始 · 皮肤 · 列表"),
            ("/方舟 卡池", "· 活动", "当期寻访与活动进度海报图"),
            ("/方舟 语音", "干员 [词]", "干员中文台词彩蛋（仅文字）"),
        ]),
        section_box("趣味互动 · 终端管理", "LOUNGE & SYS", [
            ("/方舟 运势", "", "罗德岛每日战术运势签与宜忌"),
            ("/方舟 十连", "[卡池]", "真实 50 抽软保底模拟十连寻访"),
            ("/方舟 水位", "", "查看个人模拟寻访水位与欧非统计"),
            ("/方舟 别名", "[增删]", "查看或热增删黑话（增删限管理）"),
            ("/方舟 缓存", "· 清理缓存", "查看或清空缓存（清理限管理）"),
            ("/方舟帮助", "", "随时呼出本罗德岛终端手册"),
        ]),
    )) + "</div>"

    hdr = (
        "<div class='hd' data-w='RHODES'><div class='hm'><div class='nm'>"
        "<span class='on'>明日方舟wiki · 指令手册</span></div>"
        "<div class='en' style='margin-top:4px'>Rhodes Island Night-Ops Terminal // PRTS Wiki Suite</div>"
        "<div class='tg'>"
        "<span class='t a'>PRTS Wiki</span>"
        "<span class='t b'>企鹅物流</span>"
        "<span class='t b'>明日方舟一图流</span>"
        "<span class='t ok'>黑话自感知 · 2x 极速出图</span>"
        "</div></div>"
        f"{_hr_badge('PRTS // TERMINAL', 'COMMAND MANUAL', pose='wink')}</div><div class='hz'></div>"
    )
    tip = (
        "<div class='tp'>"
        "<span class='tp-b'>日常直聊免指令</span>"
        "<div class='tp-q'>"
        "<span>ew 模组开哪个</span>"
        "<span>固源岩组在哪刷</span>"
        "<span>玛恩纳和银灰对比</span>"
        "<span>今天抽卡运势</span>"
        "</div>"
        "<div class='tp-s'>群聊自然提及即可自动响应 · 简写指令 /prts、/ark、/ak图 · 零打扰免配置</div>"
        "</div>"
    )
    body = hdr + "<div class='bd'>" + heroes + boxes + tip + "</div>"
    return (
        _doc(
            "明日方舟wiki插件 帮助",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_left="DATA: PRTS WIKI (CC BY-NC-SA 4.0) × PENGUIN STATS × ARK YITULIU",
            footer_right=_ami_footer("help", ""),
        ),
        width,
        730,
    )


async def build_recruit_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格公开招募卡片 HTML（112px 半身像 + CSS class 去重复用）。"""
    norm_tags: list[str] = list(data.get("tags") or [])
    combos: list[dict[str, Any]] = list(data.get("combos") or [])
    corrections: list[str] = list(data.get("corrections") or [])

    op_names = list(dict.fromkeys(
        op["name"] for c in combos for op in (c.get("operators") or []) if op.get("name")
    ))
    need_files = [f"半身像_{n}_1.png" for n in op_names]
    uris, complete = await prts.fetch_file_data_uris(need_files, thumb_width=112)

    op_cls_map: dict[str, str] = {}
    css_rules: list[str] = []
    for n in op_names:
        uri = uris.get(f"半身像_{n}_1.png") or ""
        if uri:
            cls = f"o{len(op_cls_map)}"
            op_cls_map[n] = cls
            css_rules.append(f".{cls}{{background-image:url({uri})}}")

    max_ops = max((len(c.get("operators") or []) for c in combos), default=1)
    width = 860 if max_ops > 10 else 720
    per_row = 12 if width >= 860 else 10

    top_score = combos[0]["score"] if combos else 40
    top_rarity = 6 if top_score >= 60 else (5 if top_score >= 50 else (1 if top_score == 45 else 4))
    ac, soft, ac2 = _PALETTE.get(top_rarity, _PALETTE[5])

    tag_pills = "".join(f"<span class='t a'>{_esc(t)}</span>" for t in norm_tags)
    tips_badges: list[str] = []
    if any(t in norm_tags for t in ("高级资深干员", "资深干员")):
        tips_badges.append("<span class='t b'>建议拉满 9:00</span>")
    if "支援机械" in norm_tags or any(c.get("is_robot") for c in combos):
        tips_badges.append("<span class='t ok'>小车请设 3:50</span>")
    if corrections:
        tips_badges.append(f"<span class='t'>已纠错：{_esc(' / '.join(corrections[:3]))}</span>")

    hdr = (
        f"<div class='hd' data-w='RECRUIT'><div class='hm'>"
        f"<div class='nm'><span class='on'>公开招募 · 保底组合</span>"
        f"<span class='en'>Public Recruitment</span></div>"
        f"<div class='tg'>{tag_pills}{''.join(tips_badges)}</div></div>"
        f"{_hr_badge('PRTS // RECRUIT', f'共 {len(combos)} 组保底', pose='sparkle')}</div>"
        f"<div class='hz'></div>"
    )

    def _render_combo_box(c: dict[str, Any], is_wide: bool) -> str:
        ops = c.get("operators") or []
        is_robot = bool(c.get("is_robot"))
        min_r = int(c.get("min_rarity") or 4)
        max_r = max((int(o.get("rarity") or min_r) for o in ops), default=min_r)
        rc = _PALETTE.get(1 if is_robot else min_r, _PALETTE[4])[0]
        if is_robot:
            badge = "1★车 3:50"
        elif max_r > min_r:
            badge = f"保底 {min_r}-{max_r}★"
        else:
            badge = f"保底 {min_r}★"
        tag_html = "".join(f"<span class='rt'>{_esc(t)}</span>" for t in (c.get("tags") or []))
        badge_html = f"<span class='rq'>{_esc(badge)}</span>"

        def _render_op(o: dict[str, Any]) -> str:
            oname = o["name"]
            orarity = max(1, min(6, int(o.get("rarity") or 4)))
            oc = _PALETTE.get(orarity, _PALETTE[4])[0]
            cls = op_cls_map.get(oname)
            face = f"<i class='{cls}'></i>" if cls else f"<b>{_esc(oname[:3])}</b>"
            return (
                f"<div class='ro'><div class='rp' style='--oc:{oc}'>{face}<em>{orarity}★</em></div>"
                f"<div class='rn'>{_esc(oname)}</div></div>"
            )

        rarity_groups: dict[int, list[dict[str, Any]]] = {}
        for o in ops:
            r_val = max(1, min(6, int(o.get("rarity") or 4)))
            rarity_groups.setdefault(r_val, []).append(o)

        if len(rarity_groups) > 1:
            sub_htmls: list[str] = []
            for r_val in sorted(rarity_groups.keys(), reverse=True):
                g_ops = rarity_groups[r_val]
                sc_col = _PALETTE.get(r_val, _PALETTE[4])[0]
                sub_cards = "".join(_render_op(o) for o in g_ops)
                sub_htmls.append(f"<div class='rsub' style='--sc:{sc_col}'><div class='rl'>{sub_cards}</div></div>")
            content_html = f"<div class='rsubs'>{''.join(sub_htmls)}</div>"
        else:
            content_html = f"<div class='rl'>{''.join(_render_op(o) for o in ops)}</div>"

        return (
            f"<div class='rb{' wide' if is_wide else ''}' style='--rc:{rc}'>"
            f"<div class='rh'>{tag_html}{badge_html}</div>"
            f"{content_html}</div>"
        )

    box_htmls: list[str] = []
    est_rows = 0
    for c in combos:
        ops_n = len(c.get("operators") or [])
        is_wide = ops_n > 8
        box_htmls.append(_render_combo_box(c, is_wide))
        est_rows += (1 + (ops_n + per_row - 1) // per_row) if is_wide else 1

    body = hdr + "<div class='bd'><div class='rg'>" + "".join(box_htmls) + "</div></div>"
    est_h = max(360, 190 + est_rows * 142)
    return (
        _doc(
            "公开招募组合",
            body,
            ac,
            soft,
            width,
            "".join(css_rules),
            accent_deep=ac2,
            footer_right=_ami_footer("recruit", ",".join(norm_tags)),
        ),
        width,
        est_h,
        complete,
    )


async def build_enemy_card_html(
    prts: PRTSClient,
    en: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格 BOSS / 敌人数值与机制速查卡片（完整渲染核心天赋、控制免疫与技能）。"""
    name = en["name"]
    rank = str(en.get("rank") or "普通")
    if "领袖" in rank:
        ac, soft, ac2 = "#DC3545", "rgba(220,53,69,.15)", "#A81C2B"
    elif "精英" in rank:
        ac, soft, ac2 = "#F07C1E", "rgba(240,124,30,.15)", "#C25608"
    else:
        ac, soft, ac2 = "#1D8FE1", "rgba(29,143,225,.15)", "#0D6CB4"

    av_candidates = [f"头像_敌人_{name}.png", f"头像_敌人_{en.get('title', '')}.png"]
    uris, complete = await prts.fetch_file_data_uris(av_candidates, thumb_width=140)
    av_uri = uris.get(av_candidates[0]) or uris.get(av_candidates[1]) or ""
    av = f"<img src='{av_uri}'/>" if av_uri else f"<i>{_esc(name[:1])}</i>"

    tags: list[str] = []
    if rank:
        tags.append(f"<span class='t rd'>{_esc(rank)}</span>" if "领袖" in rank else f"<span class='t a'>{_esc(rank)}</span>")
    for k in ("race", "damage_type", "attack_mode", "move_mode"):
        if en.get(k):
            tags.append(f"<span class='t'>{_esc(en[k])}</span>")
    if en.get("event"):
        tags.append(f"<span class='t b'>{_esc(en['event'])}</span>")

    lv_cnt = int(en.get("level_count") or 1)
    lv_label = f"级别 {en.get('level_index', 0)}" + (f" · 可选 0~{lv_cnt - 1}" if lv_cnt > 1 else "")
    wm = _esc(str(en.get("index") or "HOSTILE").upper())
    hdr = (
        f"<div class='hd' data-w='{wm}'><div class='av'>{av}</div>"
        f"<div class='hm'><div class='nm'><span class='on'>{_esc(name)}</span>"
        f"<span class='en'>{_esc(en.get('index') or 'HOSTILE UNIT')}</span></div>"
        f"<div class='tg'>{''.join(tags)}</div></div>"
        f"{_hr_badge('PRTS // HOSTILE', lv_label, pose='tactical')}</div><div class='hz'></div>"
    )

    st = en.get("stats") or {}
    boxes = "".join(
        f"<div class='sb'><i>{k}</i><b>{_esc(st.get(f, '-'))}</b></div>"
        for k, f in (("生命上限", "hp"), ("攻击力", "atk"), ("防御力", "def"), ("法术抗性", "res"))
    )
    sub_pills = "".join(
        f"<span class='t'>{k} {_esc(st.get(f))}{u}</span>"
        for k, f, u in (
            ("攻击间隔", "interval", "s"),
            ("移速", "speed", ""),
            ("重量", "weight", ""),
            ("目标生命消耗", "life_point", ""),
            ("元素抗性", "elem_res", ""),
        )
        if st.get(f) and str(st.get(f)) != "0"
    )
    imm_list = en.get("immunities") or []
    imm_html = (
        "".join(f"<span class='t rd'>免疫 {_esc(x)}</span>" for x in imm_list)
        if imm_list
        else "<span class='t ok'>无常规控制免疫</span>"
    )

    parts: list[str] = [
        _sec(
            "01",
            "基础数值与抗性",
            "ATTRIBUTES & IMMUNITIES",
            f"<div class='sg'>{boxes}</div>"
            f"<div class='tg' style='margin-top:10px'>{sub_pills}</div>"
            f"<div class='tg' style='margin-top:8px'>{imm_html}</div>",
        )
    ]

    if en.get("talent"):
        tl_lines = [ln.strip().lstrip("·•- ").strip() for ln in en["talent"].splitlines() if ln.strip()]
        tl_parts: list[str] = []
        for ln in tl_lines[:20]:
            is_phase = (
                len(ln) <= 18
                and any(k in ln for k in ("姿态", "形态", "阶段", "模式", "初始", "毁灭", "狂暴", "第一", "第二", "第三"))
            )
            if is_phase:
                tl_parts.append(f"<div class='en-sub'>◆ {_esc(ln)}</div>")
            else:
                tl_parts.append(f"<div class='en-li'>{_esc(ln)}</div>")
        parts.append(_sec(f"{len(parts) + 1:02d}", "核心天赋与特性", "TALENT", "".join(tl_parts)))

    if en.get("ability"):
        ab_lines = [ln.strip().lstrip("·•- ").strip() for ln in en["ability"].splitlines() if ln.strip()]
        ab_html = "".join(f"<div class='en-li'>{_esc(ln)}</div>" for ln in ab_lines[:20])
        parts.append(_sec(f"{len(parts) + 1:02d}", "核心姿态与机制", "MECHANICS", ab_html))

    sk_cards: list[str] = []
    for sk in (en.get("skills") or [])[:8]:
        sp_pills = []
        if sk.get("init_sp") and sk["init_sp"] != "9999":
            sp_pills.append(f"<span class='p s'>初 {sk['init_sp']}</span>")
        if sk.get("cost_sp") and sk["cost_sp"] != "9999":
            sp_pills.append(f"<span class='p s'>消 {sk['cost_sp']}</span>")
        sk_cards.append(
            f"<div class='sk'><div class='sh'><span class='sn'>{_esc(sk['name'])}</span>"
            f"<div class='sp'>{''.join(sp_pills)}</div></div>"
            f"<div class='sd'>{_esc(sk['effect'])}</div></div>"
        )
    if sk_cards:
        parts.append(_sec(f"{len(parts) + 1:02d}", "技能机制详情", "SKILLS", "".join(sk_cards)))

    width = 680
    tl_h = sum(26 + (len(ln) // 34) * 20 for ln in (en.get("talent") or "").splitlines() if ln.strip()) + (90 if en.get("talent") else 0)
    ab_h = sum(26 + (len(ln) // 34) * 20 for ln in (en.get("ability") or "").splitlines() if ln.strip()) + (90 if en.get("ability") else 0)
    sk_h = sum(96 + (len(sk.get("effect") or "") // 32) * 20 for sk in (en.get("skills") or [])[:8]) + (70 if sk_cards else 0)
    est_h = 400 + tl_h + ab_h + sk_h
    body = hdr + "<div class='bd'>" + "".join(parts) + "</div>"
    return (
        _doc(
            f"{name} 敌方档案",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("enemy", f"{name}:{lv_label}"),
        ),
        width,
        est_h,
        complete,
    )


async def build_events_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
    *,
    focus: str = "events",
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格「当期寻访卡池 / 当期活动」官方横幅海报卡片。"""
    gachas = [] if focus == "events" else list((data.get("gachas") or [])[:6])
    events = [] if focus == "gacha" else list((data.get("events") or [])[:6])
    stamp = str(data.get("updated_at") or "")

    timed_events = [e for e in events if not e.get("is_long")]
    long_events = [e for e in events if e.get("is_long")]

    need_files = list(dict.fromkeys(
        str(item.get("banner") or "").strip()
        for item in (gachas + timed_events + long_events)
        if str(item.get("banner") or "").strip()
    ))

    uris: dict[str, str] = {}
    complete = True
    if need_files:
        uris, complete = await prts.fetch_file_data_uris(need_files, thumb_width=560)

    ac, soft, ac2 = "#F07C1E", "rgba(240,124,30,.16)", "#C25608"
    width = 780

    status_label = {
        "live": "进行中",
        "urgent": "即将结束",
        "soon": "即将开启",
        "long": "长期常驻",
    }

    def _poster(it: dict[str, Any], *, feat: bool = False) -> str:
        st = str(it.get("status") or "live")
        uri = uris.get(str(it.get("banner") or "")) or ""
        img = f"<img src='{uri}'/>" if uri else f"<div class='eb-f'>{_esc(it.get('name') or 'PRTS')}</div>"
        remain = str(it.get("remain") or "")
        period = str(it.get("period") or "")
        pct = int(it.get("pct") or 0)
        bar = (
            f"<div class='ep{' urgent' if st == 'urgent' else ''}'><i style='width:{pct}%'></i></div>"
            if pct > 0
            else ""
        )
        return (
            f"<div class='ec{' feat' if feat else ''}'>"
            f"<div class='eb'>{img}"
            f"<span class='ef {st}'>{status_label.get(st, '进行中')}</span>"
            f"<span class='er{' urgent' if st == 'urgent' else ''}'>{_esc(remain)}</span>"
            f"</div>"
            f"<div class='ei'>"
            f"<div class='en-t'><span class='en-n'>{_esc(it.get('name') or '')}</span>"
            f"{f'<span class=\"en-p\">{_esc(period)}</span>' if period else ''}</div>"
            f"{bar}</div></div>"
        )

    sections: list[str] = []
    est_h = 190

    if gachas:
        one_cls = " one" if len(gachas) == 1 else ""
        cards_html = "".join(
            _poster(g, feat=(len(gachas) % 2 == 1 and idx == 0))
            for idx, g in enumerate(gachas)
        )
        sections.append(_sec("01", "当期寻访卡池", "HEADHUNTING", f"<div class='eg{one_cls}'>{cards_html}</div>"))
        rows_g = 1 if len(gachas) == 1 else (len(gachas) + 1) // 2
        est_h += 80 + rows_g * 228

    if timed_events or long_events:
        ev_parts: list[str] = []
        if timed_events:
            one_cls = " one" if len(timed_events) == 1 else ""
            ev_cards = "".join(
                _poster(e, feat=(len(timed_events) % 2 == 1 and idx == 0))
                for idx, e in enumerate(timed_events)
            )
            ev_parts.append(f"<div class='eg{one_cls}'>{ev_cards}</div>")
            rows_e = 1 if len(timed_events) == 1 else (len(timed_events) + 1) // 2
            est_h += rows_e * 228
        if long_events:
            long_cards: list[str] = []
            for e in long_events:
                uri = uris.get(str(e.get("banner") or "")) or ""
                th = f"<div class='em-th'><img src='{uri}'/></div>" if uri else ""
                sub = str(e.get("period") or e.get("remain") or "长期常驻")
                long_cards.append(
                    f"<div class='em-c'>{th}<div class='em-m'>"
                    f"<div class='em-n'>{_esc(e.get('name') or '')}</div>"
                    f"<div class='em-s'>{_esc(sub)}</div></div></div>"
                )
            el_cls = " one" if len(long_events) == 1 else ""
            ev_parts.append(f"<div class='el{el_cls}'>{''.join(long_cards)}</div>")
            est_h += ((len(long_events) + 1) // 2) * 76
        sec_idx = f"{len(sections) + 1:02d}"
        sections.append(_sec(sec_idx, "当期活动与常驻", "OPERATIONS", "".join(ev_parts)))
        est_h += 80

    if focus == "gacha":
        title_cn, title_en, badge, watermark = "明日方舟国服 · 当期寻访", "Headhunting Schedule // CN Server", f"共 {len(gachas)} 个卡池", "GACHA"
    elif focus == "events":
        title_cn, title_en, badge, watermark = "明日方舟国服 · 当期活动", "Operations Schedule // CN Server", f"共 {len(events)} 项活动", "EVENTS"
    else:
        title_cn, title_en, badge, watermark = "明日方舟国服 · 活动与卡池", "Operations & Headhunting // CN Server", f"{len(gachas)} 卡池 · {len(events)} 活动", "EVENTS"

    hdr = (
        f"<div class='hd' data-w='{watermark}'><div class='hm'>"
        f"<div class='nm'><span class='on'>{_esc(title_cn)}</span></div>"
        f"<div class='en' style='margin-top:4px'>{title_en}"
        f"{f' · {stamp}' if stamp else ''}</div></div>"
        f"{_hr_badge('PRTS // SCHEDULE', badge, pose='wink')}</div>"
        f"<div class='hz'></div>"
    )
    body = hdr + "<div class='bd'>" + "".join(sections) + "</div>"
    return (
        _doc(
            title_cn,
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("events", f"{focus}:{len(gachas)}:{len(events)}"),
        ),
        width,
        max(380, est_h),
        complete,
    )


async def build_material_summary_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格「养成材料总账」卡片。"""
    op: dict[str, Any] = data["op"]
    included: list[str] = list(data.get("included") or [])
    lmb: int = int(data.get("lmb") or 0)
    items: list[tuple[str, int]] = list(data.get("items") or [])

    ac, soft, ac2 = _PALETTE.get(_stars(op), _PALETTE[6])
    name = op["name"]
    av = _av_candidates(op)

    display_items: list[tuple[str, str]] = []
    if lmb > 0:
        if lmb >= 10000:
            w_val = lmb / 10000
            lmb_lbl = f"{int(w_val)}w" if lmb % 10000 == 0 else f"{w_val:.1f}w"
        else:
            lmb_lbl = str(lmb)
        display_items.append(("龙门币", lmb_lbl))
    for mat_name, cnt in items:
        display_items.append((mat_name, str(cnt)))

    need = list(av) + list(dict.fromkeys(f"道具_带框_{m}.png" for m, _ in display_items))
    uris, complete = await prts.fetch_file_data_uris(need, thumb_width=120)
    icons = _Icons(uris)
    av_uri = next((uris.get(x) for x in av if uris.get(x)), "")

    scope_pills = "".join(f"<span class='t b'>{_esc(x)}</span>" for x in included)
    if lmb > 0:
        scope_pills += f"<span class='t a'>龙门币 {lmb:,}</span>"
    scope_bar = f"<div class='tg' style='margin:0 0 12px'>{scope_pills}</div>" if scope_pills else ""

    mat_grid = _mats(display_items, icons)
    sec = _sec("01", "养成素材合计", f"TOTAL · {len(display_items)} ITEMS", scope_bar + mat_grid)

    tip = (
        "<div class='tp' style='margin-top:10px;padding:8px 12px'>"
        "<span class='tp-b'>精确筛选</span>"
        "<span class='tp-note'>支持精二 / 专一至专三 / X·Y·Δ模自由组合 · 例：/方舟 总计 维什戴尔 精二 三技能专二 X模</span>"
        "</div>"
    )
    width = 680
    rows_n = max(1, (len(display_items) + 7) // 8)
    est_h = 310 + rows_n * 102
    body = _hdr(op, "养成材料总账", av_uri, pose="farm") + "<div class='bd'>" + sec + tip + "</div>"
    return (
        _doc(
            f"{name} 养成材料总账",
            body,
            ac,
            soft,
            width,
            icons.css,
            accent_deep=ac2,
            footer_right=_ami_footer("farm", f"{name}:summary:{len(display_items)}"),
        ),
        width,
        est_h,
        complete,
    )


async def build_voice_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格「干员语音记录」卡片（纯文字台词彩蛋）。"""
    op: dict[str, Any] = data["op"]
    entries: list[tuple[str, str]] = list(data.get("entries") or [])
    kw = str(data.get("keyword") or "").strip()

    ac, soft, ac2 = _PALETTE.get(_stars(op), _PALETTE[6])
    name = op["name"]
    av = _av_candidates(op)
    uris, complete = await prts.fetch_file_data_uris(av, thumb_width=140)
    av_uri = next((uris.get(x) for x in av if uris.get(x)), "")

    cards_html = "".join(
        f"<div class='sk'>"
        f"<div class='sh'><span class='sn'>{_esc(lbl)}</span>"
        f"<div class='sp'><span class='p g'>中文台词</span></div></div>"
        f"<div class='sd'>「{_esc(txt)}」</div></div>"
        for lbl, txt in entries
    )
    sec_title = f"语音记录 · {kw}" if kw else "精选语音台词"
    sec = _sec("01", sec_title, f"VOICE LINES · {len(entries)}", cards_html)
    tip = (
        "<div class='tp' style='margin-top:10px;padding:8px 12px'>"
        "<span class='tp-b'>仅文字无语音</span>"
        "<span class='tp-note'>支持关键词：戳一戳 · 信赖 · 交谈 · 问候 · 报到 · 随机</span>"
        "</div>"
    )
    width = 660
    est_h = 270 + sum(95 + (len(t) // 36) * 20 for _, t in entries)
    body = _hdr(op, "干员语音记录", av_uri, pose="cheer") + "<div class='bd'>" + sec + tip + "</div>"
    return (
        _doc(
            f"{name} 语音记录",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("operator", f"{name}:voice:{kw}"),
        ),
        width,
        max(350, est_h),
        complete,
    )


async def build_lore_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建 Night-Ops 黑曜战术风格「干员机密档案」卡片（完整正文不截断）。"""
    op: dict[str, Any] = data["op"]
    profile: list[tuple[str, str]] = list(data.get("profile") or [])
    entries: list[tuple[str, str]] = list(data.get("entries") or [])

    ac, soft, ac2 = _PALETTE.get(_stars(op), _PALETTE[6])
    name = op["name"]
    av = _av_candidates(op)
    uris, complete = await prts.fetch_file_data_uris(av, thumb_width=140)
    av_uri = next((uris.get(x) for x in av if uris.get(x)), "")

    parts: list[str] = []
    if profile:
        pills = "".join(
            f"<span class='t{' a' if k == '感染情况' else ''}'>{_esc(k)} · {_esc(v)}</span>"
            for k, v in profile
        )
        parts.append(_sec("01", "基础履历", "PROFILE", f"<div class='tg' style='margin:0'>{pills}</div>"))

    story_cards: list[str] = []
    for heading, raw_body in entries:
        full_body = str(raw_body or "").strip()
        story_cards.append(
            f"<div class='sk'>"
            f"<div class='sh'><span class='sn'>{_esc(heading)}</span></div>"
            f"<div class='sd'>{_esc(full_body)}</div></div>"
        )
    if story_cards:
        idx = f"{len(parts) + 1:02d}"
        parts.append(_sec(idx, "机密档案与记录", "ARCHIVE FILES", "".join(story_cards)))

    width = 680
    body_h = sum(
        96 + sum(max(1, (len(ln) + 33) // 34) * 21 for ln in str(b or "").splitlines() or [""])
        for _, b in entries
    )
    est_h = 300 + (95 if profile else 0) + body_h
    body = _hdr(op, "干员机密档案", av_uri, pose="cheer") + "<div class='bd'>" + "".join(parts) + "</div>"
    return (
        _doc(
            f"{name} 机密档案",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("operator", f"{name}:lore:{len(entries)}"),
        ),
        width,
        max(380, est_h),
        complete,
    )


# ============================================================
# 4 张全新王牌卡片：材料刷取效率 / 今日运势签 / 模拟十连 / 干员对比
# ============================================================


async def build_drop_rate_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建「企鹅物流 × 明日方舟一图流」材料刷取效率推荐卡（Night-Ops 2x）。"""
    item = data["item"]
    name = item["name"]
    rarity = max(1, min(5, int(item.get("rarity") or 3)))
    ac, soft, ac2 = _PALETTE.get(rarity + 1 if rarity >= 3 else rarity, _PALETTE[3])
    stages: list[dict[str, Any]] = list(data.get("stages") or [])
    craft = data.get("craft")
    sub_stages: list[dict[str, Any]] = list(data.get("sub_stages") or [])
    sub_mat_name = str(data.get("sub_mat_name") or "")

    need_files = [f"道具_带框_{name}.png", f"道具_{name}.png"]
    if craft:
        for ing in craft.get("ingredients") or []:
            need_files.append(f"道具_带框_{ing['name']}.png")
    need_files = list(dict.fromkeys(need_files))
    uris, complete = await prts.fetch_file_data_uris(need_files, thumb_width=120)
    icons = _Icons(uris)
    av_uri = uris.get(f"道具_带框_{name}.png") or uris.get(f"道具_{name}.png") or ""
    av_html = f"<img src='{av_uri}' style='object-fit:contain;padding:4px'/>" if av_uri else f"<i>{_esc(name[:1])}</i>"

    tier_lbl = f"T{rarity} 养成材料"
    tags = [
        f"<span class='t a'>{tier_lbl}</span>",
        f"<span class='t b'>等效估值 ≈ {data.get('est_ap', 0)} 理智</span>",
    ]
    if data.get("has_activity"):
        tags.append("<span class='t ok'>当期活动 UP 开放中 ✦</span>")
    if data.get("corrected_from"):
        tags.append(f"<span class='t'>已自动纠错自「{_esc(data['corrected_from'])}」</span>")

    hdr = (
        f"<div class='hd' data-w='FARMING'><div class='av'>{av_html}</div>"
        f"<div class='hm'><div class='nm'><span class='on'>{_esc(name)}</span>"
        f"<span class='en'>Stage Farming Efficiency</span></div>"
        f"<div class='tg'>{''.join(tags)}</div></div>"
        f"{_hr_badge('PENGUIN // YITULIU', '材料刷取推荐', pose='farm')}</div><div class='hz'></div>"
    )

    def _render_stage_rows(s_list: list[dict[str, Any]]) -> str:
        if not s_list:
            return "<div class='em'>该高阶材料暂无常驻高掉率直刷关，建议参考下方加工站合成配方。</div>"
        max_eff = max((float(s.get("efficiency") or 100.0) for s in s_list), default=100.0)
        scale_top = max(115.0, max_eff)
        rows_html: list[str] = []
        for idx, st in enumerate(s_list, 1):
            rk_cls = f"r{idx}" if idx <= 3 else ""
            is_act = bool(st.get("is_activity"))
            inf_eligible = bool(st.get("infinite_pool_eligible"))
            eff = float(st.get("efficiency") or 0.0)
            bar_w = max(12, min(100, int(round(eff / scale_top * 100))))
            if is_act:
                act_pill = "<span class='dr-act'>活动 UP ✦</span>" if inf_eligible else "<span class='dr-act'>开放活动</span>"
            else:
                act_pill = ""
            spm_s = f" · {st['spm']}理智/分" if st.get("spm") else ""
            byp_list = st.get("byproducts") or []
            if byp_list:
                byp_html = (
                    "<div class='dr-byp'>副产物："
                    + "".join(f"<span>{_esc(b['name'])} {b['rate']}%</span>" for b in byp_list)
                    + "</div>"
                )
            elif inf_eligible:
                byp_html = (
                    "<div class='dr-byp'>活动收益："
                    "<span class='act-byp'>无限池代币 1:1 掉落</span>"
                    "<span class='act-byp'>当期主产优先囤货</span></div>"
                )
            else:
                byp_html = ""
            eff_cls = "hi" if eff >= 102.0 else ("good" if eff >= 95.0 else "")
            rows_html.append(
                f"<div class='dr-row{' act' if is_act else ''}'>"
                f"<div class='dr-rk {rk_cls}'>{idx}</div>"
                f"<div class='dr-main'>"
                f"<div class='dr-top'><span class='dr-code'>{_esc(st['code'])}</span>"
                f"<span class='dr-zone'>{_esc(st.get('zone_name') or '')} · {st['ap_cost']}理智{spm_s}</span>"
                f"{act_pill}</div>"
                f"<div class='dr-bar'><i style='width:{bar_w}%'></i></div>"
                f"{byp_html}</div>"
                f"<div class='dr-nums'>"
                f"<div class='dr-stat {eff_cls}'><b>{eff:.1f}%</b><s>综合效率</s></div>"
                f"<div class='dr-stat'><b>{st['ap_per_item']}</b><s>期望理智</s></div>"
                f"<div class='dr-stat'><b>{st['drop_rate']}%</b><s>单次掉率</s></div>"
                f"</div></div>"
            )
        return "".join(rows_html)

    parts: list[str] = []
    if stages:
        parts.append(_sec("01", f"{name} · 推荐刷取关卡排行", f"SAMPLES ≥ 200 · {data.get('updated_at', '')}", _render_stage_rows(stages)))

    if craft:
        ing_items = [(x["name"], str(x["count"])) for x in (craft.get("ingredients") or [])]
        craft_inner = (
            f"<div class='craft-bar'>{_mats(ing_items, icons)}"
            f"<span class='t a' style='margin-left:auto'>加工消耗 {craft.get('lmd', 0)} 龙门币</span></div>"
        )
        parts.append(_sec(f"{len(parts) + 1:02d}", "加工站合成配方", "WORKSHOP FORMULA", craft_inner))

    if sub_stages and sub_mat_name:
        parts.append(_sec(f"{len(parts) + 1:02d}", f"核心下位材料「{sub_mat_name}」推荐关", "SUB-MATERIAL FARM", _render_stage_rows(sub_stages)))

    if data.get("tips"):
        tip_lines = "".join(f"<div class='kv'><span class='kt b'>建议</span>{_esc(t)}</div>" for t in data["tips"][:3])
        parts.append(_sec(f"{len(parts) + 1:02d}", "罗德岛理智规划建议", "TACTICAL TIP", tip_lines))

    width = 720
    est_h = 260 + len(stages) * 76 + (115 if craft else 0) + len(sub_stages) * 74 + (110 if data.get("tips") else 0)
    body = hdr + "<div class='bd'>" + "".join(parts) + "</div>"
    return (
        _doc(
            f"{name} 刷取推荐",
            body,
            ac,
            soft,
            width,
            icons.css,
            accent_deep=ac2,
            footer_left="DATA: PENGUIN STATS × ARK YITULIU × PRTS",
            footer_right=_ami_footer("farm", f"drop:{name}:{len(stages)}:{int(bool(data.get('has_activity')))}"),
        ),
        width,
        max(380, est_h),
        complete,
    )


async def build_fortune_card_html(
    prts: PRTSClient,
    fortune: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建「罗德岛今日运势签」Night-Ops 御守风卡片（含幸运干员头像、宜忌双栏、幸运词条）。"""
    ac = str(fortune.get("accent") or "#DF7C26")
    ac2 = str(fortune.get("accent_deep") or ac)
    soft = str(fortune.get("soft") or "rgba(223,124,38,.15)")
    op_name = str(fortune.get("lucky_operator") or "阿米娅")
    op_r = int(fortune.get("lucky_rarity") or 6)
    av_cands = [f"头像_{op_name}_2.png", f"头像_{op_name}.png"] if op_r >= 4 else [f"头像_{op_name}.png"]
    uris, complete = await prts.fetch_file_data_uris(av_cands, thumb_width=140)
    av_uri = next((uris.get(x) for x in av_cands if uris.get(x)), "")
    av_html = f"<img src='{av_uri}'/>" if av_uri else f"<i>{_esc(op_name[:1])}</i>"

    raw_doc = str(fortune.get("doctor_name") or "博士").strip()
    doc_badge = "罗德岛博士" if raw_doc == "博士" else f"博士 · {raw_doc}"
    hdr = (
        f"<div class='hd' data-w='FORTUNE'><div class='hm'>"
        f"<div class='nm'><span class='on'>罗德岛今日运势签</span>"
        f"<span class='en'>{_esc(fortune.get('date') or '')}</span></div>"
        f"<div class='tg'><span class='t a'>{_esc(doc_badge)}</span>"
        f"<span class='t b'>幸运公招词条：{_esc(fortune.get('lucky_tag') or '')}</span></div></div>"
        f"{_hr_badge('RHODES // ORACLE', '每日一签', pose='oracle')}</div><div class='hz'></div>"
    )

    score = int(fortune.get("score") or 75)
    hero = (
        f"<div class='ft-hero'>"
        f"<div class='ft-seal'><b>{_esc(fortune.get('grade') or '中吉')}</b><s>SCORE {score}</s></div>"
        f"<div class='ft-copy'>"
        f"<div class='ft-sub'>{_esc(fortune.get('subtitle') or '')}</div>"
        f"<div class='ft-q'>{_esc(fortune.get('quote') or '')}</div>"
        f"<div class='ft-meter'><div class='bar'><i style='width:{score}%'></i></div><em>幸运指数 {score}/100</em></div>"
        f"</div></div>"
    )

    dos_html = "".join(
        f"<div class='ft-item'><b>✦ {_esc(x['title'])}</b><s>{_esc(x['desc'])}</s></div>"
        for x in (fortune.get("dos") or [])
    )
    avoids_html = "".join(
        f"<div class='ft-item'><b>✕ {_esc(x['title'])}</b><s>{_esc(x['desc'])}</s></div>"
        for x in (fortune.get("avoids") or [])
    )
    dual = (
        f"<div class='ft-grid'>"
        f"<div class='ft-col do'><div class='ft-col-h'><span>今日宜</span><s>RECOMMENDED</s></div>{dos_html}</div>"
        f"<div class='ft-col no'><div class='ft-col-h'><span>今日忌</span><s>CAUTION</s></div>{avoids_html}</div>"
        f"</div>"
    )

    prof = f" · {fortune['lucky_profession']}" if fortune.get("lucky_profession") else ""
    op_box = (
        f"<div class='ft-op'>"
        f"<div class='ft-op-av'>{av_html}</div>"
        f"<div class='hm'>"
        f"<div class='ft-op-h'>"
        f"<span class='ft-op-nm'>今日值班幸运干员：{_esc(op_name)}</span>"
        f"<span class='t a'>{'★' * op_r}{_esc(prof)}</span></div>"
        f"<div class='kv' style='margin-top:5px'>{_esc(fortune.get('op_blessing') or '')}</div>"
        f"</div></div>"
    )

    tip = (
        f"<div class='tp' style='margin-top:11px'>"
        f"<span class='tp-b'>每日贴士</span>"
        f"<span>{_esc(fortune.get('weekday_tip') or '记得按时清理智、换班基建哦～')}</span>"
        f"</div>"
        if fortune.get("weekday_tip")
        else ""
    )

    width = 680
    body = hdr + "<div class='bd'>" + hero + dual + op_box + tip + "</div>"
    return (
        _doc(
            "罗德岛今日运势签",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_left="RHODES ISLAND ORACLE · 仅供娱乐与好运加持",
            footer_right=_ami_footer("fortune", f"{raw_doc}:{score}:{op_name}"),
        ),
        width,
        610,
        complete,
    )


async def build_gacha_sim_card_html(
    prts: PRTSClient,
    data: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建「模拟十连寻访出货单」5×2 炫光卡面 + 实时软保底水位条。"""
    pulls: list[dict[str, Any]] = list(data.get("pulls") or [])
    top_r = int(data.get("top_rarity") or 4)
    ac, soft, ac2 = _PALETTE.get(top_r, _PALETTE[5])

    op_names = list(dict.fromkeys(p["name"] for p in pulls if p.get("name")))
    need_files = [f"半身像_{n}_1.png" for n in op_names]
    uris, complete = await prts.fetch_file_data_uris(need_files, thumb_width=112)

    op_cls: dict[str, str] = {}
    css_rules: list[str] = []
    for n in op_names:
        uri = uris.get(f"半身像_{n}_1.png") or ""
        if uri:
            cls = f"g{len(op_cls)}"
            op_cls[n] = cls
            css_rules.append(f".{cls}{{background-image:url({uri})}}")

    raw_doc = str(data.get("doctor_name") or "博士").strip()
    doc_badge = "罗德岛博士" if raw_doc == "博士" else f"博士 · {raw_doc}"
    hdr = (
        f"<div class='hd' data-w='HEADHUNT'><div class='hm'>"
        f"<div class='nm'><span class='on'>模拟十连寻访 · 出货单</span>"
        f"<span class='en'>{_esc(data.get('pool_name') or 'Headhunting')}</span></div>"
        f"<div class='tg'><span class='t a'>{_esc(doc_badge)}</span>"
        f"<span class='t b'>6★ ×{data.get('six_hits', 0)} · 5★ ×{data.get('five_hits', 0)}</span>"
        f"<span class='t'>纯娱乐模拟 · 真实 50 抽软保底</span></div></div>"
        f"{_hr_badge('PRTS // HEADHUNT', str(data.get('badge') or '十连结果'), pose='sparkle')}</div><div class='hz'></div>"
    )

    slots: list[str] = []
    for p in pulls:
        rar = max(3, min(6, int(p.get("rarity") or 3)))
        gc_c = _PALETTE.get(rar, _PALETTE[3])[0]
        cls = op_cls.get(p["name"])
        face = f"<i class='{cls}'></i>" if cls else f"<b>{_esc(p['name'][:4])}</b>"
        up_tag = "<span class='gc-up'>UP!</span>" if p.get("is_up") else ""
        r_tag = f"<span class='gc-rtag'>{rar}★</span>" if rar >= 5 else ""
        slots.append(
            f"<div class='gc-slot r{rar}' style='--gc-c:{gc_c}'>"
            f"<div class='gc-beam'></div>"
            f"<div class='gc-art'>{face}{up_tag}{r_tag}</div>"
            f"<div class='gc-st'>{'★' * rar}</div>"
            f"<div class='gc-nm'>{_esc(p['name'])}</div>"
            f"</div>"
        )
    grid = f"<div class='gc-grid'>{''.join(slots)}</div>"

    pity = int(data.get("pity_after") or 0)
    pity_pct = max(4, min(100, int(round(pity / 99 * 100))))
    next_rate = data.get("next_six_rate", 2.0)
    total_p = int(data.get("total_pulls") or 10)
    total_6 = int(data.get("total_six") or 0)
    avg_s = f"平均 {total_p / total_6:.1f} 抽一金" if total_6 > 0 else "蓄力冲刺首金中"

    pity_box = (
        f"<div class='gc-pity'>"
        f"<div class='gc-pity-top'>"
        f"<span class='gc-verdict'>{_esc(data.get('verdict') or '')}</span>"
        f"<span class='t a'>下抽 6★ 概率 {next_rate}%</span></div>"
        f"<div class='ft-meter' style='margin-top:8px'>"
        f"<span class='gc-pity-lbl'>当前水位 {pity}/99</span>"
        f"<div class='bar'><i style='width:{pity_pct}%'></i></div>"
        f"<em>累计 {total_p} 抽 · {total_6} 金（{avg_s}）</em></div>"
        f"</div>"
    )

    width = 740
    body = hdr + "<div class='bd'>" + grid + pity_box + "</div>"
    return (
        _doc(
            "模拟十连寻访",
            body,
            ac,
            soft,
            width,
            "".join(css_rules),
            accent_deep=ac2,
            footer_left="SIMULATED HEADHUNTING · 50 抽起每抽 +2% 官方软保底算法",
            footer_right=_ami_footer("gacha", f"{raw_doc}:{total_p}:{top_r}:{data.get('six_hits', 0)}"),
        ),
        width,
        620,
        complete,
    )


async def build_compare_card_html(
    prts: PRTSClient,
    cmp: dict[str, Any],
) -> tuple[str, int, int, bool]:
    """构建「干员双栏战术对比」卡片（镜像属性对比条 + 天赋/技能/模组并排速览）。"""
    a, b = cmp["op_a"], cmp["op_b"]
    rows = cmp.get("rows") or []
    av_a = _av_candidates(a)
    av_b = _av_candidates(b)
    uris, complete = await prts.fetch_file_data_uris(av_a + av_b, thumb_width=140)
    uri_a = next((uris.get(x) for x in av_a if uris.get(x)), "")
    uri_b = next((uris.get(x) for x in av_b if uris.get(x)), "")

    # 干员对比页采用固定的「左琥珀橙 VS 右冰晶蓝」战术对抗阵营色，与下方双色对比进度条 100% 呼应
    ac_a = "#E6842A"
    ac_b = "#4CC3FF"
    ac, soft, ac2 = "#1D8FE1", "rgba(29,143,225,.15)", "#0D6CB4"

    hdr = (
        f"<div class='hd' data-w='COMPARE'><div class='hm'>"
        f"<div class='nm'><span class='on'>{_esc(a['name'])} VS {_esc(b['name'])}</span></div>"
        f"<div class='en' style='margin-top:4px'>Operator Tactical Comparison // Max E2 &amp; Trust</div></div>"
        f"{_hr_badge('PRTS // COMPARE', '干员双栏对比', pose='tactical')}</div><div class='hz'></div>"
    )

    def _op_banner(op: dict[str, Any], uri: str, color: str, right: bool = False) -> str:
        av = f"<img src='{uri}'/>" if uri else f"<i>{_esc(op['name'][:1])}</i>"
        sub = f"{op.get('profession', '')} · {op.get('sub_profession', '')}".strip(" ·")
        mods_n = len(op.get("modules") or [])
        return (
            f"<div class='cp-card{' right' if right else ''}' style='--cc:{color}'>"
            f"<div class='av cp-av'>{av}</div>"
            f"<div class='hm'>"
            f"<div class='cp-nm'>{_esc(op['name'])}</div>"
            f"<div class='cp-st'>{'★' * _stars(op)}</div>"
            f"<div class='cp-sub'>{_esc(sub)} · 模组 {mods_n} 套</div>"
            f"</div></div>"
        )

    vs_top = f"<div class='cp-vs'>{_op_banner(a, uri_a, ac_a, False)}<div class='cp-badge'>VS</div>{_op_banner(b, uri_b, ac_b, True)}</div>"

    stat_rows_html: list[str] = []
    for r in rows:
        win = r["winner"]
        delta_a = f"<em>{r['delta']}</em>" if win == "a" and r.get("delta") else ""
        delta_b = f"<em>{r['delta']}</em>" if win == "b" and r.get("delta") else ""
        stat_rows_html.append(
            f"<div class='cp-row'>"
            f"<div class='cp-side left'>"
            f"<div class='cp-val{' win' if win == 'a' else ''}'>{delta_a}{_esc(r['val_a'])}</div>"
            f"<div class='cp-track'><i class='{'win-a' if win == 'a' else ''}' style='width:{r['pct_a']}%'></i></div></div>"
            f"<div class='cp-lbl'>{_esc(r['label'])}</div>"
            f"<div class='cp-side right'>"
            f"<div class='cp-val{' win-r' if win == 'b' else ''}'>{_esc(r['val_b'])}{delta_b}</div>"
            f"<div class='cp-track'><i class='{'win-b' if win == 'b' else ''}' style='width:{r['pct_b']}%'></i></div></div>"
            f"</div>"
        )
    sec_stats = _sec("01", "满级满信赖面板对比", "ATTRIBUTES MATRIX", "".join(stat_rows_html))

    def _op_brief_col(op: dict[str, Any], color: str) -> tuple[str, int]:
        talents_all = list(op.get("talents") or [])
        skills_pick = list((op.get("skills") or [])[-2:])
        t_list = "".join(
            f"<div class='kv'><span class='kt'>{_esc(t['name'])}</span>{_esc(t['effect'])}</div>"
            for t in talents_all
        )
        s_list = "".join(
            f"<div class='kv'><span class='kt b'>{sk.get('index')}技 · {_esc(sk.get('name'))}</span>"
            f"{_esc((sk.get('desc') or '').replace(chr(10), ' '))}</div>"
            for sk in skills_pick
        )
        # 按完整未截断文字估算本栏渲染高度（单栏宽约 320px，约每 18 字一行 × 22px 行高）
        col_h = 72
        for t in talents_all:
            txt_len = len(str(t.get("name") or "")) + len(str(t.get("effect") or "")) + 4
            col_h += max(1, (txt_len + 16) // 17) * 23 + 10
        for sk in skills_pick:
            txt_len = len(str(sk.get("name") or "")) + len(str(sk.get("desc") or "")) + 8
            col_h += max(1, (txt_len + 16) // 17) * 23 + 10
        html_col = (
            f"<div class='hb' style='--cc:{color}'>"
            f"<div class='hh'><span>{_esc(op['name'])} · 核心机制</span><s>{_stars(op)}★</s></div>"
            f"{t_list}{s_list}</div>"
        )
        return html_col, col_h

    col_a_html, col_a_h = _op_brief_col(a, ac_a)
    col_b_html, col_b_h = _op_brief_col(b, ac_b)
    briefs = f"<div class='cp-cols'>{col_a_html}{col_b_html}</div>"

    width = 740
    est_h = 260 + len(rows) * 52 + max(col_a_h, col_b_h) + 120
    body = hdr + "<div class='bd'>" + vs_top + sec_stats + briefs + "</div>"
    return (
        _doc(
            f"{a['name']} VS {b['name']} 对比",
            body,
            ac,
            soft,
            width,
            accent_deep=ac2,
            footer_right=_ami_footer("compare", f"{a['name']}:{b['name']}"),
        ),
        width,
        max(1060, est_h),
        complete,
    )
