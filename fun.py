"""明日方舟趣味互动与人性化决策助手：
1. 罗德岛每日战术运势签（按 博士ID + 北京时间当日 确定性签文、今日宜忌、今日幸运干员与幸运词条）；
2. 真实概率模拟十连寻访（完全还原 6★ 2% + 50 抽起每抽 +2% 软保底水位，个人水位持久化在本地 SQLite）；
3. 干员双栏战术对比（白值对比、差值高亮、技能与模组概况一眼看清）。
"""

from __future__ import annotations

import datetime
import hashlib
import json
import random
import re
from typing import Any, Optional

from .store import WikiCacheStore

# 离线兜底代表干员池（正常联网时会直接联动 PRTS 实时全干员名录）
_FALLBACK_ROSTER: list[dict[str, Any]] = [
    # 6★
    {"name": "维什戴尔", "rarity": 6, "profession": "狙击", "headhunt": True, "limited": True},
    {"name": "玛恩纳", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "史尔特尔", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "逻各斯", "rarity": 6, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "伊内丝", "rarity": 6, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "艾雅法拉", "rarity": 6, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "银灰", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "能天使", "rarity": 6, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "塞雷娅", "rarity": 6, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "泥岩", "rarity": 6, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "棘刺", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "山", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "澄闪", "rarity": 6, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "铃兰", "rarity": 6, "profession": "辅助", "headhunt": True, "limited": False},
    {"name": "提丰", "rarity": 6, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "乌尔比安", "rarity": 6, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "凯尔希", "rarity": 6, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "妮芙", "rarity": 6, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "阿斯卡纶", "rarity": 6, "profession": "特种", "headhunt": True, "limited": False},
    {"name": "风笛", "rarity": 6, "profession": "先锋", "headhunt": True, "limited": False},
    # 5★
    {"name": "阿米娅", "rarity": 5, "profession": "术师", "headhunt": False, "limited": False},
    {"name": "德克萨斯", "rarity": 5, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "拉普兰德", "rarity": 5, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "白面鸮", "rarity": 5, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "华法琳", "rarity": 5, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "极境", "rarity": 5, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "幽灵鲨", "rarity": 5, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "蓝毒", "rarity": 5, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "晓歌", "rarity": 5, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "红", "rarity": 5, "profession": "特种", "headhunt": True, "limited": False},
    {"name": "莱恩哈特", "rarity": 5, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "桑葚", "rarity": 5, "profession": "医疗", "headhunt": True, "limited": False},
    # 4★
    {"name": "桃金娘", "rarity": 4, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "古米", "rarity": 4, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "砾", "rarity": 4, "profession": "特种", "headhunt": True, "limited": False},
    {"name": "蛇屠箱", "rarity": 4, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "调香师", "rarity": 4, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "苏苏洛", "rarity": 4, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "杰西卡", "rarity": 4, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "梅", "rarity": 4, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "红豆", "rarity": 4, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "讯使", "rarity": 4, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "芳汀", "rarity": 4, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "卡达", "rarity": 4, "profession": "术师", "headhunt": True, "limited": False},
    # 3★
    {"name": "克洛丝", "rarity": 3, "profession": "狙击", "headhunt": True, "limited": False},
    {"name": "芬", "rarity": 3, "profession": "先锋", "headhunt": True, "limited": False},
    {"name": "玫兰莎", "rarity": 3, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "安塞尔", "rarity": 3, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "芙蓉", "rarity": 3, "profession": "医疗", "headhunt": True, "limited": False},
    {"name": "史都华德", "rarity": 3, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "炎熔", "rarity": 3, "profession": "术师", "headhunt": True, "limited": False},
    {"name": "米格鲁", "rarity": 3, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "斑点", "rarity": 3, "profession": "重装", "headhunt": True, "limited": False},
    {"name": "梓兰", "rarity": 3, "profession": "辅助", "headhunt": True, "limited": False},
    {"name": "泡普卡", "rarity": 3, "profession": "近卫", "headhunt": True, "limited": False},
    {"name": "月见夜", "rarity": 3, "profession": "近卫", "headhunt": True, "limited": False},
]

