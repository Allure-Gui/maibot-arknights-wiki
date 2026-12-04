"""明日方舟wiki插件 v0.4.0 离线全量单元测试套件。

覆盖范围：
- store.py: 批量落盘、KV 持久层、清缓存保留水位
- matcher.py: 词典合法性（无重复键）、双档门控、敌人外号解析
- prts.py: Wikitext 清洗（变动数值/ruby/color）、MIME 魔数、公招规则与去重、敌人多级继承与天赋、材料总账精确筛选、卡池路由
- drops.py: 自洽理智估值、活动 UP 关卡、黑话错字纠错、T4/T5 合成配方联动
- fun.py: 每日运势确定性、模拟十连 50 抽软保底与持久化、干员对比
- cards.py: 晴空晶格主题零 backdrop-filter、1★~3★ 跳过 _2.png、全 12 类卡片 HTML 构建
- plugin.py: _norm_token 先发图回溯、公招降级纯文本、L1 LRU + L2 磁盘 PNG + Single-Flight 合并、活动提醒 SDK 兼容与回执防重、Tool 与 Command 路由
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import importlib
import importlib.machinery
import importlib.util
import json
import random
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

# 确保无论在真机目录 arknights_wiki 还是独立发布仓 maibot-arknights-wiki 下，
# 直接执行 `python -m unittest discover -s tests -v` 都能无依赖导入本插件包。
_PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _register_plugin_package() -> None:
    if "arknights_wiki" in sys.modules:
        return
    init_file = _PLUGIN_DIR / "__init__.py"
    if init_file.exists():
        spec = importlib.util.spec_from_file_location(
            "arknights_wiki",
            str(init_file),
            submodule_search_locations=[str(_PLUGIN_DIR)],
        )
        assert spec is not None and spec.loader is not None
        pkg = importlib.util.module_from_spec(spec)
        pkg.__path__ = [str(_PLUGIN_DIR)]
        sys.modules["arknights_wiki"] = pkg
        spec.loader.exec_module(pkg)
    else:
        spec = importlib.machinery.ModuleSpec("arknights_wiki", loader=None, is_package=True)
        spec.submodule_search_locations = [str(_PLUGIN_DIR)]
        pkg = types.ModuleType("arknights_wiki")
        pkg.__spec__ = spec
        pkg.__package__ = "arknights_wiki"
        pkg.__path__ = [str(_PLUGIN_DIR)]
        sys.modules["arknights_wiki"] = pkg


_register_plugin_package()


def _ensure_maibot_sdk_stub() -> None:
    """离线单测环境下若未安装真实 maibot_sdk，则注入轻量桩以便测试 plugin.py 全部逻辑。"""
    try:
        import maibot_sdk  # noqa: F401
        return
    except ImportError:
        pass

    from pydantic import BaseModel, Field

    sdk = types.ModuleType("maibot_sdk")
    sdk_types = types.ModuleType("maibot_sdk.types")

    class PluginConfigBase(BaseModel):
        pass

    class MaiBotPlugin:
        def __init__(self) -> None:
            self.ctx = None
            self.config = None

    def _passthrough_dec(*args, **kwargs):
        def _wrap(fn):
            return fn
        return _wrap

    class _EnumStub:
        BLOCKING = "blocking"
        NORMAL = "normal"
        STRING = "string"
        BOOLEAN = "boolean"

    class ToolParameterInfo:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    sdk.Command = _passthrough_dec
    sdk.Tool = _passthrough_dec
    sdk.HookHandler = _passthrough_dec
    sdk.Field = Field
    sdk.MaiBotPlugin = MaiBotPlugin
    sdk.PluginConfigBase = PluginConfigBase

    sdk_types.HookMode = _EnumStub
    sdk_types.HookOrder = _EnumStub
    sdk_types.ToolParamType = _EnumStub
    sdk_types.ToolParameterInfo = ToolParameterInfo

    sys.modules["maibot_sdk"] = sdk
    sys.modules["maibot_sdk.types"] = sdk_types


_ensure_maibot_sdk_stub()

from arknights_wiki import cards, drops, fun, matcher, plugin, prts, store  # noqa: E402


# 构造一份迷你 1x1 PNG 供所有卡片与图片测试复用
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
_TINY_PNG_B64 = base64.b64encode(_TINY_PNG).decode("ascii")


def _sample_operator(name: str = "维什戴尔", stars: int = 6, atk: str = "920", cost: str = "24") -> dict:
    return {
        "name": name,
        "en_name": "Wiš'adel" if name == "维什戴尔" else "SilverAsh",
        "stars": stars,
        "profession": "狙击" if name == "维什戴尔" else "近卫",
        "sub_profession": "投掷手" if name == "维什戴尔" else "领主",
        "position": "远程位" if name == "维什戴尔" else "近战位",
        "org": "罗德岛",
        "trait": "攻击对地面敌人造成两次物理伤害",
        "stats": {
            "hp": "2100",
            "atk": atk,
            "def": "310",
            "res": "15",
            "cost": cost,
            "block": "1",
            "speed": "2.1s",
            "redeploy": "70s",
        },
        "talents": [{"name": "爆破专家", "effect": "攻击附带残影爆炸伤害"}],
        "skills": [
            {"index": 1, "name": "一技能", "recovery": "自动回复", "trigger": "自动触发", "level": "专三", "init_sp": "0", "cost_sp": "6", "duration": "-", "desc": "下次攻击倍率提升"},
            {"index": 2, "name": "二技能", "recovery": "自动回复", "trigger": "手动触发", "level": "专三", "init_sp": "15", "cost_sp": "25", "duration": "20s", "desc": "攻速大幅提高"},
            {"index": 3, "name": "爆裂黎明", "recovery": "自动回复", "trigger": "手动触发", "level": "专三", "init_sp": "35", "cost_sp": "50", "duration": "-", "desc": "装填6发超高伤炮弹"},
        ],
        "elite_mats": [
            {"stage": "精1", "items": [("龙门币", "30000"), ("固源岩", "5")]},
            {"stage": "精2", "items": [("龙门币", "180000"), ("D32钢", "4"), ("固源岩组", "8")]},
        ],
        "skill_base_mats": [
            {"stage": "Lv.2", "items": [("技巧概要·卷1", "5")]},
            {"stage": "Lv.7", "items": [("技巧概要·卷3", "8"), ("固源岩组", "4")]},
        ],
        "skill_mastery_mats": [
            {
                "index": 3,
                "name": "爆裂黎明",
                "stages": [
                    {"stage": "专一", "items": [("技巧概要·卷3", "8"), ("固源岩组", "4")]},
                    {"stage": "专二", "items": [("技巧概要·卷3", "12"), ("提纯源岩", "4")]},
                    {"stage": "专三", "items": [("技巧概要·卷3", "15"), ("D32钢", "6")]},
                ],
            }
        ],
        "modules": [
            {
                "name": "测试模组X",
                "type": "FLI-X",
                "stats": ["攻击+65", "生命+150"],
                "trait": "余震伤害提升",
                "talent2": "天赋强化Lv2",
                "talent3": "天赋强化Lv3",
                "tasks": ["累计造成伤害"],
                "stages": [
                    {"stage": "Lv.1", "items": [("龙门币", "80000"), ("模组数据块", "4")]},
                    {"stage": "Lv.2", "items": [("龙门币", "100000"), ("数据增补条", "60")]},
                    {"stage": "Lv.3", "items": [("龙门币", "120000"), ("数据增补仪", "20")]},
                ],
            },
            {
                "name": "测试模组Y",
                "type": "FLI-Y",
                "stats": ["攻击+55"],
                "trait": "攻击范围扩大",
                "talent2": "",
                "talent3": "",
                "tasks": [],
                "stages": [
                    {"stage": "Lv.1", "items": [("龙门币", "80000"), ("固源岩组", "5")]},
                ],
            },
        ],
        "skins": {"skin1": "时代星光"},
    }


class TestStoreAndGlossary(unittest.TestCase):
    def test_glossary_has_no_duplicate_keys(self) -> None:
        gpath = _PLUGIN_DIR / "assets" / "glossary.json"
        dups: list[str] = []

        def hook(pairs):
            seen = {}
            for k, v in pairs:
                if k in seen:
                    dups.append(k)
                seen[k] = v
            return seen

        data = json.loads(gpath.read_text(encoding="utf-8"), object_pairs_hook=hook)
        self.assertEqual(dups, [], f"glossary.json 存在重复键: {dups}")
        self.assertIn("大爹", data["enemies"])
        self.assertNotIn("国度", data["tier1"])

    def test_store_batch_images_and_kv_clear_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = store.WikiCacheStore(Path(td), image_max_mb=20)
            written = st.put_image_bytes_many([
                ("k1", _TINY_PNG, "u1", ".png"),
                ("k2", _TINY_PNG, "u2", ".png"),
            ])
            self.assertEqual(written, 2)
            got = st.get_image_bytes_many(["k1", "k2", "missing"])
            self.assertEqual(set(got.keys()), {"k1", "k2"})

            st.put_kv("drops:matrix", '{"ok":1}')
            st.put_kv("gacha:user:u1", '{"pity":42}')
            st.clear_all()
            # 清理缓存应清空 drops:* 但保留博士模拟寻访水位 gacha:*
            self.assertIsNone(st.get_kv("drops:matrix"))
            self.assertEqual(st.get_kv("gacha:user:u1"), '{"pity":42}')


class TestPRTSFixes(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.st = store.WikiCacheStore(Path(self._td.name), image_max_mb=20)
        self.mt = matcher.ArknightsContextMatcher(_PLUGIN_DIR / "assets" / "glossary.json")
        self.client = prts.PRTSClient(self.st, self.mt)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_clean_wiki_text_preserves_values(self) -> None:
        raw = (
            "攻击力提升{{变动数值|15%|up}}，模组{{变动数值lite|up|蓝|+20%}}{{变动数值lite||橙|且虚影不占用部署位}}，"
            "防御{{变动数值lite|-200|down}}，{{ruby|源石|Originium}}与{{color|#ff0|真伤}}，"
            "所有{{修正|可部署单位|原文=我方单位|group=注}}攻击力{{*|110%|{{color|#0098DC|+110%}}}}，"
            "防御力{{**|30%|{{color|#FF6237|-70%}}}}，{{+|1|更容易受到攻击}}，"
            "{{±|'''再部署计时器'''*90%|再部署时间额外-10%}}，{{±|[[数值范围|嘲讽等级]]}}，"
            "{{技能类型|需要目标}}，{{异常效果|眩晕|免疫}}、{{修正lite|脉冲波免疫|原因=7}}"
        )
        cleaned = prts.clean_wiki_text(raw)
        for expect in (
            "15%", "+20%", "且虚影不占用部署位", "-200", "源石", "真伤",
            "可部署单位", "+110%", "-70%", "更容易受到攻击",
            "再部署时间额外-10%", "嘲讽等级", "需要目标", "免疫眩晕", "脉冲波免疫",
        ):
            self.assertIn(expect, cleaned)
        for bad in ("up", "Originium", "蓝", "橙", "计时器", "[[", "]]", "{{", "}}"):
            self.assertNotIn(bad, cleaned)

    def test_detect_image_mime_magic(self) -> None:
        self.assertEqual(prts.detect_image_mime(_TINY_PNG), ("image/png", ".png"))
        self.assertEqual(prts.detect_image_mime(b"\xff\xd8\xff\xe0abc"), ("image/jpeg", ".jpg"))
        self.assertEqual(prts.detect_image_mime(b"RIFF1234WEBPxxxx"), ("image/webp", ".webp"))
        self.assertEqual(prts.detect_image_mime(b"GIF89axxxx"), ("image/gif", ".gif"))

    async def test_recruit_robot_score_mutex_and_dedup(self) -> None:
        fake_pool = [
            {"name": "银灰", "rarity": 6, "tags": ["高级资深干员", "近卫干员", "近战位", "输出", "支援"]},
            {"name": "蓝毒", "rarity": 5, "tags": ["资深干员", "狙击干员", "远程位", "输出"]},
            {"name": "阿消", "rarity": 4, "tags": ["特种干员", "近战位", "位移"]},
            {"name": "暗索", "rarity": 4, "tags": ["特种干员", "近战位", "位移"]},
            {"name": "Lancet-2", "rarity": 1, "tags": ["支援机械", "医疗干员", "远程位", "治疗"]},
            {"name": "夜刀", "rarity": 2, "tags": ["新手", "先锋干员", "近战位"]},
        ]

        async def _fake_pool_fn():
            return fake_pool

        self.client._get_recruit_pool = _fake_pool_fn  # type: ignore[method-assign]
        res = await self.client.calculate_recruit_struct(["小车", "位移", "近战", "新手", "高资"])
        self.assertTrue(res["ok"])
        # 校验口语纠错提示
        self.assertTrue(any("小车→支援机械" in c for c in res["corrections"]))
        # 校验 1★ 小车 score == 45，排在 4★(40) 之前、6★(60) 之后
        robot_combos = [c for c in res["combos"] if c["is_robot"]]
        self.assertTrue(robot_combos)
        self.assertEqual(robot_combos[0]["score"], 45)
        # 校验互斥稀有度（新手 + 支援机械、高级资深干员 + 新手）均被过滤
        for c in res["combos"]:
            self.assertFalse({"新手", "支援机械"}.issubset(set(c["tags"])))
            self.assertFalse({"高级资深干员", "新手"}.issubset(set(c["tags"])))
        # 校验冗余超集去重：「位移」与「位移+近战位」候选干员完全相同，后者应被折叠剔除
        tag_sets = [set(c["tags"]) for c in res["combos"]]
        self.assertIn({"位移"}, tag_sets)
        self.assertNotIn({"位移", "近战位"}, tag_sets)

    async def test_enemy_chained_inheritance_natural_level_and_talent(self) -> None:
        wt = (
            "{{敌人信息/common2|名称=爱国者|index=B1|地位级别=领袖|种类=萨卡兹|能力=行军姿态高双抗}}"
            "{{敌人信息/levelcontent|最大生命值=45000|攻击力=1800|防御力=2100|法术抗性=45|移动速度=0.5|眩晕抗性=有|灼燃抗性=有|天赋=我方单位攻击防御提升}}"
            "{{敌人信息/levelcontent|最大生命值=60000|攻击力=2400}}"
        )

        async def _fake_resolve(q):
            return "爱国者"

        async def _fake_fetch(title, **kw):
            return wt, False

        self.client.resolve_title = _fake_resolve  # type: ignore[method-assign]
        self.client.fetch_wikitext = _fake_fetch  # type: ignore[method-assign]

        en = await self.client.get_enemy_struct("大爹", detail="满级")
        self.assertIsNotNone(en)
        assert en is not None
        self.assertEqual(en["level_index"], 1)
        # 逐级链式继承：Lv.1 覆写了血攻，同时完整继承了 Lv.0 的防御、法抗、移速、抗性与天赋
        self.assertEqual(en["stats"]["hp"], "60000")
        self.assertEqual(en["stats"]["def"], "2100")
        self.assertIn("眩晕", en["immunities"])
        self.assertIn("灼燃", en["immunities"])
        self.assertIn("攻击防御提升", en["talent"])
        txt = self.client.format_enemy_text(en)
        self.assertIn("核心天赋", txt)

    async def test_enemy_lookup_quotes_and_opensearch_fallback(self) -> None:
        """回归测试：敌方查询支持中文双引号形态（「“望”」）及 opensearch 前缀兜底（「朔」命中干员页后自动找到「朔壳」）。"""
        pages = {
            "重岳": "{{CharinfoV2|干员名=重岳}}",
            "朔壳": "{{敌人信息/common2|名称=朔壳|地位级别=领袖|种类=化物}}{{敌人信息/levelcontent|最大生命值=500000|攻击力=1800}}",
            "“望”": "{{敌人信息/common2|名称=“望”|地位级别=领袖|种类=化物}}{{敌人信息/levelcontent|最大生命值=200000|攻击力=1200}}",
        }

        async def _fake_resolve(q):
            return "重岳" if q == "朔" else None

        async def _fake_fetch(title, **kw):
            return (pages[title], False) if title in pages else None

        async def _fake_api(params):
            if params.get("action") == "opensearch" and params.get("search") == "朔":
                return ["朔", ["朔", "朔壳", "朔壳/spine"]]
            return {}

        self.client.resolve_title = _fake_resolve  # type: ignore[method-assign]
        self.client.fetch_wikitext = _fake_fetch  # type: ignore[method-assign]
        self.client._api = _fake_api  # type: ignore[method-assign]

        # 屏蔽本地敌人别名以纯验证兜底链路
        orig_resolve_enemy = self.client.matcher.resolve_enemy_alias
        self.client.matcher.resolve_enemy_alias = lambda _q: None  # type: ignore[method-assign]
        try:
            en_shuo = await self.client.get_enemy_struct("朔")
            self.assertIsNotNone(en_shuo)
            assert en_shuo is not None
            self.assertEqual(en_shuo["name"], "朔壳")
            self.assertEqual(en_shuo["stats"]["hp"], "500000")

            en_wang = await self.client.get_enemy_struct("望")
            self.assertIsNotNone(en_wang)
            assert en_wang is not None
            self.assertEqual(en_wang["name"], "“望”")
            self.assertEqual(en_wang["stats"]["hp"], "200000")
        finally:
            self.client.matcher.resolve_enemy_alias = orig_resolve_enemy  # type: ignore[method-assign]

    async def test_material_summary_precise_mastery_and_module(self) -> None:
        op = _sample_operator()

        async def _fake_op(target):
            return op

        self.client.get_operator_struct = _fake_op  # type: ignore[method-assign]

        # 精确查「三技能专二」不应计入专三的 D32钢
        s1 = await self.client.get_material_summary_struct("维什戴尔", detail="三技能专二")
        self.assertTrue(s1["ok"])
        mat_dict = dict(s1["items"])
        self.assertNotIn("D32钢", mat_dict)
        self.assertIn("提纯源岩", mat_dict)
        self.assertEqual(mat_dict.get("技巧概要·卷3"), 20)  # 专一8 + 专二12

        # 精确查「Y模」只计测试模组Y，不计X模的模组数据块
        s2 = await self.client.get_material_summary_struct("维什戴尔", detail="Y模")
        self.assertTrue(s2["ok"])
        mat_dict2 = dict(s2["items"])
        self.assertNotIn("模组数据块", mat_dict2)
        self.assertEqual(mat_dict2.get("固源岩组"), 5)

    async def test_query_wiki_routes_gacha_separately(self) -> None:
        seen_focus: list[str] = []

        async def _fake_events(*, focus="events"):
            seen_focus.append(focus)
            return f"focus={focus}"

        self.client.query_current_events = _fake_events  # type: ignore[method-assign]
        out1 = await self.client.query_wiki("", section="gacha")
        out2 = await self.client.query_wiki("", section="卡池")
        out3 = await self.client.query_wiki("", section="events")
        self.assertEqual(out1, "focus=gacha")
        self.assertEqual(out2, "focus=gacha")
        self.assertEqual(out3, "focus=events")
        self.assertEqual(seen_focus, ["gacha", "gacha", "events"])


class TestDropsAndFun(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.st = store.WikiCacheStore(Path(self._td.name), image_max_mb=20)

    def tearDown(self) -> None:
        self._td.cleanup()

    async def test_drops_engine_valuation_activity_and_alias(self) -> None:
        eng = drops.DropRateEngine(self.st)
        now_ms = int(time.time() * 1000)
        items_raw = [
            {"itemId": "30012", "name": "固源岩", "rarity": 1, "itemType": "MATERIAL"},
            {"itemId": "30013", "name": "固源岩组", "rarity": 2, "itemType": "MATERIAL"},
            {"itemId": "30014", "name": "提纯源岩", "rarity": 3, "itemType": "MATERIAL"},
            {"itemId": "30063", "name": "全新装置", "rarity": 2, "itemType": "MATERIAL"},
            {"itemId": "31093", "name": "类凝结核", "rarity": 2, "itemType": "MATERIAL"},
            {"itemId": "31094", "name": "手性屈光体", "rarity": 3, "itemType": "MATERIAL"},
            {"itemId": "30165", "name": "重相位对映体", "rarity": 4, "itemType": "ARKPLANNER"},
        ]
        zones_raw = [
            {"zoneId": "main_1", "type": "MAINLINE", "zoneName": "第一章", "existence": {"CN": {"exist": True}}},
            {
                "zoneId": "act56side_zone1", "type": "ACTIVITY", "zoneName": "限定新活动",
                "existence": {"CN": {"exist": True, "openTime": now_ms - 86400000, "closeTime": now_ms + 86400000 * 5}},
            },
            {
                "zoneId": "act_closed", "type": "ACTIVITY", "zoneName": "已结束活动",
                "existence": {"CN": {"exist": True, "openTime": now_ms - 86400000 * 20, "closeTime": now_ms - 86400000}},
            },
        ]
        stages_raw = [
            {"stageId": "main_01-07", "zoneId": "main_1", "stageType": "MAIN", "code": "1-7", "apCost": 6, "existence": {"CN": {"exist": True}}},
            {"stageId": "main_04-06", "zoneId": "main_1", "stageType": "MAIN", "code": "4-6", "apCost": 18, "existence": {"CN": {"exist": True}}},
            {"stageId": "act56side_07", "zoneId": "act56side_zone1", "stageType": "ACTIVITY", "code": "EX-7", "apCost": 21, "existence": {"CN": {"exist": True}}},
            {"stageId": "act56side_08", "zoneId": "act56side_zone1", "stageType": "ACTIVITY", "code": "DS-8", "apCost": 21, "existence": {"CN": {"exist": True}}},
            {"stageId": "main_15-09", "zoneId": "main_1", "stageType": "MAIN", "code": "15-9", "apCost": 21, "existence": {"CN": {"exist": True}}},
            {"stageId": "act_old_07", "zoneId": "act_closed", "stageType": "ACTIVITY", "code": "OLD-7", "apCost": 18, "existence": {"CN": {"exist": True}}},
        ]
        matrix_raw = {
            "matrix": [
                {"stageId": "main_01-07", "itemId": "30012", "times": 5000, "quantity": 6200, "end": None},
                {"stageId": "main_04-06", "itemId": "30013", "times": 2000, "quantity": 1200, "end": None},
                {"stageId": "act56side_07", "itemId": "30013", "times": 1000, "quantity": 950, "end": None},
                {"stageId": "act56side_08", "itemId": "31093", "times": 2000, "quantity": 1400, "end": None},
                {"stageId": "main_15-09", "itemId": "31093", "times": 3000, "quantity": 1000, "end": None},
                {"stageId": "main_15-09", "itemId": "30012", "times": 3000, "quantity": 4500, "end": None},
                {"stageId": "act_old_07", "itemId": "30013", "times": 3000, "quantity": 3000, "end": None},
            ]
        }
        ytl_raw = {
            "data": [
                {"stageId": "act56side_07", "stageType": "ACT", "spm": 7.0},
                {"stageId": "act56side_08", "stageType": "ACT", "spm": 7.5},
            ]
        }
        snap = eng._build_snapshot(items_raw, stages_raw, zones_raw, matrix_raw, ytl_raw)
        eng._snapshot = snap
        eng._snapshot_ts = time.time()

        # 别名「大土块」→「固源岩组」，且过滤掉已结束的 OLD-7、优先标出 SideStory 活动关 EX-7 且活动 UP 登顶
        res = await eng.query_material_drops_struct("大土块")
        self.assertTrue(res["ok"])
        self.assertEqual(res["item"]["name"], "固源岩组")
        self.assertEqual(res["corrected_from"], "大土块")
        codes = [s["code"] for s in res["stages"]]
        self.assertEqual(codes[0], "EX-7")
        self.assertTrue(res["stages"][0]["infinite_pool_eligible"])
        self.assertNotIn("OLD-7", codes)
        self.assertTrue(res["has_activity"])

        # 当期 SideStory 活动 UP 关计入无限池代币折算后自然排在同材料主线关之前
        res_act = await eng.query_material_drops_struct("类凝结核")
        self.assertTrue(res_act["ok"])
        self.assertEqual(res_act["stages"][0]["code"], "DS-8")
        self.assertTrue(res_act["stages"][0]["infinite_pool_eligible"])
        self.assertGreater(res_act["stages"][0]["efficiency"], 110.0)
        self.assertTrue(any("无限池" in t for t in res_act["tips"]))

        # 新 T4 材料「手性屈光体」自动关联官方加工站配方与下位材料「类凝结核」最佳刷取关 DS-8
        res_new_t4 = await eng.query_material_drops_struct("手性屈光体")
        self.assertTrue(res_new_t4["ok"])
        self.assertIsNotNone(res_new_t4["craft"])
        self.assertEqual(res_new_t4["sub_mat_name"], "类凝结核")
        self.assertEqual(res_new_t4["sub_stages"][0]["code"], "DS-8")

        # 企鹅物流 itemType=ARKPLANNER 的 T5 金材料支持子串模糊匹配
        res_t5 = await eng.query_material_drops_struct("相位对映体")
        self.assertTrue(res_t5["ok"])
        self.assertEqual(res_t5["item"]["name"], "重相位对映体")

        # 查 T4 紫材料「提纯源岩」自动关联加工站配方与下位材料「固源岩组」
        res_t4 = await eng.query_material_drops_struct("提纯源岩")
        self.assertTrue(res_t4["ok"])
        self.assertIsNotNone(res_t4["craft"])
        self.assertEqual(res_t4["sub_mat_name"], "固源岩组")
        self.assertTrue(res_t4["sub_stages"])

    async def test_drops_infinite_pool_qualification_and_expiry_boundary(self) -> None:
        """回归测试：无限池资格与活动开放解耦 + 跨活动结束时刻内存快照自动失效重建。"""
        base_ts = 1_800_000_000.0
        close_ts = base_ts + 60.0  # 60 秒后活动结束
        clock = [base_ts]

        items_raw = [
            {"itemId": "30073", "name": "扭转醇", "rarity": 2, "itemType": "MATERIAL"},
            {"itemId": "30083", "name": "轻锰矿", "rarity": 2, "itemType": "MATERIAL"},
        ]
        zones_raw = [
            {"zoneId": "main_1", "type": "MAINLINE", "zoneName": "主线", "existence": {"CN": {"exist": True}}},
            # 未知活动（缺少商店/SideStory 证据）
            {
                "zoneId": "unknown_evt_zone", "type": "ACTIVITY", "zoneName": "未知活动",
                "existence": {"CN": {"exist": True, "openTime": int((base_ts - 3600) * 1000), "closeTime": int(close_ts * 1000)}},
            },
            # 一图流标注为微型故事集 ACT_MINI（无 SideStory 专属无限池）
            {
                "zoneId": "act21mini_zone1", "type": "ACTIVITY", "zoneName": "微型故事集",
                "existence": {"CN": {"exist": True, "openTime": int((base_ts - 3600) * 1000), "closeTime": int((base_ts + 7200) * 1000)}},
            },
            # 正常 SideStory 活动，用于测试低于 50% 主产门槛的副产行不获无限池加成
            {
                "zoneId": "act56side_zone1", "type": "ACTIVITY", "zoneName": "标准SideStory",
                "existence": {"CN": {"exist": True, "openTime": int((base_ts - 3600) * 1000), "closeTime": int((base_ts + 7200) * 1000)}},
            },
        ]
        stages_raw = [
            {"stageId": "main_01-02", "zoneId": "main_1", "stageType": "MAIN", "code": "1-2", "apCost": 18, "existence": {"CN": {"exist": True}}},
            {"stageId": "main_01-03", "zoneId": "main_1", "stageType": "MAIN", "code": "1-3", "apCost": 18, "existence": {"CN": {"exist": True}}},
            {"stageId": "unk_q7", "zoneId": "unknown_evt_zone", "stageType": "ACTIVITY", "code": "Q-7", "apCost": 18, "existence": {"CN": {"exist": True}}},
            {"stageId": "mini_m7", "zoneId": "act21mini_zone1", "stageType": "ACTIVITY", "code": "M-7", "apCost": 18, "existence": {"CN": {"exist": True}}},
            {"stageId": "act56side_low", "zoneId": "act56side_zone1", "stageType": "ACTIVITY", "code": "DS-3", "apCost": 21, "existence": {"CN": {"exist": True}}},
        ]
        matrix_raw = {
            "matrix": [
                {"stageId": "main_01-02", "itemId": "30073", "times": 2000, "quantity": 1600, "end": None},
                {"stageId": "unk_q7", "itemId": "30073", "times": 2000, "quantity": 1600, "end": None},
                {"stageId": "mini_m7", "itemId": "30073", "times": 2000, "quantity": 1600, "end": None},
                # DS-3 对 轻锰矿 仅 30% 掉率（< 50% 主产门槛），即使在 SideStory 里也不应给无限池折算
                {"stageId": "main_01-03", "itemId": "30083", "times": 2000, "quantity": 1600, "end": None},
                {"stageId": "act56side_low", "itemId": "30083", "times": 2000, "quantity": 600, "end": None},
            ]
        }
        ytl_raw = {
            "data": [
                {"stageId": "mini_m7", "stageType": "ACT_MINI", "spm": 6.0},
                {"stageId": "act56side_low", "stageType": "ACT", "spm": 7.0},
            ]
        }

        # 写入本地 SQLite KV 缓存，使引擎纯离线通过磁盘重算（无任何网络请求）
        self.st.put_kv("drops:penguin_items", json.dumps(items_raw, ensure_ascii=False))
        self.st.put_kv("drops:penguin_stages", json.dumps(stages_raw, ensure_ascii=False))
        self.st.put_kv("drops:penguin_zones", json.dumps(zones_raw, ensure_ascii=False))
        self.st.put_kv("drops:penguin_matrix", json.dumps(matrix_raw, ensure_ascii=False))
        self.st.put_kv("drops:yituliu_stage_info", json.dumps(ytl_raw, ensure_ascii=False))

        eng = drops.DropRateEngine(self.st, now_fn=lambda: clock[0])

        # 1) 活动结束前 60s：Q-7 与 1-2 同为 18 AP、80% 掉率；Q-7 资格未知、M-7 为 ACT_MINI，均不得虚加 18%
        res_before = await eng.query_material_drops_struct("扭转醇")
        self.assertTrue(res_before["ok"])
        by_code = {s["code"]: s for s in res_before["stages"]}
        self.assertIn("Q-7", by_code)
        self.assertIn("M-7", by_code)
        self.assertIn("1-2", by_code)
        self.assertFalse(by_code["Q-7"]["infinite_pool_eligible"])
        self.assertFalse(by_code["M-7"]["infinite_pool_eligible"])
        self.assertEqual(by_code["Q-7"]["efficiency"], by_code["1-2"]["efficiency"])
        self.assertEqual(by_code["M-7"]["efficiency"], by_code["1-2"]["efficiency"])
        self.assertFalse(any("无限池" in t for t in res_before["tips"]))

        # 2) SideStory 低于 50% 主产门槛的活动行同样不得获得无限池加成
        res_low = await eng.query_material_drops_struct("轻锰矿")
        low_by_code = {s["code"]: s for s in res_low["stages"]}
        if "DS-3" in low_by_code:
            self.assertFalse(low_by_code["DS-3"]["infinite_pool_eligible"])
            self.assertEqual(low_by_code["DS-3"]["infinite_pool_bonus_pct"], 0.0)

        # 3) 龙娘 R2 回归：同一引擎在 closeTime - 1ms、恰 closeTime、closeTime + 60s 三态精确判定（左闭右开）
        clock[0] = close_ts - 0.001
        res_just_before = await eng.query_material_drops_struct("扭转醇")
        self.assertIn("Q-7", [s["code"] for s in res_just_before["stages"]])

        clock[0] = close_ts
        res_exact = await eng.query_material_drops_struct("扭转醇")
        self.assertNotIn("Q-7", [s["code"] for s in res_exact["stages"]])
        self.assertIn("1-2", [s["code"] for s in res_exact["stages"]])

        clock[0] = close_ts + 60.0
        res_after = await eng.query_material_drops_struct("扭转醇")
        after_codes = [s["code"] for s in res_after["stages"]]
        self.assertNotIn("Q-7", after_codes)
        self.assertIn("1-2", after_codes)

    def test_fortune_determinism_and_gacha_soft_pity(self) -> None:
        f1 = fun.compute_daily_fortune("u100", "阿鲁博士", date_str="2026-12-03")
        f2 = fun.compute_daily_fortune("u100", "阿鲁博士", date_str="2026-12-03")
        f3 = fun.compute_daily_fortune("u200", "其他博士", date_str="2026-12-03")
        self.assertEqual(f1["score"], f2["score"])
        self.assertEqual(f1["lucky_operator"], f2["lucky_operator"])
        self.assertNotEqual((f1["score"], f1["lucky_operator"]), (f3["score"], f3["lucky_operator"]))

        # 将水位预设到 98 抽（下一抽 6★ 概率 = 2% + 49*2% = 100%），验证第 1 抽必出 6★ 且水位重置
        self.st.put_kv("gacha:user:doc1", json.dumps({"pity": 98, "total_pulls": 98, "six_count": 0, "five_count": 5, "best_ten_six": 0}))
        sim = fun.simulate_gacha_ten(self.st, "doc1", doctor_name="测试博士", rng=random.Random(42))
        self.assertEqual(sim["pulls"][0]["rarity"], 6)
        self.assertEqual(sim["pulls"][0]["hit_pity"], 99)
        self.assertGreaterEqual(sim["six_hits"], 1)
        stats = fun.get_gacha_stats(self.st, "doc1")
        self.assertEqual(stats["total_pulls"], 108)
        self.assertLess(stats["pity"], 10)

    def test_compare_struct_winner_logic(self) -> None:
        a = _sample_operator("维什戴尔", atk="920", cost="10→12")
        a["stats"]["block"] = "2→2→3"
        b = _sample_operator("银灰", atk="760", cost="18→20")
        b["stats"]["block"] = "2"
        cmp = fun.build_compare_struct(a, b)
        by_lbl = {r["label"]: r for r in cmp["rows"]}
        self.assertEqual(by_lbl["攻击力"]["winner"], "a")   # 攻击越高越好
        self.assertEqual(by_lbl["部署费用"]["winner"], "a")  # 12 < 20，费用越低越好
        self.assertEqual(by_lbl["阻挡数"]["winner"], "a")    # 3 > 2（取满精二终值）


class TestCardsAndPluginPipeline(unittest.IsolatedAsyncioTestCase):
    async def test_all_cards_render_bright_theme_and_skip_lowstar_e2(self) -> None:
        requested_files: list[str] = []

        class _FakePRTS:
            async def fetch_file_data_uris(self, names, *, thumb_width=120):
                requested_files.extend(names)
                return {n: f"data:image/png;base64,{_TINY_PNG_B64}" for n in names}, True

        fprts = _FakePRTS()
        # 1) 3★ 干员应跳过 _2.png 请求
        op3 = _sample_operator("克洛丝", stars=3)
        html_op3, _, _, _ = await cards.build_operator_card_html(fprts, op3, section="overview")  # type: ignore[arg-type]
        self.assertNotIn("头像_克洛丝_2.png", requested_files)
        self.assertNotIn("backdrop-filter:", html_op3)
        self.assertNotIn("drop-shadow(", html_op3)
        self.assertNotIn("text-shadow:", html_op3)
        self.assertNotIn("!important", html_op3)
        self.assertIn("hr-ico", html_op3)
        self.assertIn("data-pose='cheer'", html_op3)
        self.assertIn("data:image/webp;base64,", html_op3)

        # 2) skills 专卡与 overview 布局不同，materials 包含技能 Lv.2 至 Lv.7
        op6 = _sample_operator("维什戴尔", stars=6)
        html_sk, _, _, _ = await cards.build_operator_card_html(fprts, op6, section="skills")  # type: ignore[arg-type]
        html_mat, _, _, _ = await cards.build_operator_card_html(fprts, op6, section="materials")  # type: ignore[arg-type]
        self.assertIn("sk-banner", html_sk)
        self.assertIn("技能通用升级", html_mat)
        self.assertIn("data-pose='farm'", html_mat)

        # 3) 敌人卡渲染 core talent 与战术敬礼阿米娅
        en = {
            "name": "爱国者", "title": "爱国者", "index": "B1", "rank": "领袖",
            "stats": {"hp": "45000", "atk": "1800", "def": "2100", "res": "45"},
            "immunities": ["眩晕"], "talent": "全员士气高涨", "ability": "行军姿态", "skills": [],
        }
        html_en, _, _, _ = await cards.build_enemy_card_html(fprts, en)  # type: ignore[arg-type]
        self.assertIn("全员士气高涨", html_en)
        self.assertIn("data-pose='tactical'", html_en)

        # 4) 4 张全新王牌卡片均可无报错生成完整 HTML，并检验 6 动作彩色阿米娅、动态阿米娅页脚、无限池单一口径与全文零截断
        h_help, _, _ = cards.build_help_card_html()
        self.assertIn("/方舟 刷取", h_help)
        self.assertIn("/方舟 运势", h_help)
        self.assertIn("data-amiya='color'", h_help)
        self.assertIn("data-pose='wink'", h_help)
        self.assertIn("博士今天也要理智在线哦~", h_help)
        self.assertIn("企鹅物流", h_help)
        self.assertIn("明日方舟一图流", h_help)
        self.assertIn("PENGUIN STATS", h_help)

        h_drop, _, _, _ = await cards.build_drop_rate_card_html(fprts, {  # type: ignore[arg-type]
            "item": {"name": "固源岩组", "rarity": 3}, "est_ap": 22.5, "has_activity": True,
            "stages": [
                {"code": "DS-7", "zone_name": "星星不愿入睡", "ap_cost": 21, "is_activity": True, "infinite_pool_eligible": True, "efficiency": 116.6, "ap_per_item": 30.0, "drop_rate": 70.1, "spm": 7.04, "byproducts": []},
                {"code": "Q-7", "zone_name": "未知活动", "ap_cost": 18, "is_activity": True, "infinite_pool_eligible": False, "efficiency": 100.0, "ap_per_item": 22.5, "drop_rate": 80.0, "spm": 0.0, "byproducts": []},
            ],
            "craft": {"lmd": 200, "ingredients": [{"name": "固源岩", "count": 5}]},
            "tips": ["优先活动关"], "updated_at": "2026-12-04 08:00",
        })
        self.assertIn("DS-7", h_drop)
        self.assertIn("活动 UP", h_drop)
        self.assertIn("开放活动", h_drop)
        self.assertIn("无限池代币", h_drop)
        self.assertIn("data-amiya='color'", h_drop)

        # 无无限池资格的活动卡绝不伪造无限池文案
        h_drop_no_inf, _, _, _ = await cards.build_drop_rate_card_html(fprts, {  # type: ignore[arg-type]
            "item": {"name": "扭转醇", "rarity": 3}, "est_ap": 22.5, "has_activity": True,
            "stages": [
                {"code": "Q-7", "zone_name": "未知活动", "ap_cost": 18, "is_activity": True, "infinite_pool_eligible": False, "efficiency": 100.0, "ap_per_item": 22.5, "drop_rate": 80.0, "spm": 0.0, "byproducts": []},
            ],
            "tips": ["当前开放活动关 Q-7 正在进行中"], "updated_at": "2026-12-04 08:00",
        })
        self.assertIn("开放活动", h_drop_no_inf)
        self.assertNotIn("无限池", h_drop_no_inf)

        h_fort, _, _, _ = await cards.build_fortune_card_html(fprts, fun.compute_daily_fortune("u1", "博士"))  # type: ignore[arg-type]
        self.assertIn("罗德岛今日运势签", h_fort)
        self.assertIn("data-amiya='color'", h_fort)
        self.assertIn("data-pose='oracle'", h_fort)
        self.assertNotIn("#0f1b2d", h_fort)

        with tempfile.TemporaryDirectory() as td:
            st = store.WikiCacheStore(Path(td))
            sim = fun.simulate_gacha_ten(st, "u1", rng=random.Random(7))
        h_gc, _, _, _ = await cards.build_gacha_sim_card_html(fprts, sim)  # type: ignore[arg-type]
        self.assertIn("模拟十连寻访", h_gc)
        self.assertIn("data-amiya='color'", h_gc)
        self.assertIn("data-pose='sparkle'", h_gc)
        self.assertNotIn("#0f1b2d", h_gc)

        # 验证双栏对比卡完整保留超长技能全文不截断
        long_tail = "结尾关键效果完整保留测试标记999"
        op6_long = _sample_operator("维什戴尔", stars=6)
        op6_long["skills"][-1]["desc"] = "攻击范围大幅扩大，" * 10 + long_tail
        h_cmp, _, _, _ = await cards.build_compare_card_html(fprts, fun.build_compare_struct(op6_long, op3))  # type: ignore[arg-type]
        self.assertIn("VS", h_cmp)
        self.assertIn("data-amiya='color'", h_cmp)
        self.assertIn("data-pose='tactical'", h_cmp)
        self.assertIn(long_tail, h_cmp)
        self.assertNotIn("#0f1b2d", h_cmp)
        self.assertIn("#E6842A", h_cmp)
        self.assertIn("#4CC3FF", h_cmp)

    async def test_plugin_render_cache_single_flight_and_recruit_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = plugin.ArknightsWikiPlugin()
            cfg_obj = plugin.ArknightsWikiConfig()
            p._plugin_config_instance = cfg_obj
            p._config = cfg_obj
            render_calls = 0
            sent_texts: list[str] = []
            sent_images: list[str] = []

            class _RenderCap:
                def __init__(self, fail: bool = False):
                    self.fail = fail

                async def html2png(self, *args, **kwargs):
                    nonlocal render_calls
                    render_calls += 1
                    await asyncio.sleep(0.02)
                    if self.fail:
                        raise RuntimeError("renderer boom")
                    return {"image_base64": _TINY_PNG_B64}

            class _SendCap:
                async def text(self, txt, stream_id=""):
                    sent_texts.append(txt)
                    return True

                async def image(self, b64, stream_id=""):
                    sent_images.append(b64)
                    return True

            class _LogCap:
                def warning(self, *a, **kw): pass
                def info(self, *a, **kw): pass

            class _MsgCap:
                async def get_recent(self, stream_id, limit=5):
                    return [{"message_id": "m_prev", "user_id": "qq:12345", "time": time.time() - 5}]

                async def get_by_id(self, mid, stream_id="", include_binary_data=True):
                    if mid == "m_prev":
                        return {"message_segments": [{"type": "image", "binary_data_base64": "data:image/png;base64," + _TINY_PNG_B64}]}
                    return {}

            class _ChatCap:
                async def get_all_streams(self, platform="all_platforms"):
                    return [{"stream_id": "s1", "group_id": "g1", "platform": "qq", "group_name": "测试群"}]

            p._ctx = types.SimpleNamespace(
                render=_RenderCap(),
                send=_SendCap(),
                logger=_LogCap(),
                message=_MsgCap(),
                chat=_ChatCap(),
                paths=types.SimpleNamespace(data_dir=td),
            )
            p._build_services()

            # 1) 验证 Single-Flight 并发合并：3 个并发请求只调用 1 次 html2png
            async def _builder():
                return "<div class='card'>ok</div>", 680, 400, True

            r1, r2, r3 = await asyncio.gather(
                p._render_html_cached(cache_key=("op", "A"), html_builder=_builder),
                p._render_html_cached(cache_key=("op", "A"), html_builder=_builder),
                p._render_html_cached(cache_key=("op", "A"), html_builder=_builder),
            )
            self.assertEqual(r1, _TINY_PNG_B64)
            self.assertEqual((r1, r2, r3), (_TINY_PNG_B64, _TINY_PNG_B64, _TINY_PNG_B64))
            self.assertEqual(render_calls, 1)

            # 2) 验证 L2 磁盘 PNG 缓存：清空 L1 内存后仍直接命中磁盘，不重复调用 html2png！
            p._card_png.clear()
            r4 = await p._render_html_cached(cache_key=("op", "A"), html_builder=_builder)
            self.assertEqual(r4, _TINY_PNG_B64)
            self.assertEqual(render_calls, 1)

            # 3) 验证 _find_recruit_image 第 3 路（先发图 60s 内再 /公招）不再因缺失 _norm_token 崩溃
            img_ref = await p._find_recruit_image({"message": {"message_id": "m_cur"}}, "s1", "12345")
            self.assertTrue(img_ref.startswith("data:image/png;base64,"))

            # 4) 验证公招出图失败时自动降级纯文本（不再拦死返回“渲染失败”）
            async def _fake_recruit(tags):
                return {
                    "ok": True,
                    "tags": ["高级资深干员"],
                    "combos": [{"tags": ["高级资深干员"], "min_rarity": 6, "is_robot": False, "score": 60, "operators": [{"name": "银灰", "rarity": 6}]}],
                    "error": "",
                }

            p._prts.calculate_recruit_struct = _fake_recruit  # type: ignore[method-assign]
            p._ctx.render = _RenderCap(fail=True)
            p._card_png.clear()
            p._store.clear_all()
            ok, _, code = await p._send_recruit_card_or_text("s1", ["高资"], platform="qq")
            self.assertTrue(ok)
            self.assertEqual(code, 2)
            self.assertTrue(any("公开招募保底组合" in t and "银灰" in t for t in sent_texts))

            # 5) 验证活动提醒：hour >= target_hour 正常触发、走 platform='all_platforms' 且仅在发送成功时记重
            cfg_obj.reminder.enable_event_reminder = True
            cfg_obj.reminder.reminder_hour = 0  # 任何时刻都满足 >= 0
            cfg_obj.reminder.use_persona_tone = False
            cfg_obj.render.enable_cards = False

            async def _fake_events():
                now_ts = int(time.time())
                return {
                    "events": [{"name": "孤星复刻", "remain": "剩余 5小时", "period": "12.01-12.03", "is_soon": False, "is_long": False, "end_ts": now_ts + 3600 * 5}],
                    "gachas": [],
                }

            p._prts.get_current_events_struct = _fake_events  # type: ignore[method-assign]
            sent_texts.clear()
            await p._check_and_push_event_reminders()
            self.assertTrue(any("孤星复刻" in t for t in sent_texts))
            # 二次巡检已防重，不再重复推送
            sent_texts.clear()
            await p._check_and_push_event_reminders()
            self.assertEqual(sent_texts, [])

            # 6) 验证无参指令友好提示（/方舟 敌人、/方舟 刷取、/方舟 对比）
            sent_texts.clear()
            await p.cmd_wiki(stream_id="s1", group_id="g1", user_id="u1", platform="qq", matched_groups={"args": "敌人"})
            await p.cmd_wiki(stream_id="s1", group_id="g1", user_id="u1", platform="qq", matched_groups={"args": "刷取"})
            await p.cmd_wiki(stream_id="s1", group_id="g1", user_id="u1", platform="qq", matched_groups={"args": "对比 玛恩纳"})
            self.assertEqual(len(sent_texts), 3)
            self.assertTrue(all("用法：" in t for t in sent_texts))

            # 7) 龙娘 P2 回归：首个出图请求被取消时，不得连带取消同卡的后来等待者，且任务完成后应清理 _inflight_renders
            gate = asyncio.Event()
            started = asyncio.Event()

            class _SlowRender:
                async def html2png(self, *args, **kwargs):
                    started.set()
                    await gate.wait()
                    return {"image_base64": _TINY_PNG_B64}

            p._ctx.render = _SlowRender()
            p._card_png.clear()
            t1 = asyncio.create_task(p._render_html_cached(cache_key=("op", "SHIELD_TEST"), html_builder=_builder, disk_persist=False))
            await started.wait()
            t2 = asyncio.create_task(p._render_html_cached(cache_key=("op", "SHIELD_TEST"), html_builder=_builder, disk_persist=False))
            await asyncio.sleep(0)
            t1.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t1
            gate.set()
            res_t2 = await t2
            self.assertEqual(res_t2, _TINY_PNG_B64)
            await asyncio.sleep(0)
            self.assertNotIn(("op", "SHIELD_TEST"), p._inflight_renders)

            await p.on_unload()

    async def test_drops_card_same_minute_expiry_cache_invalidation(self) -> None:
        """龙娘 R2 回归：活动在某分钟第 30 秒结束，同分钟第 5 秒与第 35 秒刷材发卡不得复用旧 L1/L2 缓存。"""
        with tempfile.TemporaryDirectory() as td:
            p = plugin.ArknightsWikiPlugin()
            cfg_obj = plugin.ArknightsWikiConfig()
            p._plugin_config_instance = cfg_obj
            p._config = cfg_obj
            rendered_htmls: list[str] = []
            sent_images: list[str] = []

            class _CaptureRender:
                async def html2png(self, html_str, *args, **kwargs):
                    rendered_htmls.append(str(html_str))
                    return {"image_base64": _TINY_PNG_B64}

            class _SendCap:
                async def text(self, txt, stream_id=""):
                    return True

                async def image(self, b64, stream_id=""):
                    sent_images.append(b64)
                    return True

            class _LogCap:
                def warning(self, *a, **kw): pass
                def info(self, *a, **kw): pass

            p._ctx = types.SimpleNamespace(
                render=_CaptureRender(),
                send=_SendCap(),
                logger=_LogCap(),
                paths=types.SimpleNamespace(data_dir=td),
            )
            p._build_services()
            assert p._store is not None and p._prts is not None

            async def _fake_uris(names, *, thumb_width=120):
                return {n: f"data:image/png;base64,{_TINY_PNG_B64}" for n in names}, True

            p._prts.fetch_file_data_uris = _fake_uris  # type: ignore[method-assign]

            # 精确对齐到某一整分钟：第 5 秒开放、第 30 秒关闭、第 35 秒已结束（同一 updated_at 分钟）
            minute_start = 1_800_000_000.0 - (1_800_000_000.0 % 60.0)
            close_ts = minute_start + 30.0
            clock = [minute_start + 5.0]

            p._store.put_kv("drops:penguin_items", json.dumps([
                {"itemId": "30073", "name": "扭转醇", "rarity": 2, "itemType": "MATERIAL"},
            ], ensure_ascii=False))
            p._store.put_kv("drops:penguin_zones", json.dumps([
                {"zoneId": "main_1", "type": "MAINLINE", "zoneName": "主线", "existence": {"CN": {"exist": True}}},
                {
                    "zoneId": "act99side_zone1", "type": "ACTIVITY", "zoneName": "同分钟结束活动",
                    "existence": {"CN": {"exist": True, "openTime": int((minute_start - 3600) * 1000), "closeTime": int(close_ts * 1000)}},
                },
            ], ensure_ascii=False))
            p._store.put_kv("drops:penguin_stages", json.dumps([
                {"stageId": "main_01-02", "zoneId": "main_1", "stageType": "MAIN", "code": "1-2", "apCost": 18, "existence": {"CN": {"exist": True}}},
                {"stageId": "act99side_07", "zoneId": "act99side_zone1", "stageType": "ACTIVITY", "code": "Q-77", "apCost": 18, "existence": {"CN": {"exist": True}}},
            ], ensure_ascii=False))
            p._store.put_kv("drops:penguin_matrix", json.dumps({"matrix": [
                {"stageId": "main_01-02", "itemId": "30073", "times": 2000, "quantity": 1600, "end": None},
                {"stageId": "act99side_07", "itemId": "30073", "times": 2000, "quantity": 1700, "end": None},
            ]}, ensure_ascii=False))
            p._store.put_kv("drops:yituliu_stage_info", json.dumps({"data": []}, ensure_ascii=False))

            p._drops = drops.DropRateEngine(p._store, now_fn=lambda: clock[0])

            # 1) 同分钟第 5 秒：发卡成功，HTML 含活动关 Q-77
            ok1, _, _ = await p._send_drop_rate_card_or_text("s1", "扭转醇", platform="qq")
            self.assertTrue(ok1)
            self.assertEqual(len(rendered_htmls), 1)
            self.assertIn("Q-77", rendered_htmls[0])

            # 2) 同分钟第 35 秒（updated_at 分钟串完全一致）：必须绕过旧 L1/L2 缓存重新渲染，彻底去掉 Q-77！
            clock[0] = minute_start + 35.0
            d2 = await p._drops.query_material_drops_struct("扭转醇")
            self.assertNotIn("Q-77", [s["code"] for s in d2["stages"]])
            ok2, _, _ = await p._send_drop_rate_card_or_text("s1", "扭转醇", platform="qq")
            self.assertTrue(ok2)
            self.assertEqual(len(rendered_htmls), 2)
            self.assertNotIn("Q-77", rendered_htmls[1])
            self.assertIn("1-2", rendered_htmls[1])
            self.assertEqual(len(sent_images), 2)

            await p.on_unload()


if __name__ == "__main__":
    unittest.main(verbosity=2)
