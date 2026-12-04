"""明日方舟材料刷取效率引擎（企鹅物流 × 明日方舟一图流）。

特性：
1. 纯异步 httpx + 本地 SQLite KV 持久化缓存（6 小时 TTL）+ L1 内存缓存 + Single-Flight 并发合并；
2. 主数据源：企鹅物流数据统计 (penguin-stats.io)，自动容灾切至明日方舟一图流 COS 镜像矩阵，
   并可选融合一图流 stage/info 的 SPM（每分钟消耗理智）指标；
3. 内置自洽迭代等效理智估值器（Gauss-Seidel 固定点收敛），零外部估值接口 404 风险，
   实时纳入当期开放活动关卡、过滤已关闭活动与低样本噪声；
4. 内置丰富玩家黑话与错别字容错（如 大土块/白马醇/紫薯条/海胆/半自动溶剂），
   查询 T4/T5 合成材料时自动关联合成配方与核心下位蓝材料最佳刷取关。
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
import re
import time
from difflib import SequenceMatcher
from typing import Any, Callable, Optional

import httpx

from .store import WikiCacheStore

PENGUIN_ITEMS_URL = "https://penguin-stats.io/PenguinStats/api/v2/items"
PENGUIN_STAGES_URL = "https://penguin-stats.io/PenguinStats/api/v2/stages?server=CN"
PENGUIN_ZONES_URL = "https://penguin-stats.io/PenguinStats/api/v2/zones"
PENGUIN_MATRIX_URL = "https://penguin-stats.io/PenguinStats/api/v2/result/matrix?server=CN&show_closed_zones=false"
YITULIU_MATRIX_MIRROR_URL = "https://cos.yituliu.cn/arknights/stage-drop/matrix.json"
YITULIU_STAGE_INFO_URL = "https://backend.yituliu.cn/stage/info"

# 常见玩家黑话、简称与高频错字映射
MATERIAL_ALIASES: dict[str, str] = {
    # 源岩系
    "小石头": "源岩", "白土": "源岩",
    "土块": "固源岩", "小土块": "固源岩", "石头": "固源岩", "固原岩": "固源岩", "绿土": "固源岩",
    "大土块": "固源岩组", "蓝土": "固源岩组", "大石头": "固源岩组", "固原岩组": "固源岩组", "岩组": "固源岩组",
    "紫土": "提纯源岩", "紫石头": "提纯源岩", "提纯": "提纯源岩", "提纯原岩": "提纯源岩",
    # 糖系
    "白糖": "代糖", "绿糖": "糖", "蓝糖": "糖组", "紫糖": "糖聚块",
    # 聚酸酯系
    "白酯": "酯原料", "绿酯": "聚酸酯", "聚脂": "聚酸酯",
    "蓝酯": "聚酸酯组", "蓝聚酯": "聚酸酯组", "聚脂组": "聚酸酯组", "聚酯组": "聚酸酯组",
    "紫酯": "聚酸酯块", "紫聚酯": "聚酸酯块", "聚脂块": "聚酸酯块", "聚酯块": "聚酸酯块",
    # 异铁系
    "白铁": "异铁碎片", "绿铁": "异铁", "蓝铁": "异铁组", "紫铁": "异铁块", "异铁快": "异铁块",
    # 酮凝集系
    "白酮": "双酮", "绿酮": "酮凝集", "蓝酮": "酮凝集组", "酮组": "酮凝集组", "紫酮": "酮阵列",
    # 装置系
    "白装置": "破损装置", "绿装置": "装置", "蓝装置": "全新装置", "全装": "全新装置", "紫装置": "改量装置",
    # 蓝/紫高频 T3/T4 精英材料
    "锰矿": "轻锰矿", "蓝锰": "轻锰矿", "紫锰": "三水锰矿", "三水": "三水锰矿",
    "扭转": "扭转醇", "蓝醇": "扭转醇", "酒精": "扭转醇", "紫醇": "白马醇", "白马": "白马醇",
    "研磨": "研磨石", "蓝石": "研磨石", "紫石": "五水研磨石", "五水": "五水研磨石",
    "海星": "RMA70-12", "蓝海星": "RMA70-12", "rma": "RMA70-12", "rma7012": "RMA70-12", "rma12": "RMA70-12",
    "紫海星": "RMA70-24", "rma24": "RMA70-24", "rma7024": "RMA70-24",
    "海胆": "凝胶", "蓝海胆": "凝胶", "紫海胆": "聚合凝胶",
    "薯条": "炽合金", "蓝薯条": "炽合金", "合金": "炽合金", "紫薯条": "炽合金块",
    "晶体": "晶体元件", "蓝晶体": "晶体元件", "元件": "晶体元件", "紫晶体": "晶体电路", "电路": "晶体电路", "金晶体": "晶体电子单元",
    "溶剂": "半自然溶剂", "蓝溶剂": "半自然溶剂", "半自动溶剂": "半自然溶剂", "紫溶剂": "精炼溶剂",
    "切削液": "化合切削液", "蓝切削液": "化合切削液", "紫切削液": "切削原液", "原液": "切削原液",
    "盐": "转质盐组", "蓝盐": "转质盐组", "盐组": "转质盐组", "紫盐": "转质盐聚块", "盐块": "转质盐聚块",
    "褐素": "褐素纤维", "纤维": "褐素纤维", "紫纤维": "固化纤维板", "纤维板": "固化纤维板",
    "环烃": "环烃聚质", "蓝环烃": "环烃聚质", "紫环烃": "环烃预制体",
    "凝结核": "类凝结核", "类凝结": "类凝结核", "手性": "手性屈光体", "屈光体": "手性屈光体",
    "高能气体": "液化高能气体", "液化气体": "液化高能气体", "醚吸聚体": "液化醚吸聚体", "液化醚": "液化醚吸聚体",
    "电极": "电极单元", "动力单元": "聚能动力单元", "聚能": "聚能动力单元",
    # T5 金材料
    "d32": "D32钢", "d32钢": "D32钢", "金钢": "D32钢",
    "纳米片": "双极纳米片", "双极": "双极纳米片",
    "聚合": "聚合剂", "大水": "聚合剂",
    "电子单元": "晶体电子单元",
    "烧结": "烧结核凝晶", "核凝晶": "烧结核凝晶",
    "重相位": "重相位对映体",
}

# 标准加工站合成配方（用于自洽理智估值 + 查紫/金材料时自动关联下位刷取推荐）
# 格式：成品名 -> (副产物系数, 龙门币消耗, [(材料名, 数量), ...])
CRAFT_RECIPES: dict[str, tuple[int, list[tuple[str, int]]]] = {
    # T1 -> T2
    "固源岩": (100, [("源岩", 3)]),
    "糖": (100, [("代糖", 3)]),
    "聚酸酯": (100, [("酯原料", 3)]),
    "异铁": (100, [("异铁碎片", 3)]),
    "酮凝集": (100, [("双酮", 3)]),
    "装置": (100, [("破损装置", 3)]),
    # T2 -> T3
    "固源岩组": (200, [("固源岩", 5)]),
    "糖组": (200, [("糖", 4)]),
    "聚酸酯组": (200, [("聚酸酯", 4)]),
    "异铁组": (200, [("异铁", 4)]),
    "酮凝集组": (200, [("酮凝集", 4)]),
    "全新装置": (200, [("装置", 4)]),
    # T3 -> T4
    "提纯源岩": (300, [("固源岩组", 4)]),
    "糖聚块": (300, [("糖组", 2), ("异铁组", 1), ("轻锰矿", 1)]),
    "聚酸酯块": (300, [("聚酸酯组", 2), ("酮凝集组", 1), ("扭转醇", 1)]),
    "异铁块": (300, [("异铁组", 2), ("全新装置", 1), ("聚酸酯组", 1)]),
    "酮阵列": (300, [("酮凝集组", 2), ("糖组", 1), ("轻锰矿", 1)]),
    "改量装置": (300, [("全新装置", 1), ("固源岩组", 2), ("研磨石", 1)]),
    "三水锰矿": (300, [("轻锰矿", 2), ("聚酸酯组", 1), ("扭转醇", 1)]),
    "白马醇": (300, [("扭转醇", 1), ("糖组", 1), ("RMA70-12", 1)]),
    "五水研磨石": (300, [("研磨石", 1), ("异铁组", 1), ("全新装置", 1)]),
    "RMA70-24": (300, [("RMA70-12", 1), ("固源岩组", 2), ("酮凝集组", 1)]),
    "聚合凝胶": (300, [("异铁组", 1), ("凝胶", 1), ("炽合金", 1)]),
    "炽合金块": (300, [("全新装置", 1), ("研磨石", 1), ("炽合金", 1)]),
    "晶体电路": (300, [("晶体元件", 2), ("凝胶", 1), ("炽合金", 1)]),
    "精炼溶剂": (300, [("半自然溶剂", 1), ("化合切削液", 1), ("凝胶", 1)]),
    "切削原液": (300, [("化合切削液", 1), ("晶体元件", 1), ("RMA70-12", 1)]),
    "转质盐聚块": (300, [("转质盐组", 1), ("半自然溶剂", 1), ("糖组", 1)]),
    "固化纤维板": (300, [("褐素纤维", 1), ("固源岩组", 2), ("化合切削液", 1)]),
    "环烃预制体": (300, [("环烃聚质", 1), ("转质盐组", 1), ("扭转醇", 1)]),
    "手性屈光体": (300, [("类凝结核", 1), ("环烃聚质", 1), ("糖组", 1)]),
    "液化醚吸聚体": (300, [("液化高能气体", 1), ("类凝结核", 1), ("酮凝集组", 1)]),
    "聚能动力单元": (300, [("电极单元", 1), ("液化高能气体", 1), ("全新装置", 1)]),
    # T4 -> T5
    "D32钢": (400, [("三水锰矿", 1), ("五水研磨石", 1), ("RMA70-24", 1)]),
    "双极纳米片": (400, [("改量装置", 1), ("白马醇", 2)]),
    "聚合剂": (400, [("提纯源岩", 1), ("异铁块", 1), ("酮阵列", 1)]),
    "晶体电子单元": (400, [("晶体电路", 1), ("聚合凝胶", 2), ("炽合金块", 1)]),
    "烧结核凝晶": (400, [("转质盐聚块", 1), ("切削原液", 1), ("精炼溶剂", 2)]),
    "重相位对映体": (400, [("固化纤维板", 1), ("环烃预制体", 1), ("晶体电路", 1)]),
}

# 标准基准资源等效理智（按 CE-6 / LS-6 / CA-5 等资源本通行折算）
_BASE_ITEM_AP: dict[str, float] = {
    "4001": 0.0036,   # 龙门币 (CE-6: 36 AP = 10000)
    "2001": 0.45,     # 基础作战记录 (200 EXP, 折算系数 ~0.625)
    "2002": 0.90,     # 初级作战记录 (400 EXP)
    "2003": 2.25,     # 中级作战记录 (1000 EXP)
    "2004": 4.50,     # 高级作战记录 (2000 EXP)
    "3003": 1.80,     # 赤金
    "3301": 2.10,     # 技巧概要·卷1
    "3302": 5.50,     # 技巧概要·卷2
    "3303": 14.50,    # 技巧概要·卷3
    "3112": 1.00,     # 碳
    "3113": 2.80,     # 碳素
    "3114": 7.80,     # 碳素组
    "furni": 0.0,     # 家具零件不计入刷材效率
}

# 副产物默认屏蔽项（避免把极微额龙门币或家具占满副产物展示位）
_SKIP_BYPRODUCT_IDS = {"4001", "furni", "2001", "2002", "3112", "3113", "3114"}

# 国服常规 SideStory / 复刻 SideStory 活动区命名（具备 1:1 代币无限池商店特征，明确排除 mini 故事集与未知活动）
_SIDESTORY_ZONE_RE = re.compile(r"^act\d+(?:side|sre)_", re.I)

# SideStory 活动主产关无限池代币保守折算（1 AP = 1 代币 ≈ 100 龙门币，保守折算 +0.18 AP/理智）
_INFINITE_POOL_BONUS_RATIO = 0.18
_INFINITE_POOL_MIN_MAIN_EFF = 50.0


def _norm_mat_key(text: str) -> str:
    return "".join(str(text or "").strip().lower().split())


class DropRateEngine:
    """企鹅物流 × 一图流 材料刷取综合效率与掉率查询引擎。"""

    def __init__(
        self,
        store: WikiCacheStore,
        *,
        user_agent: str = "MaiBot-ArknightsWiki/0.4.0 (+https://github.com/Allure-Gui/maibot-arknights-wiki)",
        timeout_seconds: float = 15.0,
        cache_ttl_hours: float = 6.0,
        now_fn: Optional[Callable[[], float]] = None,
    ) -> None:
        self.store = store
        self.user_agent = user_agent
        self.timeout_seconds = max(5.0, float(timeout_seconds))
        self.cache_ttl_seconds = max(1800.0, float(cache_ttl_hours) * 3600.0)
        self._now_fn = now_fn
        self._http: Optional[httpx.AsyncClient] = None
        self._lock = asyncio.Lock()
        self._snapshot: Optional[dict[str, Any]] = None
        self._snapshot_ts: float = 0.0

    def _now(self) -> float:
        return float(self._now_fn()) if self._now_fn is not None else time.time()

    def _is_snapshot_valid(self, now: float) -> bool:
        if self._snapshot is None:
            return False
        if (now - self._snapshot_ts) >= self.cache_ttl_seconds:
            return False
        next_boundary_ts = float(self._snapshot.get("next_boundary_ts") or 0.0)
        if next_boundary_ts > 0.0 and now >= next_boundary_ts:
            return False
        return True

    def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=12, max_keepalive_connections=6, keepalive_expiry=60.0),
                headers={"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"},
            )
        return self._http

    async def close(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
            self._http = None

    def clear_memory_cache(self) -> None:
        self._snapshot = None
        self._snapshot_ts = 0.0

    async def _fetch_json_cached(self, cache_key: str, urls: list[str], ttl: float) -> Any:
        raw = await asyncio.to_thread(self.store.get_kv, cache_key, ttl)
        if raw:
            try:
                return json.loads(raw)
            except Exception:
                pass
        last_exc: Optional[Exception] = None
        client = self._client()
        for url in urls:
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.json()
                await asyncio.to_thread(self.store.put_kv, cache_key, json.dumps(data, ensure_ascii=False))
                return data
            except Exception as exc:
                last_exc = exc
                continue
        # 容灾回退：网络临时波动时尝试读取过期磁盘缓存
        stale = await asyncio.to_thread(self.store.get_kv, cache_key, 0.0)
        if stale:
            try:
                return json.loads(stale)
            except Exception:
                pass
        if last_exc:
            raise last_exc
        return None

    async def _ensure_snapshot(self, *, force_refresh: bool = False) -> dict[str, Any]:
        now = self._now()
        if not force_refresh and self._is_snapshot_valid(now):
            return self._snapshot  # type: ignore[return-value]

        async with self._lock:
            now = self._now()
            if not force_refresh and self._is_snapshot_valid(now):
                return self._snapshot  # type: ignore[return-value]

            ttl_meta = 24 * 3600.0
            ttl_matrix = self.cache_ttl_seconds
            items_task = self._fetch_json_cached("drops:penguin_items", [PENGUIN_ITEMS_URL], ttl_meta)
            stages_task = self._fetch_json_cached("drops:penguin_stages", [PENGUIN_STAGES_URL], ttl_meta)
            zones_task = self._fetch_json_cached("drops:penguin_zones", [PENGUIN_ZONES_URL], ttl_meta)
            matrix_task = self._fetch_json_cached(
                "drops:penguin_matrix",
                [PENGUIN_MATRIX_URL, YITULIU_MATRIX_MIRROR_URL],
                ttl_matrix,
            )
            ytl_task = self._fetch_json_cached("drops:yituliu_stage_info", [YITULIU_STAGE_INFO_URL], ttl_meta)

            items_raw, stages_raw, zones_raw, matrix_raw, ytl_raw = await asyncio.gather(
                items_task, stages_task, zones_task, matrix_task, ytl_task,
                return_exceptions=True,
            )
            if isinstance(items_raw, Exception) or isinstance(stages_raw, Exception) or isinstance(matrix_raw, Exception):
                err = next((x for x in (items_raw, stages_raw, matrix_raw) if isinstance(x, Exception)), RuntimeError("数据源不可用"))
                raise err

            build_now = self._now()
            snap = self._build_snapshot(
                items_raw if isinstance(items_raw, list) else [],
                stages_raw if isinstance(stages_raw, list) else [],
                zones_raw if isinstance(zones_raw, list) else [],
                matrix_raw if isinstance(matrix_raw, dict) else {},
                ytl_raw if isinstance(ytl_raw, dict) else {},
                now_ts=build_now,
            )
            self._snapshot = snap
            self._snapshot_ts = build_now
            return snap

    @staticmethod
    def _build_snapshot(
        items_raw: list[dict[str, Any]],
        stages_raw: list[dict[str, Any]],
        zones_raw: list[dict[str, Any]],
        matrix_raw: dict[str, Any],
        ytl_raw: dict[str, Any],
        *,
        now_ts: Optional[float] = None,
    ) -> dict[str, Any]:
        """构建索引并运行自洽理智估值计算（纯内存 < 15ms），同时追踪最近活动开/关切换时间。"""
        now_sec = float(now_ts) if now_ts is not None else time.time()
        now_ms = int(now_sec * 1000)
        next_boundary_ms: Optional[int] = None

        def _track_boundary(ts_ms: Any) -> None:
            nonlocal next_boundary_ms
            if ts_ms is None:
                return
            try:
                val = int(ts_ms)
            except (TypeError, ValueError):
                return
            if val > now_ms and (next_boundary_ms is None or val < next_boundary_ms):
                next_boundary_ms = val

        # 1) 物品索引
        items_by_id: dict[str, dict[str, Any]] = {}
        name_to_id: dict[str, str] = {}
        for it in items_raw:
            iid = str(it.get("itemId") or "").strip()
            name = str((it.get("name_i18n") or {}).get("zh") or it.get("name") or "").strip()
            if not iid or not name:
                continue
            rarity = int(it.get("rarity") or 0) + 1  # Penguin 0..4 -> T1..T5
            item_type = str(it.get("itemType") or "")
            items_by_id[iid] = {
                "item_id": iid,
                "name": name,
                "rarity": rarity,
                "item_type": item_type,
            }
            name_to_id[_norm_mat_key(name)] = iid

        # 2) 章节/活动开放状态索引
        zones_by_id: dict[str, dict[str, Any]] = {}
        for z in zones_raw:
            zid = str(z.get("zoneId") or "").strip()
            if not zid:
                continue
            cn_ex = (z.get("existence") or {}).get("CN") or {}
            if not cn_ex.get("exist", True):
                continue
            open_ms = cn_ex.get("openTime")
            close_ms = cn_ex.get("closeTime")
            _track_boundary(open_ms)
            _track_boundary(close_ms)
            ztype = str(z.get("type") or "")
            is_open = True
            is_live_activity = False
            if ztype == "ACTIVITY":
                if open_ms and now_ms < int(open_ms):
                    is_open = False
                if close_ms and now_ms >= int(close_ms):
                    is_open = False
                if is_open and close_ms:
                    is_live_activity = True
            zname = str((z.get("zoneName_i18n") or {}).get("zh") or z.get("zoneName") or zid).strip()
            zones_by_id[zid] = {
                "zone_id": zid,
                "zone_name": zname,
                "type": ztype,
                "is_open": is_open,
                "is_live_activity": is_live_activity,
                "close_ms": int(close_ms) if close_ms else 0,
            }

        # 3) 一图流 SPM 速度表与活动类型元数据（精确区分 ACT/ACT_REP 与 ACT_MINI/ACT_PERM）
        spm_by_stage: dict[str, float] = {}
        ytl_type_by_stage: dict[str, str] = {}
        if isinstance(ytl_raw, dict) and isinstance(ytl_raw.get("data"), list):
            for row in ytl_raw["data"]:
                sid = str(row.get("stageId") or "").strip()
                if not sid:
                    continue
                ytl_st = str(row.get("stageType") or "").strip().upper()
                if ytl_st:
                    ytl_type_by_stage[sid] = ytl_st
                spm = row.get("spm")
                if spm:
                    try:
                        spm_by_stage[sid] = float(spm)
                    except (TypeError, ValueError):
                        pass

        # 4) 关卡索引（仅保留 CN 可刷且消耗理智 > 0 的有效关卡）
        stages_by_id: dict[str, dict[str, Any]] = {}
        for st in stages_raw:
            sid = str(st.get("stageId") or "").strip()
            zid = str(st.get("zoneId") or "").strip()
            code = str((st.get("code_i18n") or {}).get("zh") or st.get("code") or "").strip()
            ap_cost = int(st.get("apCost") or 0)
            cn_ex = (st.get("existence") or {}).get("CN") or {}
            if not sid or not code or ap_cost <= 0 or not cn_ex.get("exist", False):
                continue
            open_ms = cn_ex.get("openTime")
            close_ms = cn_ex.get("closeTime")
            _track_boundary(open_ms)
            _track_boundary(close_ms)
            zinfo = zones_by_id.get(zid)
            if zinfo and not zinfo["is_open"]:
                continue
            if open_ms and now_ms < int(open_ms):
                continue
            if close_ms and now_ms >= int(close_ms):
                continue
            stype = str(st.get("stageType") or "")
            is_act = bool((zinfo and zinfo["is_live_activity"]) or (stype == "ACTIVITY" and close_ms))
            # 排除剿灭 / 危机合约 / 教学等非刷材关
            if stype in ("CAMPAIGN", "TRAINING") or code.startswith(("TR-", "PR-")):
                continue
            # 无限池商店资格判定（与“活动开放”严格解耦）：
            # 1) 若一图流提供 stageType，则仅 ACT / ACT_REP 具备无限池商店资格（排除 ACT_MINI / ACT_PERM）
            # 2) 若一图流缺失该关记录，仅按国服官方 SideStory/复刻区命名 actXXside_ / actXXsre_ 判定
            # 3) 未知活动或离线夹具无商店资格证据时，保持 False，不虚加无限池加成与文案
            ytl_st = ytl_type_by_stage.get(sid, "")
            if is_act:
                if ytl_st:
                    has_infinite_shop = ytl_st in ("ACT", "ACT_REP")
                else:
                    has_infinite_shop = bool(_SIDESTORY_ZONE_RE.match(zid))
            else:
                has_infinite_shop = False
            stages_by_id[sid] = {
                "stage_id": sid,
                "zone_id": zid,
                "zone_name": zinfo["zone_name"] if zinfo else "",
                "code": code,
                "ap_cost": ap_cost,
                "stage_type": stype,
                "is_activity": is_act,
                "has_infinite_shop": has_infinite_shop,
                "spm": spm_by_stage.get(sid, 0.0),
            }

        # 5) 聚合企鹅物流掉落矩阵（仅保留有效开放关卡且未过期的记录）
        stage_drops: dict[str, dict[str, tuple[int, int]]] = {}
        for rec in (matrix_raw.get("matrix") or []):
            sid = str(rec.get("stageId") or "")
            iid = str(rec.get("itemId") or "")
            if sid not in stages_by_id or iid not in items_by_id:
                continue
            end_ms = rec.get("end")
            _track_boundary(end_ms)
            if end_ms is not None and int(end_ms) <= now_ms:
                continue
            times = int(rec.get("times") or 0)
            qty = int(rec.get("quantity") or 0)
            if times <= 0 or qty <= 0:
                continue
            prev_q, prev_t = stage_drops.setdefault(sid, {}).get(iid, (0, 0))
            if times > prev_t:
                stage_drops[sid][iid] = (qty, times)

        # 6) 自洽等效理智估值迭代（基于常驻主线/插曲高样本关卡 + 加工站 18% 副产物加成配方）
        item_val: dict[str, float] = dict(_BASE_ITEM_AP)
        # 初始种子值（T1~T5 经验先验，迭代中迅速收敛至真实主线平衡点）
        tier_seed = {1: 4.5, 2: 12.0, 3: 32.0, 4: 95.0, 5: 250.0}
        for iid, info in items_by_id.items():
            if iid not in item_val and info["item_type"] == "MATERIAL":
                item_val[iid] = tier_seed.get(info["rarity"], 25.0)

        # 把合成配方映射为 item_id 形式
        recipe_by_id: dict[str, tuple[int, list[tuple[str, int]]]] = {}
        for out_name, (lmd_cost, ing_list) in CRAFT_RECIPES.items():
            oid = name_to_id.get(_norm_mat_key(out_name))
            if not oid:
                continue
            ings: list[tuple[str, int]] = []
            for iname, cnt in ing_list:
                in_id = name_to_id.get(_norm_mat_key(iname))
                if in_id:
                    ings.append((in_id, cnt))
            if ings:
                recipe_by_id[oid] = (lmd_cost, ings)

        # 仅使用常驻主线关（样本 >= 500）确定材料基准价值，防止限时活动 UP 拉低全服基准
        perm_stages = [
            sid for sid, st in stages_by_id.items()
            if (not st["is_activity"]) and sid in stage_drops
            and st["stage_type"] in ("MAIN", "SUB")
        ]

        # 18 轮 Gauss-Seidel 收敛：按稀有度 T1 -> T5 逐层更新（仅用高主产占比常驻主线关定价，防止低掉率副产关拉低估值）
        mat_ids_sorted = sorted(
            [iid for iid, inf in items_by_id.items() if inf["item_type"] == "MATERIAL" and iid not in _BASE_ITEM_AP],
            key=lambda x: items_by_id[x]["rarity"],
        )
        # T1~T3 合理理智下界护栏（避免极少数异常关把 T3 蓝材料压到不合理低值）
        tier_floor = {1: 2.0, 2: 4.0, 3: 18.0, 4: 55.0, 5: 150.0}
        for _ in range(18):
            # 1) 按加工站配方约束 T2/T3/T4/T5 上界（加工站 18% 副产物等效约 0.94 系数）
            for oid, (lmd_cost, ings) in recipe_by_id.items():
                craft_ap = lmd_cost * _BASE_ITEM_AP["4001"] + sum(item_val.get(in_id, 20.0) * cnt for in_id, cnt in ings)
                craft_eff = craft_ap * 0.94
                cur = item_val.get(oid, craft_eff)
                if oid not in item_val or craft_eff < cur or items_by_id[oid]["rarity"] >= 4:
                    item_val[oid] = craft_eff

            # 2) 按常驻主线主产关收敛 T1~T3 基准价值
            for iid in mat_ids_sorted:
                rar = items_by_id[iid]["rarity"]
                if rar >= 4:
                    continue
                min_primary_rate = 0.45 if rar <= 2 else 0.30
                best_est: Optional[float] = None
                for sid in perm_stages:
                    drops = stage_drops[sid]
                    if iid not in drops:
                        continue
                    qty, times = drops[iid]
                    if times < 500:
                        continue
                    rate = qty / times
                    if rate < min_primary_rate:
                        continue
                    ap = float(stages_by_id[sid]["ap_cost"])
                    # 仅当该材料是本关真正主力掉落（单件估值×掉率 >= 关卡理智 40%）才参与基准定价
                    if rate * item_val.get(iid, tier_seed.get(rar, 25.0)) < ap * 0.35:
                        continue
                    other_val = ap * 12.0 * _BASE_ITEM_AP["4001"]
                    for oid, (oq, ot) in drops.items():
                        if oid == iid or ot < 200:
                            continue
                        other_val += (oq / ot) * item_val.get(oid, 0.0)
                    # 副产物估值上限不超过本关理智 55%，防止估算波动导致残余理智坍塌
                    other_val = min(other_val, ap * 0.55)
                    implied = max(tier_floor.get(rar, 2.0), (ap - other_val) / rate)
                    if best_est is None or implied < best_est:
                        best_est = implied
                if best_est is not None:
                    old = item_val.get(iid, best_est)
                    cand = old * 0.35 + best_est * 0.65
                    if iid in recipe_by_id:
                        lmd_c, ings = recipe_by_id[iid]
                        cap = (lmd_c * _BASE_ITEM_AP["4001"] + sum(item_val.get(k, 10.0) * c for k, c in ings)) * 0.94
                        cand = min(cand, cap)
                    item_val[iid] = max(tier_floor.get(rar, 2.0), cand)

        # 最终按配方锁定 T4/T5 合理价值
        for oid in sorted(recipe_by_id, key=lambda x: items_by_id[x]["rarity"]):
            if items_by_id[oid]["rarity"] >= 4:
                lmd_c, ings = recipe_by_id[oid]
                item_val[oid] = (lmd_c * _BASE_ITEM_AP["4001"] + sum(item_val.get(k, 20.0) * c for k, c in ings)) * 0.94

        tz_cn = datetime.timezone(datetime.timedelta(hours=8))
        return {
            "updated_at": datetime.datetime.fromtimestamp(now_sec, tz_cn).strftime("%Y-%m-%d %H:%M"),
            "next_boundary_ts": (next_boundary_ms / 1000.0) if next_boundary_ms else 0.0,
            "items_by_id": items_by_id,
            "name_to_id": name_to_id,
            "stages_by_id": stages_by_id,
            "stage_drops": stage_drops,
            "item_val": item_val,
        }

    def _resolve_material(self, query: str, snap: dict[str, Any]) -> tuple[Optional[dict[str, Any]], str]:
        """支持精确名、玩家黑话、错字容错解析目标材料，返回 (item_dict, corrected_from)。"""
        q_raw = str(query or "").strip()
        if not q_raw:
            return None, ""
        q = _norm_mat_key(q_raw)
        name_to_id: dict[str, str] = snap["name_to_id"]
        items_by_id: dict[str, dict[str, Any]] = snap["items_by_id"]

        # 1) 直接命中官方材料名
        if q in name_to_id:
            return items_by_id[name_to_id[q]], ""

        # 2) 黑话与高频错字映射
        alias_hit = MATERIAL_ALIASES.get(q_raw) or MATERIAL_ALIASES.get(q)
        if alias_hit:
            aid = name_to_id.get(_norm_mat_key(alias_hit))
            if aid:
                return items_by_id[aid], q_raw

        # 3) 子串与编辑相似度兜底（仅对长度 >= 2 的查询启用，排除误伤）
        if len(q) >= 2:
            mat_candidates = [
                inf for inf in items_by_id.values()
                if inf["item_type"] in ("MATERIAL", "ARKPLANNER") and inf["rarity"] <= 5
            ]
            # 子串优先，偏向 T3 蓝材料（玩家最常刷）
            subs = [inf for inf in mat_candidates if q in _norm_mat_key(inf["name"])]
            if subs:
                subs.sort(key=lambda x: (0 if x["rarity"] == 3 else (1 if x["rarity"] == 2 else 2), len(x["name"])))
                return subs[0], q_raw

            best_ratio = 0.0
            best_inf: Optional[dict[str, Any]] = None
            for inf in mat_candidates:
                ratio = SequenceMatcher(None, q, _norm_mat_key(inf["name"])).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_inf = inf
            if best_inf and best_ratio >= 0.58:
                return best_inf, q_raw

        return None, ""

    def _rank_stages_for_item(self, iid: str, snap: dict[str, Any], *, limit: int = 6) -> list[dict[str, Any]]:
        stages_by_id: dict[str, dict[str, Any]] = snap["stages_by_id"]
        stage_drops: dict[str, dict[str, tuple[int, int]]] = snap["stage_drops"]
        item_val: dict[str, float] = snap["item_val"]
        items_by_id: dict[str, dict[str, Any]] = snap["items_by_id"]

        target_val = float(item_val.get(iid, 25.0))
        rows: list[dict[str, Any]] = []

        for sid, drops in stage_drops.items():
            if iid not in drops:
                continue
            st = stages_by_id[sid]
            qty, times = drops[iid]
            min_samples = 80 if st["is_activity"] else 200
            if times < min_samples:
                continue
            rate = qty / times
            if rate < 0.03:
                continue
            ap = float(st["ap_cost"])
            ap_per_item = ap / rate

            total_val = ap * 12.0 * _BASE_ITEM_AP["4001"]
            byproducts: list[tuple[float, str, float]] = []
            for oid, (oq, ot) in drops.items():
                if ot < 50:
                    continue
                r = oq / ot
                v = float(item_val.get(oid, 0.0))
                total_val += r * v
                if oid != iid and oid not in _SKIP_BYPRODUCT_IDS and v >= 3.0 and (r * v) >= 0.5:
                    byproducts.append((r * v, items_by_id[oid]["name"], r))

            byproducts.sort(reverse=True)
            main_eff_pct = ((rate * target_val) / ap) * 100.0
            # 单一口径判定无限池代币折算资格：必须同时具备 SideStory 无限池商店证据且达到主产门槛，
            # 由同一布尔值驱动排名效率、文字建议与卡片标签，未知资格或低主产行绝不虚加加成与文案。
            infinite_eligible = bool(st.get("has_infinite_shop") and main_eff_pct >= _INFINITE_POOL_MIN_MAIN_EFF)
            bonus_ap = (ap * _INFINITE_POOL_BONUS_RATIO) if infinite_eligible else 0.0
            total_val += bonus_ap
            eff_pct = (total_val / ap) * 100.0

            rows.append({
                "stage_id": sid,
                "code": st["code"],
                "zone_name": st["zone_name"],
                "ap_cost": st["ap_cost"],
                "is_activity": st["is_activity"],
                "infinite_pool_eligible": infinite_eligible,
                "infinite_pool_bonus_pct": round((bonus_ap / ap) * 100.0, 1) if bonus_ap > 0 else 0.0,
                "times": times,
                "drop_rate": round(rate * 100.0, 1),     # 百分比，如 68.4
                "ap_per_item": round(ap_per_item, 1),    # 单件期望理智
                "efficiency": round(eff_pct, 1),         # 综合效率 %
                "main_efficiency": round(main_eff_pct, 1),
                "spm": round(st["spm"], 2) if st.get("spm") else 0.0,
                "byproducts": [
                    {"name": bn, "rate": round(br * 100.0, 1)}
                    for _, bn, br in byproducts[:3]
                ],
            })

        # 1) 同关卡编号去重（主线 10-7 标准/磨难 掉率完全相同，保留样本更高的版本，不占两个榜单名额）
        dedup_by_code: dict[tuple[str, int], dict[str, Any]] = {}
        for r in rows:
            ck = (r["code"], int(r["ap_cost"]))
            prev = dedup_by_code.get(ck)
            if prev is None or r["times"] > prev["times"]:
                cleaned = dict(r)
                # 去掉冗余（标准）/（磨难）括号标注，视觉更清爽
                cleaned["zone_name"] = cleaned["zone_name"].replace("（标准）", "").replace("（磨难）", "").replace("(标准)", "").replace("(磨难)", "").strip()
                dedup_by_code[ck] = cleaned
        uniq_rows = list(dedup_by_code.values())

        # 2) 过滤掉仅以 3%~5% 极低概率作为随机副产物的无关关卡，只展示真正的主产刷取关
        #    （要求目标材料自身产出占本关理智 >= 28%；对极罕见直掉材料自动放宽到 12%）
        primary = [r for r in uniq_rows if r["main_efficiency"] >= 28.0]
        if len(primary) < 2:
            primary = [r for r in uniq_rows if r["main_efficiency"] >= 12.0] or uniq_rows

        # 按综合效率降序（活动 UP 且效率领先自然登顶）
        primary.sort(key=lambda r: (-r["efficiency"], r["ap_per_item"]))
        # 同时确保「单件期望理智最低」的冠军关即使综合效率稍低也能进入展示榜
        best_ap = min(primary, key=lambda r: r["ap_per_item"]) if primary else None
        top = primary[:limit]
        if best_ap and all(r["stage_id"] != best_ap["stage_id"] for r in top):
            top = top[: max(1, limit - 1)] + [best_ap]
        return top

    async def query_material_drops_struct(self, query: str) -> dict[str, Any]:
        """查询指定材料的推荐刷取关卡（支持 T1~T5 材料、黑话与错字容错）。"""
        snap = await self._ensure_snapshot()
        item, corrected_from = self._resolve_material(query, snap)
        if not item:
            return {
                "ok": False,
                "error": f"未在企鹅物流找到材料「{query}」，试试标准名或常用简称（如：固源岩组、扭转醇、炽合金、全新装置、半自然溶剂）。",
            }

        iid = item["item_id"]
        name = item["name"]
        rarity = item["rarity"]
        est_ap = round(float(snap["item_val"].get(iid, 0.0)), 1)

        stages = self._rank_stages_for_item(iid, snap, limit=6)
        craft_info: Optional[dict[str, Any]] = None
        sub_stages: list[dict[str, Any]] = []
        sub_mat_name = ""

        if name in CRAFT_RECIPES:
            lmd_cost, ings = CRAFT_RECIPES[name]
            craft_info = {
                "lmd": lmd_cost,
                "ingredients": [{"name": n, "count": c} for n, c in ings],
            }
            # 若查询的是 T4/T5 紫金合成材料（直掉极少或无直掉），顺带给出第一核心下位材料的最佳刷取关；
            # 若该下位材料本身仍是无高产直掉的 T4 紫材，则自动再向下展开一层至核心 T3 蓝材料。
            if not stages or rarity >= 4:
                first_sub = ings[0][0]
                sub_id = snap["name_to_id"].get(_norm_mat_key(first_sub))
                if sub_id:
                    sub_mat_name = first_sub
                    sub_stages = self._rank_stages_for_item(sub_id, snap, limit=4)
                    if not sub_stages and first_sub in CRAFT_RECIPES:
                        leaf_name = CRAFT_RECIPES[first_sub][1][0][0]
                        leaf_id = snap["name_to_id"].get(_norm_mat_key(leaf_name))
                        if leaf_id:
                            sub_mat_name = leaf_name
                            sub_stages = self._rank_stages_for_item(leaf_id, snap, limit=4)

        has_activity = any(s["is_activity"] for s in stages)
        inf_act_codes = [s["code"] for s in stages if s.get("infinite_pool_eligible")]
        plain_act_codes = [s["code"] for s in stages if s.get("is_activity") and not s.get("infinite_pool_eligible")]
        best_eff = stages[0] if stages else None
        best_ap = min(stages, key=lambda r: r["ap_per_item"]) if stages else None

        tips: list[str] = []
        if inf_act_codes:
            act_codes_s = "、".join(inf_act_codes)
            tips.append(f"当前活动关 {act_codes_s} 正在开放（已计入 SideStory 无限池代币折算），为最佳囤货窗口，建议优先刷取！")
        elif plain_act_codes:
            act_codes_s = "、".join(plain_act_codes)
            tips.append(f"当前开放活动关 {act_codes_s} 正在进行中，可结合需求与下方综合效率安排刷取。")
        if best_eff and best_ap and best_eff["code"] != best_ap["code"]:
            tips.append(
                f"追求综合收益推荐 {best_eff['code']}（综合 {best_eff['efficiency']}%），"
                f"急缺单件直出可选 {best_ap['code']}（期望 {best_ap['ap_per_item']} 理智/个）。"
            )
        elif best_eff:
            tips.append(
                f"首选 {best_eff['code']}（{best_eff['zone_name']}），期望 {best_eff['ap_per_item']} 理智/个，综合效率 {best_eff['efficiency']}%。"
            )
        if rarity >= 4 and craft_info:
            ing_s = " + ".join(f"{x['name']}×{x['count']}" for x in craft_info["ingredients"])
            tips.append(f"高阶材料通常建议加工站合成：{ing_s}（消耗 {craft_info['lmd']} 龙门币，记得放副产物加成干员）。")
        if name == "固源岩组":
            tips.append("不嫌费时可刷 1-7 搓固源岩合成（综合效率极高），图省事优先当期活动或主线直刷关。")

        token_payload = json.dumps(
            {
                "u": snap["updated_at"],
                "i": iid,
                "e": est_ap,
                "a": has_activity,
                "s": [
                    (s["stage_id"], s["is_activity"], bool(s.get("infinite_pool_eligible")), s["efficiency"], s["ap_per_item"])
                    for s in stages
                ],
                "sub": [(s["stage_id"], s["efficiency"], s["ap_per_item"]) for s in sub_stages],
                "t": tips,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        cache_token = f"{snap['updated_at']}:{hashlib.sha1(token_payload.encode('utf-8')).hexdigest()[:12]}"

        return {
            "ok": True,
            "item": item,
            "corrected_from": corrected_from if corrected_from and _norm_mat_key(corrected_from) != _norm_mat_key(name) else "",
            "est_ap": est_ap,
            "stages": stages,
            "craft": craft_info,
            "sub_mat_name": sub_mat_name,
            "sub_stages": sub_stages,
            "has_activity": has_activity,
            "best_eff_code": best_eff["code"] if best_eff else "",
            "best_ap_code": best_ap["code"] if best_ap else "",
            "tips": tips,
            "updated_at": snap["updated_at"],
            "cache_token": cache_token,
        }

    @staticmethod
    def format_drop_rate_text(data: dict[str, Any]) -> str:
        """将材料刷取推荐格式化为紧凑可读纯文本（无图平台或 AI 工具上下文共用）。"""
        if not data.get("ok"):
            return str(data.get("error") or "未找到材料刷取数据。")
        item = data["item"]
        name = item["name"]
        corr = f"（已自动纠错自「{data['corrected_from']}」）" if data.get("corrected_from") else ""
        lines = [f"【{name} · 刷取效率推荐】{corr}（参考估值约 {data.get('est_ap', 0)} 理智）"]
        stages = data.get("stages") or []
        if stages:
            for idx, st in enumerate(stages[:5], 1):
                tag = "[当期活动UP] " if st.get("is_activity") else ""
                byp = "、".join(f"{b['name']}({b['rate']}%)" for b in (st.get("byproducts") or [])[:2])
                byp_s = f" | 副产:{byp}" if byp else ""
                lines.append(
                    f"{idx}. {tag}{st['code']}（{st['zone_name']} · {st['ap_cost']}理智）"
                    f" — 掉率 {st['drop_rate']}% | 期望 {st['ap_per_item']}理智/个 | 综合 {st['efficiency']}%{byp_s}"
                )
        elif data.get("sub_stages"):
            lines.append(f"该高阶材料无常驻高掉率直刷关，推荐先刷核心下位材料「{data['sub_mat_name']}」再合成：")
            for idx, st in enumerate(data["sub_stages"][:4], 1):
                lines.append(
                    f"{idx}. {st['code']}（{st['zone_name']}）— 掉率 {st['drop_rate']}% | 期望 {st['ap_per_item']}理智/个 | 综合 {st['efficiency']}%"
                )
        if data.get("tips"):
            lines.append("建议：" + " ".join(data["tips"][:2]))
        lines.append("数据来源：企鹅物流数据统计 × 明日方舟一图流")
        return "\n".join(lines)