_FORTUNE_TIERS: tuple[dict[str, Any], ...] = (
    {
        "min_score": 92, "grade": "大吉", "subtitle": "炽金双黄 · 欧气冲天",
        "accent": "#E68A2E", "accent_deep": "#B3560A", "soft": "rgba(230,138,46,.16)",
        "quote": "今天罗德岛人事部的拉链泛着挡不住的炽金微光，连可露希尔看你的眼神都柔和了三分。",
    },
    {
        "min_score": 78, "grade": "上吉", "subtitle": "高资降临 · 顺风顺水",
        "accent": "#D69B24", "accent_deep": "#9A6708", "soft": "rgba(214,155,36,.15)",
        "quote": "理智充沛、手感滚烫！不管是清高难还是刷材料，今天都是副产物狂掉的好日子。",
    },
    {
        "min_score": 62, "grade": "中吉", "subtitle": "十连不歪 · 稳步精二",
        "accent": "#3489C8", "accent_deep": "#1A5B94", "soft": "rgba(52,137,200,.14)",
        "quote": "稳扎稳打的罗德岛日常，按计划专精或开模组不会踩坑，偶尔还能收获意外小惊喜。",
    },
    {
        "min_score": 45, "grade": "小吉", "subtitle": "安心长草 · 佛系收菜",
        "accent": "#339E72", "accent_deep": "#1C724F", "soft": "rgba(51,158,114,.14)",
        "quote": "适合泡杯源石咖啡、悠闲换班基建的日子。清完理智就歇一歇，不急着和卡池较劲。",
    },
    {
        "min_score": 28, "grade": "平签", "subtitle": "蓄势待发 · 谨防垫刀",
        "accent": "#7D66D8", "accent_deep": "#513BA8", "soft": "rgba(125,102,216,.14)",
        "quote": "运气正在悄悄攒大招。今天宜囤玉、宜抄挂机作业，千万别拿保底水位去测试玄学！",
    },
    {
        "min_score": 0, "grade": "末吉", "subtitle": "避坑护肝 · 留玉待发",
        "accent": "#D46A56", "accent_deep": "#A14231", "soft": "rgba(212,106,86,.14)",
        "quote": "今天卡池水有点深，连克洛丝都在门口等你喊「KO~KO~DA~YO~」——不如把合成玉锁进保险箱，明天再战！",
    },
)

_DO_LIST: tuple[tuple[str, str], ...] = (
    ("刷活动囤蓝材料", "掉率在线，副产物容易双倍惊喜"),
    ("开一把集成战略", "今天开局招募券大概率顺手"),
    ("给主力补专三", "早专早享受，挂机抄作业更省心"),
    ("检查基建换班", "贸易站赤金订单满满当当"),
    ("清理本周剿灭", "顺手把合成玉揣进兜里"),
    ("公招随缘拉9小时", "说不定下一张就是高资或小车"),
    ("加工站搓紫材料", "放上副产物加成干员手气颇旺"),
    ("给喜欢的干员换皮肤", "审美在线，心情与胜率双加"),
    ("逛信用商店捡漏", "容易刷出打折技巧概要与固源岩"),
    ("给新干员刷信赖", "顺带听听平时没点过的交谈台词"),
)

_AVOID_LIST: tuple[tuple[str, str], ...] = (
    ("半夜上头垫池子", "垫着垫着水位就碎了"),
    ("忘记开三倍速演习", "容易在最后一波漏一只源石虫"),
    ("没看抗性硬上控制", "BOSS 头顶一排免疫看着你笑"),
    ("理智 135 溢出睡觉", "阿米娅会在梦里轻轻提醒你"),
    ("盲目硬刚突袭不带奶", "快活救场都救不过来"),
    ("公招小车拉 9 小时", "支援机械设 3:50 才不会划掉"),
    ("用源石直接碎石抽单抽", "留着买皮肤它不香吗"),
    ("不看词条乱刷常规本", "先查刷取效率能省不少理智"),
    ("把干员模组开错分支", "点升级前先看清 X/Y/Δ 模效果"),
    ("在肉鸽商店冲动全买空", "留点源石锭给下一层藏品"),
)

