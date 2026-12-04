<div align="center">
  <img src="https://fastly.jsdelivr.net/gh/Allure-Gui/maibot-arknights-wiki@main/assets/icon.png" width="76" alt="明日方舟wiki插件图标" />
  <h1>明日方舟wiki插件</h1>
  <p>适用于 <b>MaiBot（麦麦）</b> 的《明日方舟》PRTS Wiki 全能查询与群聊互动插件：低延迟黑话语境感知、「PRTS Night-Ops」4K 刀锋去雾黑曜战术终端 2x 高清卡片（内置分场景 6 动作高清 Q 版阿米娅贴纸、瑞士极简断点底线悬浮标与阿米娅暖心动态页脚）、企鹅物流×一图流材料刷取效率、公招半身像计算与截图识图、干员双栏对比、BOSS 天赋与机制、每日运势签、真实 50 抽软保底模拟十连、高清立绘直发与人设口吻活动到期提醒。</p>

  <p>
    <img src="https://img.shields.io/badge/Version-v0.4.0-F07C1E?style=for-the-badge&labelColor=132238" alt="Version v0.4.0" />
    <img src="https://img.shields.io/badge/MaiCore-1.4.6+-2EA66B?style=for-the-badge&labelColor=132238" alt="MaiCore 1.4.6+" />
    <img src="https://img.shields.io/badge/Data-PRTS%20%C3%97%20Penguin%20%C3%97%20Yituliu-1D8FE1?style=for-the-badge&labelColor=132238" alt="PRTS Penguin Yituliu" />
    <img src="https://img.shields.io/badge/License-MIT-D69414?style=for-the-badge&labelColor=132238" alt="MIT License" />
  </p>

  <p>
    <a href="https://github.com/Allure-Gui/maibot-arknights-wiki/releases">发行版下载</a>
    &nbsp;·&nbsp;
    <a href="https://github.com/Allure-Gui/maibot-arknights-wiki/blob/main/CHANGELOG.md">更新日志</a>
    &nbsp;·&nbsp;
    <a href="https://github.com/Allure-Gui/maibot-arknights-wiki/blob/main/config.example.toml">配置样例</a>
    &nbsp;·&nbsp;
    <a href="https://github.com/Allure-Gui/maibot-arknights-wiki/issues">问题反馈</a>
  </p>
</div>

<p align="center">
  <a href="https://fastly.jsdelivr.net/gh/Allure-Gui/maibot-arknights-wiki@main/assets/help-preview.png">
    <img src="https://fastly.jsdelivr.net/gh/Allure-Gui/maibot-arknights-wiki@main/assets/help-preview.png" alt="明日方舟wiki插件 · 指令手册" width="680" />
  </a>
  <br>
  <sub>点击图片可查看大图</sub>
</p>

---

## 核心功能

- **黑话语境感知与自定义昵称**
  - 群聊命中方舟黑话、干员或 BOSS 外号时，在当前轮次末尾注入简短临时参考（≤180 字），让麦麦用自然玩家口吻接梗聊天；不写入 `MaiBot.db`，不破坏提示词前缀缓存。
  - 内置双档防误触门控与 350+ 条核验词典；支持设置页配置与管理员 `/方舟 别名 添加` 群内热维护。
