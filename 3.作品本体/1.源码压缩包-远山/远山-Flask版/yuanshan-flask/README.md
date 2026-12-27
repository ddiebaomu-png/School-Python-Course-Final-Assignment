# 远山 · 国内旅行指南（Flask + SQLite 版）

18 处国内名胜的检索站点：图集、数据表、两处对比、经纬度地图、想去清单与门票估算，
外加一页「预约与闭馆」速查（七处最常约不到的景区，放票渠道与官方入口）。
纯 Python 后端（Flask）+ 单文件 SQLite 数据库，前端是原生 HTML/CSS/JS，没有构建步骤。

## 运行

```bash
cd yuanshan-flask
pip install -r requirements.txt
python app.py                 # 浏览器打开 http://127.0.0.1:5000
python app.py --port 8000     # 换端口
python app.py --debug         # 改代码自动重载
python app.py --reset         # 删除 instance/yuanshan.db 并按 data.py 重建
```

首次启动会自动建表、写入 18 条记录，不需要手动导入。

## 目录

```
yuanshan-flask/
├── app.py               # 路由 + 数据库读写（约 260 行，单文件即可读完）
├── data.py              # 18 处景点的原始数据，也是数据库的唯一数据源
├── requirements.txt
├── instance/
│   └── yuanshan.db      # 首次运行生成（可删，删了会重建）
├── templates/
│   └── index.html       # 页面结构，图集由 Jinja 循环渲染
└── static/
    ├── style.css        # 全部样式（暖白纸感 + 赤陶/橄榄，无蓝色）
    └── app.js           # 交互：搜索、四视图、对比、清单、地图
```

## 数据库结构

表 `spots`，一行一处景点：

| 列 | 含义 |
| --- | --- |
| `ord` | 从北到南的排序号，也是数据表的 `#` 列 |
| `name` / `region` / `loc` | 名称 / 大区（华北…西北）/ 所在地 |
| `type` / `level` | 类型（山岳、宫殿建筑群…）/ 等级（5A、世界遗产…） |
| `price` / `price_num` | 门票的文字说明 / 用于预算求和的成人全票价（免费为 0） |
| `hours` / `best` | 开放时间 / 最佳季节 |
| `whc` | 列入世界遗产的年份，0 表示不是世界遗产 |
| `scale` | 体量，如「占地 72 万 m² · 藏品 186 万余件」 |
| `intro` / `tips` | 一段介绍 / 三条实用提醒（`tips` 存 JSON 数组） |
| `src` / `url` | 数据出处名称 / 官方页面链接 |
| `img` / `alt` | 图片地址 / 图片说明 |
| `lon` / `lat` / `label_pos` / `dx` / `dy` | 经纬度与散点图标签位置微调 |
| `haystack` | 上述字段拼成的小写检索文本，搜索直接 `LIKE` 它 |

搜索是 SQL 里做的：多个关键词按空格拆开，逐个 `LIKE` 取交集（AND），并和大区筛选叠加。

## 联网

档案里的「今日天气 · 日出日落」是实时数据，走 [Open-Meteo](https://open-meteo.com/) 的公开接口（免费、免密钥），按每处景点的经纬度查询：

- 后端 `/api/weather/<景点名>`：先看 SQLite 表 `weather` 的缓存（30 分钟），过期再联网；联网失败时只要有旧数据就照用并标注「离线缓存」，完全没有数据才返回 `ok: false`。
- 前端超时 9 秒兜底，取不到只影响档案里那一行，票价、时间等档案内容不受影响。
- 没有密钥、没有额外依赖：只用 `urllib` 与标准库。断网时整站其余功能照常可用。

## 交互与快捷键

- 档案层（点任意图块打开）：`←` `→` 换一处、`Esc` 关闭、「复制要点」把名称/地点/门票/时间写进剪贴板。
- 全站：`/` 跳到名胜区并聚焦搜索框、`L` 开关「我的清单」抽屉、`Esc` 关浮层。
- 打印（浏览器 Ctrl/⌘ + P）会自动隐藏导航、浮层与图集工具条，档案与数据表可直接出纸。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 页面，首屏数据由服务端从数据库查出后注入 |
| GET | `/api/spots?q=&region=` | 搜索/筛选，返回 `{count, items:[...]}` |
| GET | `/api/spots/<名称>` | 单处景点档案，不存在返回 404 |
| GET | `/api/compare?a=&b=` | 两处景点，用于对比视图 |
| GET | `/api/quote?names=故宫,泰山&people=2` | 清单预算：每人合计、总价 |
| GET | `/api/export.csv?q=&region=` | 当前筛选结果导出 CSV（带 BOM，Excel 直接打开） |
| GET | `/api/regions` | 各大区数量统计 |

示例：

```bash
curl "http://127.0.0.1:5000/api/spots?q=世界遗产"      # 11 条
curl "http://127.0.0.1:5000/api/quote?names=故宫,慕田峪长城&people=2"
```

中文参数在浏览器里会自动百分号编码；命令行测试时可以用 `curl --get --data-urlencode "q=世界遗产"`。

## 前端哪些地方走后端

- 图集、数据表、地图的过滤与高亮：每次改动搜索词或大区，都请求 `/api/spots`，按返回的名称集合显示。
- 对比视图：请求 `/api/compare`（失败时退回页面里已有的数据）。
- 导出 CSV：直接跳转 `/api/export.csv`，由后端按当前筛选条件生成。
- 清单预算：门票价存在 `priceNum`，加总在浏览器里即时算，切换人数不用等网络。

## 数据来源

门票、开放时间、限流与预约规则取自景区官网与地方政府 2025—2026 年公告，逐条核对：

- 故宫博物院 <https://www.dpm.org.cn/>
- 黄山风景区管委会 <https://hsgwh.huangshan.gov.cn/>
- 九寨沟风景名胜区管理局 <https://www.jzg.gov.cn/>
- 布达拉宫 <https://www.potalapalace.cn/>
- 敦煌研究院 · 莫高窟 <https://www.dha.ac.cn/skxl/mgk.htm>
- 张掖市发改委票价公告 <https://www.zhangye.gov.cn/fgw/dzdt/tzgg/202507/t20250711_1426087_ghb.html>
- 喀纳斯景区管委会 <https://www.kns.gov.cn/>
- 青海湖景区保护利用管理局 <https://qhh.qinghai.gov.cn/>

价格与时间会变，页面和 CSV 里都保留了出处链接，出行前请再看一眼官方当日公告。

## 加一处景点

1. 在 `data.py` 的 `SPOTS` 里追加一条（字段照抄现有记录，`priceNum` 填成人全票价，`whc` 填世界遗产年份或 0）。
2. `python app.py --reset` —— 数据库按新数据重建，页面、地图、CSV 会一起更新。

## 限制

- 用的是 Flask 自带的开发服务器，只适合本机/内网使用；要对外部署请套 gunicorn 或 waitress。
- 图片托管在 `media.doubao.com`，离线环境下图集会显示为灰块，文字与数据不受影响。
- 没有登录、后台和写接口，数据只读，改数据走 `data.py`。