_LUCKY_RECRUIT_TAGS: tuple[str, ...] = (
    "高级资深干员", "资深干员", "支援机械", "控场", "爆发", "召唤", "位移", "削弱", "快速复活", "费用回复",
)


def compute_daily_fortune(
    user_id: str,
    user_name: str = "",
    roster: Optional[list[dict[str, Any]]] = None,
    *,
    date_str: str = "",
) -> dict[str, Any]:
    """生成博士今日运势（同一用户同一北京时间自然日结果恒定）。"""
    tz_cn = datetime.timezone(datetime.timedelta(hours=8))
    now_dt = datetime.datetime.now(tz_cn)
    day_key = date_str.strip() or now_dt.strftime("%Y-%m-%d")
    weekday = now_dt.weekday()  # 0=Mon .. 6=Sun

    seed_src = f"arknights-fortune-v1|{user_id or 'doctor'}|{day_key}"
    digest = hashlib.sha256(seed_src.encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))

    # 分数区间 18~99，偏温暖分布让群聊氛围更开心
    score = int(min(99, max(18, round(rng.triangular(22, 99, 76)))))
    tier = next((t for t in _FORTUNE_TIERS if score >= t["min_score"]), _FORTUNE_TIERS[-1])

    pool = [op for op in (roster or _FALLBACK_ROSTER) if int(op.get("rarity") or 0) >= 5]
    if not pool:
        pool = [op for op in _FALLBACK_ROSTER if op["rarity"] >= 5]
    lucky_op = rng.choice(pool)

    dos = rng.sample(list(_DO_LIST), 2)
    avoids = rng.sample(list(_AVOID_LIST), 2)
    lucky_tag = rng.choice(_LUCKY_RECRUIT_TAGS)

    weekday_tips = {
        0: "周一提醒：本周剿灭作战与商店合成玉已刷新，别忘了清哦～",
        1: "周二节奏：芯片本/碳本按需补货，稳步拉练度！",
        2: "周三加油：已经过半啦，记得上线把基建干员换班歇一歇～",
        3: "周四预警：活动或标准池常在周四轮换，记得留意截止时间！",
        4: "周五快乐：快到周末了，留点理智晚上慢慢打肉鸽或推主线～",
        5: "周六惬意：红票与芯片本全开时段，补芯片助剂很顺手！",
        6: "周日收尾：明天凌晨 4 点剿灭重置，还没打满 1800 玉的博士抓紧！",
    }

    op_blessings = [
        f"今天有「{lucky_op['name']}」在甲板值班，祝博士每抽都踩在好运节拍上。",
        f"「{lucky_op['name']}」递来一张盖好章的战术许可：今天行动必有好收成！",
        f"和「{lucky_op['name']}」一起出击吧，无论是高难还是刷本都能稳稳拿下。",
        f"「{lucky_op['name']}」提醒你：清完理智也别忘了多喝水、早点休息。",
    ]

    return {
        "date": day_key,
        "weekday_tip": weekday_tips.get(weekday, ""),
        "doctor_name": (user_name or "博士").strip()[:16] or "博士",
        "score": score,
        "grade": tier["grade"],
        "subtitle": tier["subtitle"],
        "accent": tier["accent"],
        "accent_deep": tier["accent_deep"],
        "soft": tier["soft"],
        "quote": tier["quote"],
        "lucky_operator": lucky_op["name"],
        "lucky_rarity": int(lucky_op.get("rarity") or 6),
        "lucky_profession": str(lucky_op.get("profession") or ""),
        "op_blessing": rng.choice(op_blessings),
        "dos": [{"title": t, "desc": d} for t, d in dos],
        "avoids": [{"title": t, "desc": d} for t, d in avoids],
        "lucky_tag": lucky_tag,
    }