- **「PRTS Night-Ops」黑曜战术终端 2x 高清卡片与极速渲染引擎**
  - **鹰角工业风 × 可爱萌系融合**：4K 去雾纯黑曜点阵基底、瑞士网格断点底线悬浮标、精密刻度尺、四角十字准星、LED 分段进度条、多场景主题色、6 套分场景高清 Q 版阿米娅动作贴纸（Wink 挥手 / 元气握拳 / 捧源石刷本 / 笑眼举运势签 / 星星眼祈愿 / 认真战术敬礼）与 47 条阿米娅动态页脚叮嘱，且零 `backdrop-filter` / 零 `blur` / 零 `drop-shadow` / 零外链资源。
  - **全链路极速加速**：L1 内存真 LRU（64 张）+ L2 磁盘持久化渲染 PNG 缓存（跨重启毫秒级秒出）+ Single-Flight 并发合并 + 12 并发静态 CDN + SQLite 单事务批量落盘 + 启动后后台静默预热。
  - **干员档案 · 专三技能专卡 · 模组 · 材料与精确总账**：支持 `精一/精二`、`技能 Lv.2 至 Lv.7`、`专一/专二/专三`、`X/Y/Δ模` 与模组等级精确筛选，发图后默认直接结束本轮，不追加冗余文字。
  - **材料刷取效率推荐（企鹅物流 × 一图流）**：`/方舟 刷取 <材料>`（支持大土块、海胆、薯条、半自动溶剂等黑话与错字），融合当期开放活动 UP 关与自洽等效理智估值，查紫/金高阶材料自动联动加工站合成配方与核心下位材料刷取关。
  - **公开招募半身像卡片 & 截图识图**：支持手打词条、带图发 `/公招`、回复截图或先发图 60 秒内发 `/公招`；支持口语词条纠错、互斥稀有度过滤、1★ 小车 `3:50` 精准高亮与冗余超集组合去重，出图失败无缝降级纯文本。
  - **BOSS / 敌人档案卡片**：完整呈现多级链式继承四维、动态控制免疫、**核心天赋（Talent）**、姿态机制与技能详情，支持 `满级/最高/突袭` 等自然级别词。
  - **干员双栏战术对比**：`/方舟 对比 <干员A> <干员B>` 并发查询两位干员，双向进度条直观高亮胜出数值与差值，并排速览天赋、技能与模组。
- **趣味人性化互动与定时提醒**
  - **罗德岛今日运势签**：`/方舟 运势` 为每位博士每日生成恒定御守风运势签卡（幸运指数、今日宜忌、值班幸运干员头像祝福、幸运公招词条与工作日小贴士）。
  - **真实水位模拟十连寻访**：`/方舟 十连` 严格还原 6★ 2% 基础出率与 50 抽起每抽 +2% 官方软保底，联动 PRTS 实时干员池，个人水位持久化在本地 SQLite（`/方舟 水位` 查看欧非统计，清理缓存不丢水位）。
  - **高清立绘直发 & 干员语音/档案**：`/立绘` 默认 1600px 且原图 ≤3.5MB 直出无损原图；`/方舟 语音` 与 `/方舟 档案` 均支持卡片图与文本降级。
  - **当期寻访卡池 & 活动海报 + 人设口吻到期提醒**：开启 `[reminder]` 后按设定时间起自动提醒即将结束的活动与卡池，支持麦麦自然人设口吻温馨播报（失败无缝退回标准模板），严格按回执防重不漏推。
- **范围控制与多平台兼容**
  - 支持群聊/私聊总开关与黑白名单（覆盖 Hook、Tool、指令与定时提醒），兼容 Telegram 父群/话题名单；QQ 官方消息自动去外链，本地控制台自动降级纯文本。

---

## 指令速查