def format_daily_fortune_text(f: dict[str, Any]) -> str:
    dos = "、".join(x["title"] for x in (f.get("dos") or []))
    avoids = "、".join(x["title"] for x in (f.get("avoids") or []))
    lines = [
        f"【罗德岛今日运势 · {f['date']}】{f['doctor_name']}：{f['grade']}（幸运值 {f['score']}/100 · {f['subtitle']}）",
        f"• 签语：{f['quote']}",
        f"• 今日幸运干员：{f['lucky_operator']}（{f['lucky_rarity']}★）— {f['op_blessing']}",
        f"• 宜：{dos}　|　忌：{avoids}",
        f"• 幸运公招词条：{f['lucky_tag']}",
    ]
    if f.get("weekday_tip"):
        lines.append(f"• {f['weekday_tip']}")
    return "\n".join(lines)


def _load_gacha_state(store: WikiCacheStore, user_id: str) -> dict[str, int]:
    key = f"gacha:user:{user_id or 'anon'}"
    raw = store.get_kv(key, ttl_seconds=0.0)
    if raw:
        try:
            d = json.loads(raw)
            if isinstance(d, dict):
                return {
                    "pity": max(0, int(d.get("pity") or 0)),
                    "total_pulls": max(0, int(d.get("total_pulls") or 0)),
                    "six_count": max(0, int(d.get("six_count") or 0)),
                    "five_count": max(0, int(d.get("five_count") or 0)),
                    "best_ten_six": max(0, int(d.get("best_ten_six") or 0)),
                }
        except Exception:
            pass
    return {"pity": 0, "total_pulls": 0, "six_count": 0, "five_count": 0, "best_ten_six": 0}


def _save_gacha_state(store: WikiCacheStore, user_id: str, state: dict[str, int]) -> None:
    key = f"gacha:user:{user_id or 'anon'}"
    store.put_kv(key, json.dumps(state, ensure_ascii=False))


def get_gacha_stats(store: WikiCacheStore, user_id: str) -> dict[str, Any]:
    """查询博士个人模拟寻访水位与欧非统计。"""
    st = _load_gacha_state(store, user_id)
    total = st["total_pulls"]
    six = st["six_count"]
    avg = round(total / six, 1) if six > 0 else 0.0
    next_rate = 2.0 + max(0, st["pity"] - 49) * 2.0
    return {
        **st,
        "avg_per_six": avg,
        "next_six_rate": min(100.0, round(next_rate, 1)),
    }


def simulate_gacha_ten(
    store: WikiCacheStore,
    user_id: str,
    *,
    doctor_name: str = "",
    pool_name: str = "",
    roster: Optional[list[dict[str, Any]]] = None,
    up_six: Optional[list[str]] = None,
    rng: Optional[random.Random] = None,
) -> dict[str, Any]:
    """严格按明日方舟官方概率与 50 抽软保底机制执行一次十连模拟寻访并持久化水位。"""
    r = rng or random.Random()
    src = roster or _FALLBACK_ROSTER
    by_r: dict[int, list[dict[str, Any]]] = {6: [], 5: [], 4: [], 3: []}
    for op in src:
        rar = int(op.get("rarity") or 0)
        if rar not in by_r:
            continue
        # 优先使用可寻访干员，避免把纯活动赠送/公招限定混进常驻池
        if op.get("headhunt", True) and not op.get("limited", False):
            by_r[rar].append(op)
    # 兜底防空池
    for rar in (6, 5, 4, 3):
        if not by_r[rar]:
            by_r[rar] = [op for op in _FALLBACK_ROSTER if op["rarity"] == rar]

    state = _load_gacha_state(store, user_id)
    pity_before = state["pity"]
    pity = pity_before

    pulls: list[dict[str, Any]] = []
    six_hits = 0
    five_hits = 0

    for idx in range(1, 11):
        # 官方软保底：已连续 50 抽未出 6★ 后，第 51 抽起每抽 6★ 概率 +2%
        p6 = 0.02 + max(0, pity - 49) * 0.02
        p6 = min(1.0, p6)
        rem = max(0.0, 1.0 - p6)
        # 按剩余概率等比缩放 5★ / 4★ / 3★
        p5 = rem * (0.08 / 0.98)
        p4 = rem * (0.50 / 0.98)

        roll = r.random()
        if roll < p6:
            rar = 6
            six_hits += 1
            hit_pity = pity + 1
            pity = 0
        elif roll < p6 + p5:
            rar = 5
            five_hits += 1
            hit_pity = 0
            pity += 1
        elif roll < p6 + p5 + p4:
            rar = 4
            hit_pity = 0
            pity += 1
        else:
            rar = 3
            hit_pity = 0
            pity += 1

        is_up = False
        if rar == 6 and up_six and r.random() < 0.5:
            chosen_name = r.choice(up_six)
            chosen_prof = ""
            is_up = True
        else:
            picked = r.choice(by_r[rar])
            chosen_name = picked["name"]
            chosen_prof = str(picked.get("profession") or "")

        pulls.append({
            "index": idx,
            "name": chosen_name,
            "rarity": rar,
            "profession": chosen_prof,
            "is_up": is_up,
            "hit_pity": hit_pity,
        })

    state["pity"] = pity
    state["total_pulls"] += 10
    state["six_count"] += six_hits
    state["five_count"] += five_hits
    if six_hits > state["best_ten_six"]:
        state["best_ten_six"] = six_hits
    _save_gacha_state(store, user_id, state)

    next_rate = min(100.0, round(2.0 + max(0, pity - 49) * 2.0, 1))
    top_rarity = max(p["rarity"] for p in pulls)

    if six_hits >= 3:
        verdict = "三黄现世！！罗德岛拉链冒火了，建议速速截图留念！"
        badge = f"传说 {six_hits} 黄"
    elif six_hits == 2:
        verdict = "炽金双黄蛋！这波血赚，今晚可以安心睡个好觉啦～"
        badge = "双黄出货"
    elif six_hits == 1:
        hit_p = next((p["hit_pity"] for p in pulls if p["rarity"] == 6), 0)
        if hit_p <= 20:
            verdict = f"仅 {hit_p} 抽就闪炽金！欧气在线，精准拿下！"
            badge = "极速出金"
        elif hit_p >= 60:
            verdict = f"第 {hit_p} 抽终于迎回六星！水位安全着陆，辛苦博士了～"
            badge = "保底出金"
        else:
            verdict = f"第 {hit_p} 抽稳稳出金，手感相当不错！"
            badge = "单金出货"
    elif five_hits >= 3:
        verdict = f"虽然没出金，但一口气抱走 {five_hits} 个五星，黄票也很香！"
        badge = f"{five_hits} 五星"
    elif five_hits >= 1:
        verdict = f"稳健保底紫金光，当前已垫 {pity} 抽（下抽六星概率 {next_rate}%）。"
        badge = "五星保底"
    else:
        verdict = f"经典白云紫气护体！别气馁，水位已充能至 {pity} 抽（下抽六星概率 {next_rate}%）！"
        badge = "蓄力垫刀"

    return {
        "doctor_name": (doctor_name or "博士").strip()[:16] or "博士",
        "pool_name": pool_name.strip() or "罗德岛标准寻访（模拟）",
        "pulls": pulls,
        "top_rarity": top_rarity,
        "six_hits": six_hits,
        "five_hits": five_hits,
        "pity_before": pity_before,
        "pity_after": pity,
        "next_six_rate": next_rate,
        "total_pulls": state["total_pulls"],
        "total_six": state["six_count"],
        "badge": badge,
        "verdict": verdict,
    }


def format_gacha_sim_text(data: dict[str, Any]) -> str:
    star_icon = {6: "★★★★★★", 5: "★★★★★", 4: "★★★★", 3: "★★★"}
    lines = [
        f"【模拟十连寻访 · {data['pool_name']}】{data['doctor_name']}（{data['badge']}）",
    ]
    for p in data["pulls"]:
        mark = " ★UP" if p.get("is_up") else ""
        lines.append(f"• {star_icon.get(p['rarity'], '')} {p['name']}{mark}")
    lines.append(
        f"评语：{data['verdict']}\n"
        f"当前水位：{data['pity_after']} 抽未出 6★（下抽 6★ 概率 {data['next_six_rate']}% | 累计 {data['total_pulls']} 抽 / {data['total_six']} 金）"
    )
    return "\n".join(lines)