| 指令 | 说明 | 示例 |
| --- | --- | --- |
| `/方舟帮助` | 发送 Night-Ops 黑曜战术终端指令手册图（`/方舟` 或 `/方舟 帮助` 均可） | `/方舟帮助` |
| `/方舟 干员 [板块]` | 查总览 · 技能 · 模组 · 材料 · 档案（别名 `/prts`、`/ark`） | `/方舟 ew 模组` |
| `/方舟 刷取 材料名` | 企鹅物流 × 一图流材料刷取效率与合成推荐（别名 `掉率/刷材料`） | `/方舟 刷取 固源岩组` |
| `/公招 词条 或 附图` | 算公招保底半身像卡；支持带图、回复或先发图 60s 内识图 | `/公招 资深 控场` |
| `/方舟 敌人 名称 [级别]` | 查 BOSS / 敌人数值、天赋、免疫与机制（支持 `满级/突袭`） | `/方舟 敌人 爱国者 满级` |
| `/方舟 对比 干员A 干员B` | 两位干员满级面板、天赋技能与模组双栏对比 | `/方舟 对比 玛恩纳 银灰` |
| `/方舟 总计 干员 [范围]` | 精二 / 专一至专三 / X·Y·Δ模 一键材料总账 | `/方舟 总计 维什戴尔 精二 三技能专二` |
| `/立绘 干员 [版本]` | 发高清精二 · 初始 · 皮肤或查看列表（别名 `/ak图`） | `/立绘 水陈 列表` |
| `/方舟 运势` | 抽取罗德岛今日战术运势签与宜忌（别名 `今日宜忌/抽签`） | `/方舟 运势` |
| `/方舟 十连 [卡池]` | 真实 50 抽软保底模拟十连寻访（`/方舟 水位` 查统计） | `/方舟 十连` |
| `/方舟 卡池` / `活动` | 查看国服当期寻访卡池与活动官方海报图 | `/方舟 卡池` |
| `/方舟 语音 干员 [词]` | 查干员中文台词彩蛋（仅文字，不含语音） | `/方舟 语音 叔叔 戳一戳` |
| `/方舟 别名 [列表\|增删]` | 查看或热增删自定义黑话（增删限管理员） | `/方舟 别名 添加 牢猫 凯尔希` |
| `/方舟 缓存` / `清理缓存` | 查看或清空本地缓存（清理保留寻访水位，群聊限管理员） | `/方舟 缓存` |

> 日常聊天无需输入斜杠指令，直接问「ew 模组开哪个」「固源岩组在哪刷最划算」「玛恩纳和银灰对比」「今天抽卡运势怎么样」即可自动响应。

---

## 安装与配置

1. **市场安装（推荐）**：在麦麦插件市场搜索「明日方舟wiki插件」并安装对应兼容版本。
2. **手动安装**：从 [GitHub Releases](https://github.com/Allure-Gui/maibot-arknights-wiki/releases) 下载对应标签的源码包，解压至 MaiBot 的 `plugins/arknights_wiki/`，确保 `_manifest.json` 与 `plugin.py` 位于该目录根部。
3. **主要配置项**（完整示例见 [`config.example.toml`](https://github.com/Allure-Gui/maibot-arknights-wiki/blob/main/config.example.toml)）：
   - **生效范围与黑白名单**（`[scope]`）：控制群聊/私聊开关及「不限制 / 仅白名单 / 排除黑名单」。
   - **卡片图渲染与加速**（`[render]`）：可开关卡片图、调节 2x 倍率、启停 L2 磁盘持久化渲染缓存与发图后阻断追评。
   - **活动到期提醒**（`[reminder]`）：默认关闭，可按需开启并设置提醒起始小时（默认 `9`）、提前时长（默认 `24` 小时）、是否含卡池与是否启用麦麦自然人设口吻。
   - **自定义黑话与管理员权限**（`[glossary]` / `[commands].admin_users`）：按行填写 `外号=干员名` 优先覆盖内置词典。

---

## 开源协议与数据来源声明

- **插件代码**：本仓库全部代码采用 [MIT License](https://github.com/Allure-Gui/maibot-arknights-wiki/blob/main/LICENSE) 开源，**不包含**任何游戏解包文件、立绘图片、Wiki 快照或预置数据库。
- **游戏版权**：《明日方舟》相关角色立绘、设定与文本版权归 **上海鹰角网络科技有限公司** 及其关联公司所有，本插件仅供爱好者学习与非商业交流使用。
- **数据来源署名**：
  - 干员/敌人资料、立绘图标、公招池、活动与卡池来自 [PRTS Wiki](https://prts.wiki)，遵循 **CC BY-NC-SA 4.0（署名-非商业性使用-相同方式共享）** 协议；
  - 关卡掉落矩阵统计来自 [企鹅物流数据统计 (Penguin Statistics)](https://penguin-stats.cn/)；
  - 关卡速度（SPM）与镜像矩阵参考 [明日方舟一图流 (Ark Yituliu)](https://ark.yituliu.cn/)。