def _parse_num(val: Any) -> Optional[float]:
    """提取面板终值（如 '10→12' / '2→2→3' 取满精二最终数值 12 / 3 进行公平对比）。"""
    s = str(val or "").strip()
    if not s:
        return None
    matches = re.findall(r"-?\d+(?:\.\d+)?", s)
    if not matches:
        return None
    try:
        return float(matches[-1])
    except ValueError:
        return None


def build_compare_struct(op_a: dict[str, Any], op_b: dict[str, Any]) -> dict[str, Any]:
    """构建两位干员的结构化属性、技能与模组对比数据。"""
    sa = op_a.get("stats") or {}
    sb = op_b.get("stats") or {}

    # (label, key, higher_is_better, unit)
    metrics_spec = (
        ("生命上限", "hp", True, ""),
        ("攻击力", "atk", True, ""),
        ("防御力", "def", True, ""),
        ("法术抗性", "res", True, ""),
        ("部署费用", "cost", False, ""),
        ("攻击间隔", "speed", False, ""),
        ("阻挡数", "block", True, ""),
        ("再部署", "redeploy", False, ""),
    )

    rows: list[dict[str, Any]] = []
    for label, key, higher_better, unit in metrics_spec:
        ra = str(sa.get(key) or "-").strip()
        rb = str(sb.get(key) or "-").strip()
        na = _parse_num(ra)
        nb = _parse_num(rb)
        winner = "tie"
        delta = ""
        pct_a = 50
        pct_b = 50
        if na is not None and nb is not None:
            mx = max(abs(na), abs(nb), 1.0)
            pct_a = max(14, min(100, int(round(abs(na) / mx * 100))))
            pct_b = max(14, min(100, int(round(abs(nb) / mx * 100))))
            diff = na - nb
            if abs(diff) > 1e-6:
                if (diff > 0 and higher_better) or (diff < 0 and not higher_better):
                    winner = "a"
                else:
                    winner = "b"
                abs_d = abs(diff)
                d_str = str(int(round(abs_d))) if abs(abs_d - round(abs_d)) < 0.01 else f"{abs_d:.2f}".rstrip("0").rstrip(".")
                delta = f"+{d_str}{unit}" if (diff > 0 if winner == "a" else diff < 0) else f"-{d_str}{unit}"
        rows.append({
            "label": label,
            "val_a": ra,
            "val_b": rb,
            "winner": winner,
            "delta": delta,
            "pct_a": pct_a,
            "pct_b": pct_b,
        })

    return {
        "op_a": op_a,
        "op_b": op_b,
        "rows": rows,
    }


def format_compare_text(cmp: dict[str, Any]) -> str:
    a, b = cmp["op_a"], cmp["op_b"]
    lines = [
        f"【干员对比 · {a['name']} VS {b['name']}】",
        f"• {a['name']}：{a.get('stars', 6)}★ {a.get('profession', '')}·{a.get('sub_profession', '')}（模组 {len(a.get('modules') or [])} 套）",
        f"• {b['name']}：{b.get('stars', 6)}★ {b.get('profession', '')}·{b.get('sub_profession', '')}（模组 {len(b.get('modules') or [])} 套）",
        "▸ 满级面板对比：",
    ]
    for r in cmp["rows"]:
        tag = f"（{a['name']}占优）" if r["winner"] == "a" else (f"（{b['name']}占优）" if r["winner"] == "b" else "")
        lines.append(f"  {r['label']}：{r['val_a']} vs {r['val_b']} {tag}".rstrip())
    lines.append("来源：PRTS Wiki (CC BY-NC-SA 4.0)")
    return "\n".join(lines)
