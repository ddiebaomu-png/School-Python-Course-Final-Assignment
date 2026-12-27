# -*- coding: utf-8 -*-
"""远山 · 国内旅行指南 —— 纯 Python 单文件版（Flask + SQLite）

只依赖 Flask：数据、页面、样式、脚本全部内嵌在本文件里，没有 templates/ 与 static/ 目录。

运行（不需要提前 pip install，缺 Flask 会自动装一次）：
    python 远山-纯Python单文件版.py              # 自动开浏览器，默认 http://127.0.0.1:5000
    python 远山-纯Python单文件版.py --port 8000  # 换端口；端口被占用会自动往后顺延
    python 远山-纯Python单文件版.py --host 0.0.0.0   # 局域网/手机同看
    python 远山-纯Python单文件版.py --no-browser # 不自动打开浏览器
    python 远山-纯Python单文件版.py --reset      # 删掉旧库，按内嵌数据重建
    python 远山-纯Python单文件版.py --json       # 把 18 条数据导出成 spots.json，不启动服务

数据库：脚本同级目录下的 yuanshan.db（首次运行自动创建并写入 18 条景点）。
接口与多文件版一致：/api/spots、/api/spots/<名称>、/api/compare、/api/quote、/api/export.csv、/api/regions
"""

import argparse
import csv
import importlib
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import quote, urlencode


def ensure_flask():
    """没装 Flask 就自动装一次；装不上给出可直接复制的命令，而不是一屏 traceback。"""
    try:
        importlib.import_module("flask")
        return
    except ModuleNotFoundError:
        pass

    print("检测到当前 Python 缺少 Flask，正在自动安装（只需一次，约十几秒）……")
    pip_cmd = [sys.executable, "-m", "pip", "install", "flask>=3.0", "--quiet"]
    attempts = [pip_cmd, pip_cmd + ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"]]
    for cmd in attempts:
        try:
            subprocess.check_call(cmd)
            importlib.invalidate_caches()
            importlib.import_module("flask")
            print("Flask 安装完成。")
            return
        except Exception as exc:  # noqa: BLE001
            print("  这次没装成：%s" % exc)
    sys.exit(
        "自动安装 Flask 失败，请手动执行这一句后重试：\n"
        '    "%s" -m pip install flask -i https://pypi.tuna.tsinghua.edu.cn/simple\n'
        "（不想装任何东西的话，直接用同目录的 远山·国内旅行指南.html，双击就能看。）" % sys.executable
    )


ensure_flask()

from flask import Flask, abort, jsonify, render_template_string, request, Response  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "yuanshan.db"

# ---------------------------------------------------------------- 数据（真实票务与开放时间）

SPOTS = [
    {
        'name': '故宫',
        'region': '华北',
        'loc': '北京 · 东城',
        'type': '宫殿建筑群',
        'level': '5A · 全国重点文物保护单位',
        'price': '旺季 60 · 淡季 40',
        'priceNum': 60,
        'hours': '8:30—17:00（旺季，16:00 停止入馆）· 8:30—16:30（淡季）；周一闭馆',
        'best': '4—5 月、9—10 月',
        'whc': 1987,
        'scale': '占地 72 万 m² · 藏品 186 万余件',
        'intro': '明清两代皇宫，1420 年建成，占地 72 万平方米，是中国现存规模最大、保存最完整的木结构宫殿建筑群。午门进、神武门出，中轴线自太和殿一路向北；186 万余件藏品分藏院内各馆，珍宝馆与钟表馆需要单独购票。',
        'tips': [
            '门票提前 7 日 20:00 在「故宫博物院」小程序放量，当日限流 4 万人。',
            '单向参观：午门进、神武门出，寄存行李也在午门，别指望返回取。',
            '珍宝馆、钟表馆各 10 元，两个馆都值得留出半小时。',
        ],
        'src': '故宫博物院 · 票务信息',
        'url': 'https://www.dpm.org.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/M4Odba5QQo8QuHxoTwMcyeVtnzb',
        'alt': '故宫太和殿前的广场与蓝天',
        'lon': 116.39,
        'lat': 39.92,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '慕田峪长城',
        'region': '华北',
        'loc': '北京 · 怀柔',
        'type': '长城段落',
        'level': '世界文化遗产 · 全国重点文物保护单位',
        'price': '45（摆渡车 15 · 缆车往返 140）',
        'priceNum': 45,
        'hours': '旺季（3/16—11/15）7:30—18:00，周末至 18:30；淡季 8:00—17:30',
        'best': '10 月中—11 月初',
        'whc': 1987,
        'scale': '开放段约 5.4 公里 · 敌楼 20 余座',
        'intro': '明长城保存较好的一段，距北京城区约 70 公里。城墙沿山脊起伏五公里余，正关台、大角楼与二十余座敌楼依次排开；秋季层林与城砖同色，是北京最上镜的一段长城，也是人流远少于八达岭的选择。',
        'tips': [
            '门票不含摆渡车，停车场到检票口还有约 3 公里，15 元建议买。',
            '缆车到 14 号敌楼附近，往 20 号方向走人少、视野更开阔。',
            '淡季 8:00 才开门，想看日出要提前算好上山时间。',
        ],
        'src': '慕田峪长城官网',
        'url': 'http://www.mutianyugreatwall.com/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/R6Tnb3E25ofaOkxDzS5czlGOnH9',
        'alt': '秋日山脊上蜿蜒的慕田峪长城',
        'lon': 116.56,
        'lat': 40.43,
        'pos': 'a',
        'dx': -10.0,
        'dy': -14.0,
    },
    {
        'name': '平遥古城',
        'region': '华北',
        'loc': '山西 · 晋中',
        'type': '古城',
        'level': '5A · 世界文化遗产',
        'price': '进城免费 · 通票 125',
        'priceNum': 125,
        'hours': '8:00—18:30（自 2025 年 4 月起统一）',
        'best': '9—10 月',
        'whc': 1997,
        'scale': '城墙内 2.25 km² · 6 座城门',
        'intro': '始建于西周，现存城墙为明洪武三年（1370 年）重筑，2.25 平方公里的城墙内保留着票号、镖局、县衙与成片民居，是中国现存最完整的明清县城之一。1997 年以「平遥古城」列入世界文化遗产。',
        'tips': [
            '通票 125 元含 22 处景点、3 日内有效；只在城里逛街不必买票。',
            '双林寺（35 元）、镇国寺（25 元）在城外，彩塑与五代木构是精华。',
            '节假日人流集中在南大街，早上 8 点前进城最清净。',
        ],
        'src': '山西省文化和旅游厅',
        'url': 'https://wlt.shanxi.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/VOt5bRaTsoXcYxxfpUCcCIxrnSb',
        'alt': '俯瞰平遥古城的城墙与连片灰瓦屋顶',
        'lon': 112.17,
        'lat': 37.19,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '泰山',
        'region': '华东',
        'loc': '山东 · 泰安',
        'type': '山岳',
        'level': '5A · 世界文化与自然双遗产',
        'price': '115（3 日内有效，含岱庙）',
        'priceNum': 115,
        'hours': '红门 24 小时开放 · 索道约 6:30—18:30',
        'best': '4—6 月、9—10 月',
        'whc': 1987,
        'scale': '主峰 1532.7 米 · 台阶 6000 余级',
        'intro': '五岳之首，主峰玉皇顶海拔 1532.7 米。自秦皇汉武起历代封禅，红门—中天门—南天门一路六千余级台阶，岱庙、经石峪、唐摩崖沿山分布。1987 年，泰山成为中国第一个世界文化与自然双遗产。',
        'tips': [
            '门票 115 元三日内有效、含岱庙；学生票 57 元。',
            '中天门索道单程 100 元，天外村—中天门专线车 40 元。',
            '夜爬看日出要带头灯和防风外套，山顶常年比山下低 10℃ 以上。',
        ],
        'src': '泰山景区 / 泰安市人民政府',
        'url': 'https://www.taishan.com/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/ORJPb7fOMoQqwtxEjTGcCEn1nCh',
        'alt': '泰山玉皇顶下的云海日出',
        'lon': 117.13,
        'lat': 36.19,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '黄山',
        'region': '华东',
        'loc': '安徽 · 黄山',
        'type': '山岳',
        'level': '5A · 世界文化与自然双遗产',
        'price': '平旺季 190 · 冬游 150',
        'priceNum': 190,
        'hours': '周一至周五 7:00—17:00 · 周末 6:30—17:30（15:00 停止徒步上山）',
        'best': '4—5 月、10—11 月',
        'whc': 1990,
        'scale': '景区 160.6 km² · 主峰莲花峰 1864 米',
        'intro': '以奇松、怪石、云海、温泉、冬雪「五绝」闻名，莲花峰 1864 米为最高点。景区 160.6 平方公里，迎客松、光明顶、西海大峡谷构成经典环线。1990 年列入世界文化与自然双遗产。',
        'tips': [
            '索道单程另计：玉屏 90 元，云谷、太平 80 元，西海缆车 100 元。',
            '实名分时预约，只在「黄山旅游官方平台」小程序售票，现场不卖。',
            '15:00 后徒步登山检票口只出不进，赶不上就改坐索道。',
        ],
        'src': '黄山风景区管理委员会',
        'url': 'https://hsgwh.huangshan.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/ITixbKtXsoDY7RxVUoTcsasnnqg',
        'alt': '黄山光明顶云海与奇松',
        'lon': 118.16,
        'lat': 30.13,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '上海外滩',
        'region': '华东',
        'loc': '上海 · 黄浦',
        'type': '历史建筑群 / 滨水岸线',
        'level': '全国重点文物保护单位 · 国家级历史文化街区',
        'price': '免费',
        'priceNum': 0,
        'hours': '全天开放（观景平台）',
        'best': '3—5 月、10—11 月；日落前后',
        'whc': 0,
        'scale': '岸线 1.3 公里 · 建筑 27 栋',
        'intro': '黄浦江西岸 1.3 公里的滨江地带，27 栋近代建筑自中山东一路 1 号排到黄浦路 15 号，涵盖新古典、装饰艺术等风格，被称作「万国建筑博览」。1996 年整体列为全国重点文物保护单位，也是上海唯一的国家级历史文化街区。',
        'tips': [
            '外滩本身不收费，个别大楼（如外滩 12 号）需单独预约进入。',
            '日落后半小时建筑灯光与天空亮度最平衡，比纯夜景更好拍。',
            '节假日 18:00—21:00 观景台人流管制，从北往南走更顺。',
        ],
        'src': '上海市黄浦区人民政府 · 外滩建筑群',
        'url': 'https://www.shhuangpu.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/TLe3bZKRuoeTMJxGl1YcX15Mn5d',
        'alt': '落日时分的外滩万国建筑群与黄浦江',
        'lon': 121.49,
        'lat': 31.24,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '福建土楼',
        'region': '华东',
        'loc': '福建 · 漳州',
        'type': '民居建筑群',
        'level': '5A · 世界文化遗产',
        'price': '90（含裕昌楼、塔下村，2 日有效）',
        'priceNum': 90,
        'hours': '观景台 7:30—17:30（景区全天）',
        'best': '3—5 月、9—11 月',
        'whc': 2008,
        'scale': '田螺坑「四菜一汤」五座土楼 · 福建现存土楼 3000 余座',
        'intro': '南靖书洋镇的山坳里，一座方楼与四座圆楼依山错落，被叫作「四菜一汤」。2008 年作为「福建土楼」的组成部分列入世界文化遗产。夯土墙厚逾一米，一楼厨房、二楼粮仓、三四楼住人，是客家聚族而居的活态样本。',
        'tips': [
            '90 元是 A 线联票（田螺坑＋裕昌楼＋塔下村），2 日内有效，别重复买。',
            '上观景台必须验票，进村古道本身免费。',
            '景区摆渡车 15 元/人，各点之间距离不短，赶时间就买。',
        ],
        'src': '福建土楼（南靖）景区 / 漳州市文旅局',
        'url': 'https://zhangzhou.bendibao.com/tour/14909.shtm',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/CNGdbOgDYozspGxNAbxcM6lnnwo',
        'alt': '田螺坑土楼群航拍，圆形土楼与梯田',
        'lon': 117.06,
        'lat': 24.6,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '张家界',
        'region': '华中',
        'loc': '湖南 · 武陵源',
        'type': '砂岩峰林',
        'level': '5A · 世界自然遗产',
        'price': '景车联票 236 · 单门票 165（4 日有效）',
        'priceNum': 165,
        'hours': '门票站 7:00—17:00（旺季闭园 18:00）',
        'best': '4—6 月、9—11 月',
        'whc': 1992,
        'scale': '世界遗产地 264 km² · 峰柱 3000 余座',
        'intro': '三千余座石英砂岩峰柱拔地而起，金鞭溪、袁家界、天子山各自成景，也是中国第一个国家森林公园所在地。1992 年武陵源列入世界自然遗产；门票连续 4 日有效，可反复进出。',
        'tips': [
            '环保车是刚需，236 元景车联票比 165 元单门票更实用。',
            '百龙天梯单程 65 元、天子山索道 72 元、杨家界索道 76 元，另计。',
            '首次入园刷身份证＋人脸，再次入园要在「张家界旅游小助手」重新预约。',
        ],
        'src': '张家界市武陵源区人民政府 / 张管局',
        'url': 'https://www.hunantoday.cn/news/xhn/202609/33874489.html',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/XfT2bDlPMooDckxYlt2cXEXon7e',
        'alt': '云雾中的张家界天门山峰林',
        'lon': 110.47,
        'lat': 29.32,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '桂林漓江',
        'region': '华南',
        'loc': '广西 · 桂林',
        'type': '河流 / 喀斯特',
        'level': '5A · 世界自然遗产（中国南方喀斯特二期）',
        'price': '三星船 215 · 四星船 360（含景区门票 54）',
        'priceNum': 215,
        'hours': '8:00—18:00（游船上午 9—12 点发船）',
        'best': '4—10 月；3—4 月烟雨',
        'whc': 2014,
        'scale': '水路 83 公里 · 兴坪—杨堤为精华段',
        'intro': '从桂林到阳朔 83 公里，两岸峰林倒映水中，20 元人民币背面的取景地就在兴坪。2014 年以「中国南方喀斯特」二期列入世界自然遗产。三星、四星游船每天上午分别从磨盘山、竹江码头发船，全程约 4 小时。',
        'tips': [
            '船票含 54 元景区门票，三星 215、四星 360，均为单程、不含返程车。',
            '船上中餐三星另收 30 元，四星含自助餐。',
            '枯水期（12—2 月）部分班次改从杨堤起航，订票时确认上船码头。',
        ],
        'src': '桂林漓江景区官网 / 阳朔县漓江景区管理公司',
        'url': 'https://www.liriver.com.cn/mobile/article/lyfw.pwxx',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/M6cybKRrRozhAqxTfq0cKCcAn1g',
        'alt': '漓江晨雾中的喀斯特山峰与竹筏',
        'lon': 110.29,
        'lat': 25.27,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '三亚亚龙湾',
        'region': '华南',
        'loc': '海南 · 三亚',
        'type': '海湾',
        'level': '国家级旅游度假区',
        'price': '沙滩免费 · 森林公园 140—158（含游览车）',
        'priceNum': 0,
        'hours': '沙滩全天 · 森林公园约 7:30—17:30',
        'best': '11—4 月',
        'whc': 0,
        'scale': '岸线约 7 公里 · 年平均水温 25℃',
        'intro': '三面青山一面向海，7 公里月牙形沙滩沙白水清，是国家旅游度假区里最早成名的一处。湾内沙滩免费开放；北侧山上的热带天堂森林公园可俯瞰整个湾区，也是《非诚勿扰 2》的取景地。',
        'tips': [
            '沙滩不收费，遮阳伞与躺椅按小时另收，用之前问清单价。',
            '森林公园 5—9 月 90＋50、10—4 月 108＋50；16:00 关闭登山道。',
            '湾东侧水下能见度最好，浮潜与潜水项目集中在那里。',
        ],
        'src': '亚龙湾国家级旅游度假区 / 景区票价公告',
        'url': 'http://www.ylwpark.com/notices/ticket.html',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/H2VEbJaYroiaqRxwZDpcx5QMnsh',
        'alt': '亚龙湾沙滩上的椰树与日落',
        'lon': 109.64,
        'lat': 18.23,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '九寨沟',
        'region': '西南',
        'loc': '四川 · 阿坝',
        'type': '高山湖泊 / 钙华',
        'level': '5A · 世界自然遗产 · 世界生物圈保护区',
        'price': '旺季 190 ＋ 观光车 90 · 淡季 80 ＋ 80',
        'priceNum': 190,
        'hours': '旺季 7:30—18:00（14:00 停止入园）· 淡季 8:30—18:00',
        'best': '10 月中下旬',
        'whc': 1992,
        'scale': '景区 651 km² · 海子 100 余个',
        'intro': 'Y 字形三条沟谷里分布着 100 余个钙华湖泊，五花海、长海、诺日朗瀑布层层跌水。1992 年列入世界自然遗产，也是世界生物圈保护区；观光车加栈道的体系，让一天走完三条沟成为可能。',
        'tips': [
            '门票与观光车票当日有效，第二天再进要重新买。',
            '旺季日限 4.1 万人，务必在「九寨沟」公众号或阿坝旅游网提前预约。',
            '观光车先送到长海或原始森林，从上往下走，不折返。',
        ],
        'src': '九寨沟风景名胜区管理局',
        'url': 'https://www.jzg.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/BsbVbZ8Ano0sD0xO2dGcrOXNnIb',
        'alt': '九寨沟五花海的湖水与水底沉木',
        'lon': 103.92,
        'lat': 33.26,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '稻城亚丁',
        'region': '西南',
        'loc': '四川 · 甘孜',
        'type': '雪山 / 高原湖泊',
        'level': '5A · 国家级自然保护区',
        'price': '旺季 146 ＋ 观光车 120 · 淡季 120',
        'priceNum': 146,
        'hours': '7:00—16:40（售票）· 冬季 8:20—15:50',
        'best': '9 月下旬—10 月',
        'whc': 0,
        'scale': '保护区 1344 km² · 最高峰仙乃日 6032 米',
        'intro': '仙乃日、央迈勇、夏诺多吉三座神山围出的高原谷地，牛奶海、五色海、珍珠海散落其间，被称作「蓝色星球最后一片净土」。保护区 1344 平方公里，海拔从 2900 米一路升到 6032 米。',
        'tips': [
            '观光车 120 元必须买，游客中心到扎灌崩约 70 分钟。',
            '长线（牛奶海、五色海）海拔 4500 米以上，往返徒步 5—6 小时，量力而行。',
            '电瓶车冲古寺—洛绒牛场单程 40—50 元，能省下约 3 小时体力。',
        ],
        'src': '稻城亚丁景区 / 甘孜州文旅',
        'url': 'https://www.yadingtour.com/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/UiSjbLkfao7o6Pxjrr7cjjxxnAb',
        'alt': '稻城亚丁牛奶海与远处的雪山',
        'lon': 100.33,
        'lat': 28.45,
        'pos': 'l',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '布达拉宫',
        'region': '西南',
        'loc': '西藏 · 拉萨',
        'type': '宫堡建筑群',
        'level': '5A · 世界文化遗产',
        'price': '旺季 200（一号线）/ 100（二号线）· 淡季 100',
        'priceNum': 100,
        'hours': '9:00—15:40（5—10 月）· 9:30—15:20（11—4 月）；周一闭馆',
        'best': '5—6 月、9—10 月',
        'whc': 1994,
        'scale': '主体高 115.7 米 · 建筑面积 13.8 万 m²',
        'intro': '红山之巅的宫堡式建筑群，7 世纪始建、17 世纪重建，主体高 115.7 米、建筑面积约 13.8 万平方米，是海拔最高的古代宫堡。1994 年列入世界文化遗产；宫内壁画、灵塔与经卷不对外开放拍摄。',
        'tips': [
            '不售当日票，只能通过「布达拉宫票务预订系统」小程序提前 10 天实名预约。',
            '旺季一号线看全精华 200 元、二号线精简 100 元，淡季统一 100 元。',
            '按预约时段放行，迟到作废；宫内禁止拍照，不要带自拍杆。',
        ],
        'src': '布达拉宫官网 / 西藏自治区文化和旅游厅',
        'url': 'https://www.potalapalace.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/OogYb6kiGof0LexeviJcs9N0nIf',
        'alt': '依山而建的布达拉宫',
        'lon': 91.11,
        'lat': 29.66,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '玉龙雪山',
        'region': '西南',
        'loc': '云南 · 丽江',
        'type': '雪山',
        'level': '5A · 国家级风景名胜区',
        'price': '进山费 100 · 大索道 120—140',
        'priceNum': 100,
        'hours': '8:00—17:00（索道分时段预约）',
        'best': '11—3 月雪量最大；4—5 月晴天多',
        'whc': 0,
        'scale': '主峰扇子陡 5596 米 · 13 座雪峰',
        'intro': '北半球最南的现代海洋性冰川分布区，13 座雪峰南北排列，主峰扇子陡 5596 米。山脚蓝月谷的水呈奶蓝色，甘海子草甸正对雪峰，是丽江最直接的一处雪山视野。',
        'tips': [
            '进山费 100 元与索道票分开买；索道票提前 7 天 20:00 在「丽江旅游集团」放票。',
            '大索道到 4506 米，再沿栈道走到 4680 米，全程慢走、别跑。',
            '索道票含环保车；只去蓝月谷则另买 20 元观光车。',
        ],
        'src': '丽江玉龙雪山景区 / 丽江市文旅局',
        'url': 'https://www.lijiangtour.com/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/Lp4Eb0WGKoPOspxqUcscnuqvnov',
        'alt': '蓝月谷水面倒映玉龙雪山',
        'lon': 100.18,
        'lat': 27.1,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '莫高窟',
        'region': '西北',
        'loc': '甘肃 · 敦煌',
        'type': '石窟寺',
        'level': '5A · 世界文化遗产',
        'price': '旺季 238（8 窟）· 应急 100（4 窟）· 淡季 140',
        'priceNum': 238,
        'hours': '旺季 8:00—18:00（16:10 停止检票）· 淡季 9:00—17:00',
        'best': '5—6 月、9—10 月',
        'whc': 1987,
        'scale': '735 个洞窟 · 壁画 4.5 万 m² · 彩塑 2415 尊',
        'intro': '公元 366 年始凿，历经十余朝营造，现存 735 个洞窟、4.5 万平方米壁画、2415 尊彩塑，是世界上规模最大的佛教艺术遗址。1987 年列入世界文化遗产；常规票含两场数字电影与 8 个实体洞窟。',
        'tips': [
            '常规票在「莫高窟参观预约网」提前约 30 天，旺季常售罄。',
            '应急票只走 4 个窟、不含数字电影，是旺季的最后备选。',
            '洞窟内禁止拍照与触摸，讲解员的手电是唯一光源。',
        ],
        'src': '敦煌研究院 / 敦煌市人民政府',
        'url': 'https://www.dha.ac.cn/skxl/mgk.htm',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/UNzpbvEEPofrWYxqZTsc3tQInUd',
        'alt': '莫高窟九层楼与崖壁下的绿洲',
        'lon': 94.81,
        'lat': 40.04,
        'pos': 'l',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '张掖丹霞',
        'region': '西北',
        'loc': '甘肃 · 张掖',
        'type': '彩色丘陵 / 丹霞',
        'level': '5A · 世界地质公园',
        'price': '70 ＋ 观光车 38（2026 年起）',
        'priceNum': 70,
        'hours': '6:30—18:00（9—10 月）· 8:30—17:00（冬季）',
        'best': '6—10 月，雨后色彩最饱和',
        'whc': 0,
        'scale': '彩色丘陵约 50 km² · 海拔 2000—3800 米',
        'intro': '彩色丘陵与丹霞地貌叠在一起，红、黄、灰白的岩层像被刀切开的千层糕。景区设 4 个常规观景台，4 号台看日落最好；2020 年以张掖世界地质公园的身份进入世界地质公园网络。',
        'tips': [
            '门票 2026 年 1 月起由 54 元调整为 70 元，观光车 38 元另计。',
            '4 号七彩虹霞台是日落机位，旺季提前 1 小时到。',
            '景区禁飞无人机，需提前向管委会报备。',
        ],
        'src': '张掖市发展和改革委员会 / 景区公告',
        'url': 'https://www.zhangye.gov.cn/fgw/dzdt/tzgg/202507/t20250711_1426087_ghb.html',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/MG3kbLtY8o1oSzxcxLucAMpvnvc',
        'alt': '张掖七彩丹霞的彩色岩层',
        'lon': 100.12,
        'lat': 38.96,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '青海湖',
        'region': '西北',
        'loc': '青海 · 海南州',
        'type': '内陆咸水湖',
        'level': '5A · 国际重要湿地',
        'price': '二郎剑 旺季 90 · 淡季 50',
        'priceNum': 90,
        'hours': '7:30—19:00（旺季）',
        'best': '7—8 月油菜花；6 月人少',
        'whc': 0,
        'scale': '湖面 4301.69 km² · 海拔 3193 米',
        'intro': '中国最大的内陆咸水湖，湖面海拔 3193 米、水域面积 4301.69 平方公里，环湖一圈约 360 公里。7 月油菜花沿南岸铺到湖边，二郎剑是主要入口；1992 年列入国际重要湿地名录。',
        'tips': [
            '二郎剑旺季 90 元、淡季 50 元；环湖公路本身不收费。',
            '海拔 3200 米，第一天别骑太久，防晒和外套都要带。',
            '7 月花季住宿翻倍，提前一个月订；环湖骑行建议顺时针。',
        ],
        'src': '青海湖景区保护利用管理局',
        'url': 'https://qhh.qinghai.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/WaUUbazGuoc0jnxA4QIcwxAYn4c',
        'alt': '青海湖岸边的油菜花与远处的雪山',
        'lon': 100.2,
        'lat': 36.89,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
    {
        'name': '喀纳斯',
        'region': '西北',
        'loc': '新疆 · 阿勒泰',
        'type': '湖泊 / 森林',
        'level': '5A · 国家级自然保护区',
        'price': '旺季 160（2 日）· 全域票 195（3 日）',
        'priceNum': 160,
        'hours': '8:00—20:00（5/1—10/15）',
        'best': '9 月中下旬',
        'whc': 0,
        'scale': '湖长 24 公里 · 最大水深 188.5 米',
        'intro': '阿尔泰山深处的冰川堰塞湖，湖长 24 公里、最大水深 188.5 米，湖水随季节从灰蓝转成孔雀绿。三湾——神仙湾、月亮湾、卧龙湾——沿河排开，秋季白桦与落叶松同时变色。',
        'tips': [
            '旺季 5/1—10/15 私家车不能进景区，要在贾登峪换区间车。',
            '区间车一进 70 元、二进 110 元；观鱼台另收 20 元。',
            '晨雾在神仙湾最浓，日出前 30 分钟到位。',
        ],
        'src': '喀纳斯景区管理委员会',
        'url': 'https://www.kns.gov.cn/',
        'img': 'https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/Z4cWb2XDbo26x2xHNkNcHKEjnPh',
        'alt': '喀纳斯河湾与秋色白桦林',
        'lon': 87.02,
        'lat': 48.7,
        'pos': 'r',
        'dx': 0.0,
        'dy': 0.0,
    },
]

# ---------------------------------------------------------------- 页面（内嵌 HTML 模板）

PAGE_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>远山 · 国内旅行指南</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='15' fill='%23B0522C'/%3E%3Cpath d='M6 20c4-3 8-3 12 0s6 1 8-1' stroke='%23F6F4F0' stroke-width='2' fill='none'/%3E%3C/svg%3E">
<link rel="stylesheet" href="https://miaoda.feishu.cn/fonts/css2?family=Noto+Sans+SC:wght@300;400;500;700&display=swap">
<style>
{{ css|safe }}
</style>
</head>
<body>

<!-- ===== 导航 ===== -->
<header class="nav" id="nav">
  <div class="nav-inner">
    <a class="brand" href="#top">
      <span class="brand-mark"></span>
      <span class="brand-name">远山</span>
    </a>
    <nav class="nav-links">
      <a href="#destinations"><span>目的地</span></a>
      <a href="#feature"><span>本周攻略</span></a>
      <a href="#gallery"><span>名胜</span></a>
      <a href="#booking"><span>预约</span></a>
      <a href="#seasons"><span>时节</span></a>
      <a href="#notes"><span>锦囊</span></a>
    </nav>
    <span class="nav-tag">十二月 · 冬</span>
  </div>
</header>

<!-- ===== 首屏 ===== -->
<section class="hero" id="top">
  <img class="hero-img" id="heroImg" src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/IfMsbvVBMoxzbwx4yi3cBjWhntd" alt="漓江晨雾中的竹筏与喀斯特山峰">
  <div class="hero-veil"></div>
  <div class="hero-content wrap">
    <p class="kicker">国内旅行指南 · 冬季刊</p>
    <h1>把假期，<br>交给<em>一条江</em>。</h1>
    <p class="hero-sub">六座适合慢走的城市，十八处值得专程一去的风景。不赶行程，只挑对的时间去对的地方——这是我们做这份指南的全部原则。</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="#destinations"><span>探索目的地</span><span>→</span></a>
      <a class="btn btn-ghost" href="#feature"><span>看本周攻略</span></a>
    </div>
    <div class="hero-foot">
      <span class="credit">封面 · 漓江晨雾　摄影 / 图库授权</span>
      <span class="scroll-cue"><span class="bar"></span><span>向下滑动</span></span>
    </div>
  </div>
</section>

<!-- ===== 宣言 ===== -->
<section class="statement">
  <div class="wrap">
    <p class="statement-text reveal">比起打卡清单，我们更愿意把一个地方<b>走慢一点</b>：在一间茶馆里坐到天黑，为一场雾等上两个钟头，把地图上的一条小路走完。</p>
    <div class="stats reveal">
      <div class="stat"><span class="stat-num">18</span><span class="stat-label">全国地标</span></div>
      <div class="stat"><span class="stat-num">6</span><span class="stat-label">精选目的地</span></div>
      <div class="stat"><span class="stat-num">12</span><span class="stat-label">逐月推荐</span></div>
      <div class="stat"><span class="stat-num">0</span><span class="stat-label">必须打卡的地方</span></div>
    </div>
  </div>
</section>

<!-- ===== 目的地 ===== -->
<section class="section" id="destinations">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">Destinations</p>
        <h2 class="sec-title">六个地方，<br>够走一整个冬天。</h2>
        <p class="sec-desc">按地域筛选，看看这个季节哪里最值得去。每张卡片都标了建议停留天数和最佳月份。</p>
      </div>
      <div class="chips reveal" id="chips">
        <button class="chip active" data-region="all"><span>全部</span></button>
        <button class="chip" data-region="西南"><span>西南</span></button>
        <button class="chip" data-region="西北"><span>西北</span></button>
        <button class="chip" data-region="江南"><span>江南</span></button>
        <button class="chip" data-region="东南"><span>东南</span></button>
      </div>
    </div>

    <div class="grid-dest" id="destGrid">
      <!-- 大理 -->
      <a class="card reveal" data-region="西南" href="#feature">
        <div class="card-media">
          <span class="badge">11 — 4 月最佳</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/XndjbxBPmoR0U9xR1g0c61tjnid" alt="洱海日出，远处的苍山雪线与湖面波光">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">大理</span><span class="card-region">云南 · 西南</span></div>
          <p class="card-line">环湖一圈，把日子过成慢速。日出在龙龛，稻田在喜洲。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 3–5 天</span><span>海拔 1970 米</span></div>
        </div>
      </a>
      <!-- 成都 -->
      <a class="card reveal" data-region="西南" href="#destinations">
        <div class="card-media">
          <span class="badge">全年 · 春秋最舒服</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/E4Zhb1agroBL2Kxr85ac8sqCnHg" alt="成都老街茶馆里的竹椅与盖碗茶">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">成都</span><span class="card-region">四川 · 西南</span></div>
          <p class="card-line">在茶馆里坐一下午，不算浪费时间。竹椅、盖碗、耳边的麻将声。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 2–3 天</span><span>慢生活指数 高</span></div>
        </div>
      </a>
      <!-- 敦煌 -->
      <a class="card reveal" data-region="西北" href="#destinations">
        <div class="card-media">
          <span class="badge">9 — 10 月最佳</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/Inw3bHAE5oQajmxpU8ccvwINnrf" alt="夕阳下的鸣沙山与月牙泉">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">敦煌</span><span class="card-region">甘肃 · 西北</span></div>
          <p class="card-line">沙丘与石窟，一千年的颜色。日落前一小时爬上鸣沙山。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 2–3 天</span><span>昼夜温差大</span></div>
        </div>
      </a>
      <!-- 杭州 -->
      <a class="card reveal" data-region="江南" href="#destinations">
        <div class="card-media">
          <span class="badge">3 — 4 月最佳</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/VU0KbVB3Soq5jWxKXsTcF20Ansd" alt="西湖断桥与湖面倒影">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">杭州</span><span class="card-region">浙江 · 江南</span></div>
          <p class="card-line">绕湖走一段，等一场雾散。最好的西湖，在早上七点之前。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 1–2 天</span><span>环湖 15 公里</span></div>
        </div>
      </a>
      <!-- 喀什 -->
      <a class="card reveal" data-region="西北" href="#destinations">
        <div class="card-media">
          <span class="badge">5–6 / 9–10 月</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/KKD4b4rDUoNNG1xAt2ecBd0PnVb" alt="喀什古城被阳光照亮的土墙巷子">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">喀什</span><span class="card-region">新疆 · 西北</span></div>
          <p class="card-line">老城的巷子，越走越暖。下午五点的斜阳会把土墙染成金色。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 4–5 天</span><span>与内地差 2 小时</span></div>
        </div>
      </a>
      <!-- 厦门 -->
      <a class="card reveal" data-region="东南" href="#destinations">
        <div class="card-media">
          <span class="badge">10 — 12 月最佳</span>
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/UgVhbt4kUosDpPxtooUcq417ngc" alt="鼓浪屿老别墅之间的窄巷">
        </div>
        <div class="card-body">
          <div class="card-top"><span class="card-name">厦门</span><span class="card-region">福建 · 东南</span></div>
          <p class="card-line">海风、老别墅、一条很慢的街。冬天来这里，刚好穿一件外套。</p>
          <div class="card-meta"><span><i class="dot"></i>建议 2 天</span><span>冬季均温 15℃</span></div>
        </div>
      </a>
    </div>
  </div>
</section>

<!-- ===== 本周攻略 ===== -->
<section class="section" id="feature" style="padding-top:0;">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">This Week</p>
        <h2 class="sec-title">大理：环湖三天，<br>把闹钟关掉。</h2>
      </div>
      <div class="reveal" style="font-size:12.5px;color:var(--sub);letter-spacing:.06em;max-width:280px;line-height:1.8;">
        <span>本周更新 · 2026 年 12 月</span><br>
        <span>作者实地走过 4 次，行程按冬季日光时间调整</span>
      </div>
    </div>

    <div class="feature reveal">
      <div class="feature-top">
        <div class="feature-media">
          <img src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/PpbtbBie8ofUEAxASsLcGgCznQg" alt="喜洲古镇的稻田与白族民居，午后光线">
          <span class="cap">喜洲古镇 · 稻田　16:40</span>
        </div>
        <div class="feature-body">
          <p class="f-tag">三日行程 / 冬季版</p>
          <h3 class="f-title">一条不会催你的环湖线</h3>
          <p class="f-desc">洱海西岸看日出，东岸看日落。三天刚好，不必赶路；把时间留给稻田、菜市场和一杯晒着太阳的咖啡。</p>
          <div class="f-facts">
            <span class="fact"><b>3 天</b>建议停留</span>
            <span class="fact"><b>5 — 17℃</b>十二月气温</span>
            <span class="fact"><b>130 km</b>环湖一圈</span>
            <span class="fact"><b>¥600 — 900</b>人均每天</span>
          </div>
          <div class="tabs" id="tabs">
            <button class="tab active" data-panel="p1"><span>怎么走</span></button>
            <button class="tab" data-panel="p2"><span>吃什么</span></button>
            <button class="tab" data-panel="p3"><span>住哪里</span></button>
            <button class="tab" data-panel="p4"><span>别踩坑</span></button>
          </div>

          <div class="panel open" id="p1">
            <div class="panel-list">
              <div class="pline"><span class="pline-idx">D1</span><span class="pline-title">龙龛 → 才村</span><span class="pline-text">六点半到龙龛码头等日出，之后沿生态廊道走到才村，全程 6 公里，平路。</span></div>
              <div class="pline"><span class="pline-idx">D2</span><span class="pline-title">喜洲 → 双廊</span><span class="pline-text">上午在喜洲看稻田与转角楼，午后骑到双廊，东岸的日落大约在六点。</span></div>
              <div class="pline"><span class="pline-idx">D3</span><span class="pline-title">苍山 → 古城</span><span class="pline-text">感通索道上山，走一段玉带云游路；下山后回古城，菜市场比商业街好逛得多。</span></div>
            </div>
          </div>
          <div class="panel" id="p2">
            <div class="panel-list">
              <div class="pline"><span class="pline-idx">01</span><span class="pline-title">酸辣鱼</span><span class="pline-text">洱海边的白族馆子，酸木瓜打底，一人份足够。人均 50—70 元。</span></div>
              <div class="pline"><span class="pline-idx">02</span><span class="pline-title">喜洲粑粑</span><span class="pline-text">甜的玫瑰糖、咸的葱油，出炉趁热吃，五块钱一个。</span></div>
              <div class="pline"><span class="pline-idx">03</span><span class="pline-title">乳扇 / 米线</span><span class="pline-text">乳扇烤过撒白糖，第一次吃建议先来半份；早晚一碗小锅米线。</span></div>
            </div>
          </div>
          <div class="panel" id="p3">
            <div class="panel-list">
              <div class="pline"><span class="pline-idx">A</span><span class="pline-title">才村 / 龙龛</span><span class="pline-text">推窗就是湖，看日出不用出门。冬季淡季 300—500 元能住到不错的院子。</span></div>
              <div class="pline"><span class="pline-idx">B</span><span class="pline-title">双廊</span><span class="pline-text">东岸海景房集中，日落直接落到水面，但晚间偏安静。</span></div>
              <div class="pline"><span class="pline-idx">C</span><span class="pline-title">古城内</span><span class="pline-text">吃饭购物最方便，去湖边需要 15 分钟车程，适合第一天落脚。</span></div>
            </div>
          </div>
          <div class="panel" id="p4">
            <div class="panel-list">
              <div class="pline"><span class="pline-idx">01</span><span class="pline-title">温差</span><span class="pline-text">白天 15℃、夜里接近 0℃。一件薄羽绒或厚外套是必需品。</span></div>
              <div class="pline"><span class="pline-idx">02</span><span class="pline-title">环湖工具</span><span class="pline-text">电动车约 80—120 元/天，够跑单程；全程环湖建议租车，不要指望一天骑完。</span></div>
              <div class="pline"><span class="pline-idx">03</span><span class="pline-title">门票</span><span class="pline-text">洱海生态廊道免费，苍山索道需现场或线上预约；旺季务必提前一天。</span></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- ===== 全国名胜 ===== -->
<section class="section" id="gallery" style="padding-top:0;">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">Nationwide · Dataset</p>
        <h2 class="sec-title">从北到南，<br>先看一遍地图。</h2>
        <p class="sec-desc">18 处国内最有辨识度的地标。每处都配了一份档案：位置、类型、门票、开放时间、世界遗产身份与一段真实的背景介绍；点开图片能看到，也可以切到数据表整体比较；想找某一处，直接用上面的搜索框。</p>
      </div>
      <div class="gal-tools reveal">
        <div class="gal-search" id="galSearchWrap">
          <svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><circle cx="8.4" cy="8.4" r="5.6" stroke="currentColor" stroke-width="1.6"/><path d="M12.8 12.8 17 17" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
          <input id="galSearch" type="search" placeholder="搜景点、所在地或关键词：长城 / 世界遗产 / 油菜花" autocomplete="off" aria-label="搜索景点">
          <button class="gal-clear" id="galClear" aria-label="清除搜索">×</button>
        </div>
        <div class="chips" id="galChips">
          <button class="chip active" data-region="all"><span>全部</span></button>
          <button class="chip" data-region="华北"><span>华北</span></button>
          <button class="chip" data-region="华东"><span>华东</span></button>
          <button class="chip" data-region="华中"><span>华中</span></button>
          <button class="chip" data-region="华南"><span>华南</span></button>
          <button class="chip" data-region="西南"><span>西南</span></button>
          <button class="chip" data-region="西北"><span>西北</span></button>
        </div>
        <div class="gal-views" role="tablist" aria-label="图集视图">
          <button class="gal-view active" data-view="grid" role="tab">图集</button>
          <button class="gal-view" data-view="data" role="tab">数据表</button>
          <button class="gal-view" data-view="compare" role="tab">对比</button>
          <button class="gal-view" data-view="map" role="tab">地图</button>
        </div>
      </div>
    </div>

    <div class="gal-status">
      <span id="galStatus">{{ total }} 处地标 · 点击任意一张查看档案</span>
      <span>门票 / 时间 · 2025—2026 官方公告</span>
    </div>

    <div class="gal-empty" id="galEmpty">
      <p>没有匹配的景点。</p>
      <span>换个词试试：故宫、长城、世界遗产、油菜花、预约、沙漠。</span>
    </div>

    <div class="gal-grid" id="galGrid">
{% for s in spots %}
      <button class="tile reveal" data-region="{{ s.region }}" data-name="{{ s.name }}" data-loc="{{ s.loc }}" data-full="{{ s.img }}">
        <span class="tile-media">
          <span class="tile-region">{{ s.region }}</span>
          <img src="{{ s.img }}" alt="{{ s.alt }}">
          <span class="tile-zoom">档案</span>
        </span>
        <span class="tile-cap"><span class="tile-name">{{ s.name }}</span><span class="tile-loc">{{ s.loc }}</span></span>
      </button>
      {% endfor %}
    </div>

    <!-- 数据表视图：与上方图集同源 -->
    <div class="gal-data" id="galData">
      <div class="data-meta">
        <div><span><b id="dataCount">{{ total }}</b> 条记录 · 门票与开放时间取自景区官网、地方政府公告（2025—2026）· 更新于 2026 年 12 月</span></div>
        <button class="data-export" id="dataExport">导出 CSV</button>
      </div>
      <div class="data-wrap">
        <table class="data" id="dataTable">
          <thead>
            <tr>
              <th class="plain">#</th>
              <th class="sortable" data-sort="name">景点 / 所在地</th>
              <th class="sortable" data-sort="type">类型</th>
              <th class="sortable" data-sort="region">分区</th>
              <th class="sortable" data-sort="priceNum">门票</th>
              <th class="plain">开放时间</th>
              <th class="sortable" data-sort="best">最佳季节</th>
              <th class="sortable" data-sort="whc">世界遗产</th>
            </tr>
          </thead>
          <tbody id="dataBody"></tbody>
        </table>
      </div>
      <p class="data-note">门票一列取各景区公布的成人散客价，索道、观光车、演出等可选项目在"档案"里单列。旺季淡季划分与预约规则各地不同，出发前请再看一眼官方当日公告。</p>
    </div>

    <!-- 对比视图 -->
    <div class="gal-compare" id="galCompare">
      <div class="cmp-head">
        <div class="cmp-pick">
          <span>景点 A</span>
          <select id="cmpA" aria-label="选择对比景点 A"></select>
        </div>
        <div class="cmp-vs">VS</div>
        <div class="cmp-pick">
          <span>景点 B</span>
          <select id="cmpB" aria-label="选择对比景点 B"></select>
        </div>
      </div>
      <div id="cmpBody"></div>
    </div>

    <!-- 地图视图：按经纬度落点的抽象分布图，不引用任何第三方底图 -->
    <div class="gal-map" id="galMap">
      <span class="map-note"><span class="note-wide">经纬度示意 · 非精确边界</span><span class="note-tight">经纬度示意 · 下方可逐处点开</span></span>
      <div class="gp-wrap"><svg class="gp" id="gpSvg" viewBox="0 0 900 520" role="img" aria-label="18 处景点在全国的分布示意"></svg></div>
      <div class="map-legend" id="mapLegend"></div>
    </div>
  </div>
</section>

<!-- ===== 预约与闭馆 ===== -->
<section class="section" id="booking">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">Before you book</p>
        <h2 class="sec-title">这七处，<br>先约再出发。</h2>
        <p class="sec-desc">国内最常被「约不到」的几处，规则各不相同：有的提前七天晚上八点放票，有的只认实名分时，有的现场根本不卖。下面把放票时间、渠道和闭馆日摊开写，链接都是官方入口。</p>
      </div>
      <div class="book-meta reveal">
        <span>七处 · 三列</span>
        <span>放票渠道 / 闭馆与限流 / 官方入口</span>
      </div>
    </div>

    <div class="book">
      <div class="book-head">
        <span>景点 / 所在地</span><span>怎么约</span><span>要留意</span>
      </div>
      <div class="book-row reveal">
        <div class="book-name">故宫<em>北京 · 东城</em></div>
        <div class="book-how">提前 7 日 20:00 在「故宫博物院」小程序放量，分上下午时段。</div>
        <div class="book-warn">周一闭馆；当日限流 4 万人，售完即止。 <a class="book-link" href="https://www.dpm.org.cn/" target="_blank" rel="noopener">官网 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">布达拉宫<em>西藏 · 拉萨</em></div>
        <div class="book-how">只能走「布达拉宫票务预订系统」小程序，提前 10 天实名预约，不售当日票。</div>
        <div class="book-warn">周一闭馆；按预约时段放行，迟到作废；宫内禁止拍照。 <a class="book-link" href="https://www.potalapalace.cn/" target="_blank" rel="noopener">官网 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">莫高窟<em>甘肃 · 敦煌</em></div>
        <div class="book-how">「莫高窟参观预约网」提前约 30 天；常规票含两场数字电影与 8 个实体洞窟。</div>
        <div class="book-warn">旺季常售罄；应急票只走 4 个窟、不含数字电影，是最后备选。 <a class="book-link" href="https://www.dha.ac.cn/skxl/mgk.htm" target="_blank" rel="noopener">研究院 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">九寨沟<em>四川 · 阿坝</em></div>
        <div class="book-how">「九寨沟」公众号或阿坝旅游网提前预约；门票与观光车票当日有效。</div>
        <div class="book-warn">旺季日限 4.1 万人；14:00 停止入园。 <a class="book-link" href="https://www.jzg.gov.cn/" target="_blank" rel="noopener">管理局 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">黄山<em>安徽 · 黄山</em></div>
        <div class="book-how">实名分时预约，只在「黄山旅游官方平台」小程序售票，现场不卖。</div>
        <div class="book-warn">15:00 后徒步登山检票口只出不进；索道单程 80—100 元另计。 <a class="book-link" href="https://hsgwh.huangshan.gov.cn/" target="_blank" rel="noopener">管委会 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">玉龙雪山<em>云南 · 丽江</em></div>
        <div class="book-how">索道票提前 7 天 20:00 在「丽江旅游集团」放票；进山费与索道票分开买。</div>
        <div class="book-warn">索道分时段预约，大索道上到 4506 米，慢走别跑。 <a class="book-link" href="https://www.lijiangtour.com/" target="_blank" rel="noopener">景区 ↗</a></div>
      </div>
      <div class="book-row reveal">
        <div class="book-name">张家界<em>湖南 · 武陵源</em></div>
        <div class="book-how">首次入园刷身份证＋人脸；再次入园要在「张家界旅游小助手」重新预约。</div>
        <div class="book-warn">门票 4 日有效；环保车刚需，236 元景车联票比单门票实用。 <a class="book-link" href="https://www.hunantoday.cn/news/xhn/202609/33874489.html" target="_blank" rel="noopener">管理局 ↗</a></div>
      </div>
    </div>

    <div class="fineprint">
      <div><b>门票口径</b>取成人散客全票价，不含索道、观光车、演出与讲解；淡旺季、联票与优惠政策以景区当期公告为准。</div>
      <div><b>时间口径</b>2025—2026 年公开公告整理，本站更新于 2026 年 12 月；临时闭园与限流会随天气、客流调整，出发前一天再确认一次。</div>
      <div><b>图片与出处</b>配图为图库授权图片，仅作示意；每处数据来源都记在档案底部，可点开官网原文核对。</div>
    </div>
  </div>
</section>

<!-- ===== 时节 ===== -->
<section class="section" id="seasons" style="padding-top:0;">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">When to go</p>
        <h2 class="sec-title">什么时候，<br>去哪里。</h2>
        <p class="sec-desc">国内旅行最大的变量是气候。点开任意一个月，看看它最适合去的三座城市。</p>
      </div>
      <div class="reveal" style="font-size:12.5px;color:var(--sub);letter-spacing:.06em;">
        <span>当前 · 十二月</span>
      </div>
    </div>

    <div class="reveal">
      <div class="month-bar" id="monthBar"></div>
      <div class="season-panel">
        <div class="season-lead">
          <span class="s-month" id="seasonMonth">十二月</span>
          <span class="s-weather" id="seasonWeather">北方已入深冬，南方刚好是最舒服的季节。</span>
        </div>
        <div class="season-list" id="seasonList"></div>
      </div>
    </div>
  </div>
</section>

<!-- ===== 锦囊 ===== -->
<section class="section" id="notes" style="padding-top:0;">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-left reveal">
        <p class="sec-label">Field notes</p>
        <h2 class="sec-title">出发前的三条土办法。</h2>
      </div>
    </div>
    <div class="notes">
      <div class="note reveal">
        <span class="note-num">01 / 订之前</span>
        <h3 class="note-title">先看季节，再看价格</h3>
        <ul>
          <li><span>同一个地方，错开两周，体验可能差很多。先查最佳月份，再比价。</span></li>
          <li><span>淡季的机酒常比旺季便宜一半，人也少一半。</span></li>
          <li><span>节假日前后各留一天，路上会轻松很多。</span></li>
        </ul>
      </div>
      <div class="note reveal">
        <span class="note-num">02 / 到了之后</span>
        <h3 class="note-title">把路线留一半空白</h3>
        <ul>
          <li><span>每天只安排两件确定的事，其余时间交给当地人的推荐。</span></li>
          <li><span>早市、菜市场、老茶馆，通常比景区更能记住一个城市。</span></li>
          <li><span>日落前一小时是拍照最好的光，别把它花在赶路上。</span></li>
        </ul>
      </div>
      <div class="note reveal">
        <span class="note-num">03 / 花钱的地方</span>
        <h3 class="note-title">该花的别省</h3>
        <ul>
          <li><span>住得离核心区近一点，省下的是每天两小时通勤。</span></li>
          <li><span>热门博物馆、索道、景区门票提前一天线上预约。</span></li>
          <li><span>低碳出行：能坐高铁就不飞，短途高铁往往更省时间（含往返机场）。</span></li>
        </ul>
      </div>
    </div>
  </div>
</section>

<!-- ===== 页脚 ===== -->
<footer class="footer">
  <div class="wrap">
    <div class="f-top">
      <div>
        <div class="f-brand">远山</div>
        <p class="f-slogan">国内旅行指南 · 慢一点，走远一点。</p>
      </div>
      <div class="f-cols">
        <div class="f-col">
          <span class="fc-label">浏览</span>
          <a href="#destinations"><span>目的地</span></a>
          <a href="#feature"><span>本周攻略</span></a>
          <a href="#gallery"><span>全国名胜</span></a>
          <a href="#gallery"><span>景点数据集</span></a>
          <a href="#booking"><span>预约与闭馆</span></a>
          <a href="#seasons"><span>逐月推荐</span></a>
        </div>
        <div class="f-col">
          <span class="fc-label">分区</span>
          <a href="#destinations"><span>西南</span></a>
          <a href="#destinations"><span>西北</span></a>
          <a href="#destinations"><span>江南</span></a>
        </div>
        <div class="f-col">
          <span class="fc-label">关于</span>
          <a href="#notes"><span>实用锦囊</span></a>
          <a href="#top"><span>回到顶部</span></a>
        </div>
      </div>
    </div>
    <div class="f-bottom">
      <span>行程与气温为编辑整理；各处门票、开放时间取自景区官网与地方政府 2025—2026 年公告，出行前请以官方当日公告为准。配图来自公开图库，仅作示意。</span>
      <span>© 2026 远山指南 · 实时天气与日出日落由 Open-Meteo 提供</span>
    </div>
  </div>
</footer>

<!-- 我的清单：悬浮按钮 / 抽屉 -->
<button class="list-fab" id="listFab" aria-label="打开我的清单">我的清单 <b id="listCount">0</b></button>
<div class="drawer-veil" id="drawerVeil"></div>
<aside class="drawer" id="drawer" aria-label="我的清单">
  <div class="dr-head">
    <div>
      <div class="dr-title">我的清单</div>
      <div class="dr-sub">选了 <span id="drCount">0</span> 处 · 只在你这台设备上保存</div>
    </div>
    <button class="dr-close" id="drClose" aria-label="关闭">×</button>
  </div>
  <div class="dr-list" id="drList"></div>
  <div class="dr-foot">
    <div class="dr-people">
      <span>同行人数</span>
      <button id="drMinus" aria-label="减少">−</button>
      <span class="pval" id="drPeople">2</span>
      <button id="drPlus" aria-label="增加">＋</button>
      <span>人</span>
    </div>
    <div class="dr-sum"><span>门票合计</span><b id="drTotal">¥0</b></div>
    <p class="dr-note" id="drNote">按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费。</p>
    <div class="dr-actions">
      <button class="dr-btn primary" id="drExport">导出行程单</button>
      <button class="dr-btn" id="drClear">清空</button>
    </div>
  </div>
</aside>

<!-- 景点档案层 -->
<div class="sheet" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sheetTitle">
  <div class="sheet-card">
    <button class="sheet-close" id="sheetClose" aria-label="关闭">×</button>
    <div class="sheet-media">
      <span class="sheet-badge" id="sheetRegion"></span>
      <img id="sheetImg" src="https://media.doubao.com/space/api/box/stream/download/all_by_mount_point/M4Odba5QQo8QuHxoTwMcyeVtnzb" alt="故宫">
    </div>
    <div class="sheet-body" id="sheetBody">
      <p class="sheet-kicker" id="sheetKicker">Landmark File</p>
      <h3 class="sheet-title" id="sheetTitle"></h3>
      <p class="sheet-loc" id="sheetLoc"></p>
      <div class="sheet-tags" id="sheetTags"></div>
      <p class="sheet-intro" id="sheetIntro"></p>
      <div class="sheet-actions">
        <button class="sheet-add" id="sheetAdd">＋ 加入我的清单</button>
        <button class="sheet-add" id="sheetCopy">复制要点</button>
        <span class="sheet-hint">← → 换一处 · Esc 关闭</span>
      </div>
      <div class="sheet-live idle" id="sheetLive" aria-live="polite">
        <span class="dot"></span><span>实时数据：打开档案后按坐标获取当日天气。</span>
      </div>
      <div class="sheet-facts" id="sheetFacts"></div>
      <div class="sheet-tips">
        <span class="st-label">出发前先记住</span>
        <ul id="sheetTips"></ul>
      </div>
      <p class="sheet-src" id="sheetSrc"></p>
      <div class="sheet-nav">
        <button id="sheetPrev">← 上一处</button>
        <button id="sheetNext">下一处 →</button>
      </div>
    </div>
  </div>
</div>

<button class="to-top" id="toTop" aria-label="回到顶部"><span>↑</span></button>


<!-- 服务端注入的数据库结果：首屏直接渲染，之后搜索走 /api/spots -->
<script>window.YUANSHAN_SPOTS = {{ spots_json|safe }};</script>
<script>
{{ js|safe }}
</script>
</body>
</html>"""

# ---------------------------------------------------------------- 样式（内嵌 CSS，暖白纸感 / 赤陶 / 橄榄，无蓝色）

STYLE_CSS = r"""
:root{
  --bg:#F6F4F0;
  --surface:#FFFFFF;
  --ink:#14130F;
  --ink-soft:#3A3730;
  --sub:#78726A;
  --line:#E4DFD5;
  --accent:#B0522C;
  --olive:#6C7358;
  --radius:20px;
  --nav-h:56px;
  --ease:cubic-bezier(.16,1,.3,1);
}
*{margin:0;padding:0;box-sizing:border-box;}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;}
body{
  background:var(--bg);
  color:var(--ink);
  font-family:"Noto Sans SC","PingFang SC","Helvetica Neue",Helvetica,"Hiragino Sans GB","Microsoft YaHei",sans-serif;
  font-weight:400;
  -webkit-font-smoothing:antialiased;
  line-height:1.6;
  overflow-x:hidden;
}
img{display:block;max-width:100%;}
a{color:inherit;text-decoration:none;}
button{font-family:inherit;cursor:pointer;border:none;background:none;color:inherit;}
::selection{background:rgba(176,82,44,.16);}

.wrap{width:100%;max-width:1280px;margin:0 auto;padding:0 clamp(20px,4vw,56px);}

/* ===== 导航 ===== */
.nav{
  position:sticky;top:0;z-index:50;
  height:var(--nav-h);
  display:flex;align-items:center;
  background:rgba(246,244,240,.78);
  backdrop-filter:saturate(180%) blur(18px);
  -webkit-backdrop-filter:saturate(180%) blur(18px);
  border-bottom:1px solid rgba(228,223,213,0);
  transition:border-color .4s var(--ease),background .4s var(--ease);
}
.nav.scrolled{border-bottom-color:var(--line);}
.nav-inner{width:100%;max-width:1280px;margin:0 auto;padding:0 clamp(20px,4vw,56px);
  display:flex;align-items:center;justify-content:space-between;gap:24px;}
.brand{display:flex;align-items:center;gap:10px;}
.brand-mark{width:22px;height:22px;border-radius:50%;position:relative;overflow:hidden;background:var(--ink);}
.brand-mark::after{content:"";position:absolute;left:0;right:0;bottom:0;height:9px;background:var(--accent);}
.brand-name{font-size:17px;font-weight:500;letter-spacing:.12em;}
.nav-links{display:flex;align-items:center;gap:30px;}
.nav-links a{font-size:13.5px;color:var(--sub);letter-spacing:.04em;transition:color .25s;}
.nav-links a:hover{color:var(--ink);}
.nav-tag{
  font-size:12px;letter-spacing:.14em;color:var(--sub);
  border:1px solid var(--line);border-radius:99px;padding:6px 14px;
}
@media(max-width:860px){
  .nav-links{display:none;}
}

/* ===== 首屏 ===== */
.hero{position:relative;height:calc(100svh - var(--nav-h));min-height:560px;max-height:900px;overflow:hidden;background:#1a1a18;}
.hero-img{position:absolute;inset:-6% 0;width:100%;height:112%;object-fit:cover;object-position:center 55%;will-change:transform;}
.hero-veil{position:absolute;inset:0;background:
  linear-gradient(to right,rgba(20,19,15,.55) 0%,rgba(20,19,15,.24) 42%,rgba(20,19,15,0) 72%),
  linear-gradient(to bottom,rgba(20,19,15,.34) 0%,rgba(20,19,15,.10) 32%,rgba(20,19,15,.55) 78%,rgba(20,19,15,.80) 100%);
}
.hero-content{
  position:relative;z-index:2;height:100%;
  display:flex;flex-direction:column;justify-content:flex-end;
  padding-bottom:clamp(40px,7vh,84px);color:#fff;
}
.kicker{font-size:11px;letter-spacing:.28em;opacity:.86;margin-bottom:22px;}
.hero h1{
  font-size:clamp(40px,7.4vw,92px);font-weight:500;line-height:1.06;letter-spacing:-.02em;
  margin-bottom:26px;
}
.hero h1 em{font-style:normal;color:#F0C9AF;}
.hero-sub{max-width:520px;font-size:clamp(14px,1.4vw,17px);line-height:1.8;opacity:.82;margin-bottom:38px;}
.hero-actions{display:flex;gap:14px;flex-wrap:wrap;}
.btn{
  display:inline-flex;align-items:center;gap:10px;
  padding:14px 26px;border-radius:99px;font-size:14px;letter-spacing:.02em;
  transition:transform .45s var(--ease),background .3s,border-color .3s,color .3s;
}
.btn-primary{background:#F6F4F0;color:var(--ink);}
.btn-primary:hover{transform:translateY(-2px);background:#fff;}
.btn-ghost{border:1px solid rgba(255,255,255,.4);color:#fff;}
.btn-ghost:hover{border-color:#fff;background:rgba(255,255,255,.1);transform:translateY(-2px);}
.hero-foot{
  position:relative;z-index:2;display:flex;justify-content:space-between;align-items:flex-end;
  gap:24px;margin-top:clamp(34px,6vh,70px);color:rgba(255,255,255,.62);font-size:12px;letter-spacing:.06em;
}
.hero-foot .credit{max-width:60%;}
.scroll-cue{display:flex;align-items:center;gap:10px;}
.scroll-cue .bar{width:34px;height:1px;background:rgba(255,255,255,.5);animation:cue 2.4s var(--ease) infinite;}
@keyframes cue{0%,100%{transform:scaleX(.4);transform-origin:left;opacity:.4}50%{transform:scaleX(1);opacity:.9}}

/* ===== 通用章节 ===== */
.section{padding:clamp(72px,11vh,140px) 0;}
.sec-head{display:flex;justify-content:space-between;align-items:flex-end;gap:32px;flex-wrap:wrap;margin-bottom:clamp(32px,5vh,56px);}
.sec-left{max-width:660px;}
.sec-label{font-size:11px;letter-spacing:.26em;color:var(--accent);margin-bottom:16px;text-transform:uppercase;}
.sec-title{font-size:clamp(30px,4.4vw,52px);font-weight:500;line-height:1.16;letter-spacing:-.02em;}
.sec-desc{margin-top:18px;font-size:15px;line-height:1.85;color:var(--sub);max-width:560px;}

/* 宣言 */
.statement{padding:clamp(56px,9vh,110px) 0;border-bottom:1px solid var(--line);}
.statement-text{
  font-size:clamp(22px,3.4vw,42px);font-weight:300;line-height:1.5;letter-spacing:-.01em;
  max-width:1020px;
}
.statement-text b{font-weight:500;}
.stats{
  display:grid;grid-template-columns:repeat(4,1fr);gap:2px;margin-top:clamp(40px,6vh,68px);
}
.stat{padding-top:22px;border-top:1px solid var(--line);}
.stat-num{font-size:clamp(24px,3vw,34px);font-weight:500;letter-spacing:-.01em;display:block;}
.stat-label{font-size:12.5px;color:var(--sub);margin-top:6px;display:block;letter-spacing:.06em;}
@media(max-width:720px){.stats{grid-template-columns:repeat(2,1fr);gap:28px 2px;}}

/* ===== 目的地 ===== */
.chips{display:flex;gap:8px;flex-wrap:wrap;}
.chip{
  padding:9px 18px;border-radius:99px;border:1px solid var(--line);
  font-size:13px;color:var(--sub);background:transparent;letter-spacing:.04em;
  transition:all .3s var(--ease);
}
.chip:hover{border-color:var(--ink-soft);color:var(--ink);}
.chip.active{background:var(--ink);border-color:var(--ink);color:#F6F4F0;}

.grid-dest{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(16px,2vw,26px);}
.card{
  position:relative;border-radius:var(--radius);overflow:hidden;background:var(--surface);
  display:flex;flex-direction:column;
  transition:transform .6s var(--ease),box-shadow .6s var(--ease);
}
.card:hover{transform:translateY(-6px);box-shadow:0 24px 50px -22px rgba(20,19,15,.28);}
.card-media{position:relative;overflow:hidden;aspect-ratio:4/3;}
.card-media img{width:100%;height:100%;object-fit:cover;transition:transform 1.1s var(--ease),filter .6s;}
.card:hover .card-media img{transform:scale(1.05);}
.badge{
  position:absolute;top:14px;left:14px;z-index:2;
  padding:6px 12px;border-radius:99px;font-size:11.5px;letter-spacing:.1em;
  background:rgba(255,255,255,.86);color:var(--ink);backdrop-filter:blur(6px);
}
.card-body{padding:22px 22px 26px;display:flex;flex-direction:column;gap:10px;flex:1;}
.card-top{display:flex;justify-content:space-between;align-items:baseline;gap:12px;}
.card-name{font-size:23px;font-weight:500;letter-spacing:.02em;}
.card-region{font-size:11.5px;color:var(--sub);letter-spacing:.12em;}
.card-line{font-size:14px;line-height:1.7;color:var(--sub);flex:1;}
.card-meta{
  display:flex;gap:18px;margin-top:8px;padding-top:16px;border-top:1px solid var(--line);
  font-size:12px;color:var(--ink-soft);letter-spacing:.04em;
}
.card-meta span{display:inline-flex;align-items:center;gap:6px;}
.dot{width:5px;height:5px;border-radius:50%;background:var(--olive);display:inline-block;}
@media(max-width:980px){.grid-dest{grid-template-columns:repeat(2,1fr);}}
@media(max-width:620px){.grid-dest{grid-template-columns:1fr;}}

/* ===== 本周攻略 ===== */
.feature{background:var(--surface);border:1px solid var(--line);border-radius:28px;overflow:hidden;}
.feature-top{display:grid;grid-template-columns:1.05fr 1fr;}
.feature-media{position:relative;overflow:hidden;min-height:520px;}
.feature-media img{width:100%;height:100%;object-fit:cover;object-position:center 42%;position:absolute;inset:0;}
.feature-media::after{content:"";position:absolute;inset:0;background:linear-gradient(to top,rgba(20,19,15,.38),rgba(20,19,15,0) 42%);}
.feature-media .cap{
  position:absolute;left:20px;bottom:18px;z-index:2;color:#fff;font-size:11.5px;letter-spacing:.08em;opacity:.85;
  text-shadow:0 1px 12px rgba(0,0,0,.5);
}
.feature-body{padding:clamp(28px,4vw,52px);display:flex;flex-direction:column;}
.f-tag{font-size:11px;letter-spacing:.2em;color:var(--accent);margin-bottom:14px;}
.f-title{font-size:clamp(28px,3.4vw,40px);font-weight:500;line-height:1.2;letter-spacing:-.01em;}
.f-desc{margin-top:14px;font-size:14.5px;line-height:1.8;color:var(--sub);}
.f-facts{display:flex;gap:26px;margin:24px 0 28px;flex-wrap:wrap;}
.fact{font-size:12px;color:var(--sub);letter-spacing:.04em;}
.fact b{display:block;font-size:15px;color:var(--ink);font-weight:500;margin-bottom:2px;}
.tabs{display:flex;gap:4px;padding:4px;background:var(--bg);border-radius:99px;width:fit-content;margin-bottom:24px;flex-wrap:wrap;}
.tab{padding:9px 18px;border-radius:99px;font-size:13px;color:var(--sub);transition:all .3s var(--ease);}
.tab.active{background:var(--surface);color:var(--ink);box-shadow:0 2px 10px rgba(20,19,15,.08);}
.panel{display:none;animation:fade .5s var(--ease);}
.panel.open{display:block;}
@keyframes fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.panel-list{display:flex;flex-direction:column;gap:0;}
.pline{padding:15px 0;border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:baseline;}
.pline:last-child{border-bottom:none;}
.pline-idx{font-size:11px;color:var(--accent);letter-spacing:.1em;min-width:26px;}
.pline-title{font-size:14.5px;font-weight:500;min-width:96px;}
.pline-text{font-size:13.5px;color:var(--sub);line-height:1.7;flex:1;}
@media(max-width:960px){.feature-top{grid-template-columns:1fr;} .feature-media{min-height:300px;aspect-ratio:4/3;height:auto;}}

/* ===== 时节 ===== */
.month-bar{display:grid;grid-template-columns:repeat(12,1fr);gap:2px;border-top:1px solid var(--line);padding-top:0;}
.month{
  padding:18px 6px 16px;text-align:center;border-radius:2px;
  transition:background .3s,color .3s;
}
.month .m-num{display:block;font-size:16px;font-weight:500;letter-spacing:.02em;}
.month .m-tag{display:block;font-size:10.5px;color:var(--sub);margin-top:4px;letter-spacing:.06em;}
.month:hover{background:rgba(20,19,15,.04);}
.month.active{background:var(--ink);border-radius:14px 14px 0 0;}
.month.active .m-num{color:#F6F4F0;}
.month.active .m-tag{color:rgba(246,244,240,.6);}
.season-panel{
  border-top:1px solid var(--line);padding-top:clamp(28px,4vh,44px);
  display:grid;grid-template-columns:1.2fr 2fr;gap:clamp(24px,4vw,64px);align-items:start;
}
.season-lead .s-month{font-size:clamp(26px,3vw,36px);font-weight:500;letter-spacing:-.01em;display:block;}
.season-lead .s-weather{font-size:13px;color:var(--sub);margin-top:10px;display:block;line-height:1.8;}
.season-list{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;}
.season-item{padding-top:16px;border-top:1px solid var(--line);}
.season-item .si-name{font-size:17px;font-weight:500;display:block;}
.season-item .si-why{font-size:13px;color:var(--sub);line-height:1.7;margin-top:6px;display:block;}
@media(max-width:960px){
  .month-bar{grid-template-columns:repeat(6,1fr);}
  .season-panel{grid-template-columns:1fr;}
  .season-list{grid-template-columns:1fr;}
}

/* ===== 全国名胜图集 ===== */
.gal-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(22px,3vw,34px) clamp(16px,2.2vw,26px);}
.tile{position:relative;display:block;width:100%;text-align:left;padding:0;}
.tile-media{position:relative;overflow:hidden;border-radius:16px;aspect-ratio:4/3;background:#EAE6DF;display:block;}
.tile-media img{width:100%;height:100%;object-fit:cover;transition:transform 1.3s var(--ease);}
.tile:hover .tile-media img{transform:scale(1.05);}
.tile-region{
  position:absolute;top:12px;left:12px;z-index:2;
  padding:5px 11px;border-radius:99px;font-size:10.5px;letter-spacing:.08em;
  background:rgba(255,255,255,.88);color:var(--ink);backdrop-filter:blur(6px);
}
.tile-zoom{
  position:absolute;right:12px;bottom:12px;z-index:2;
  padding:5px 11px;border-radius:99px;display:flex;align-items:center;justify-content:center;
  background:rgba(20,19,15,.55);color:#fff;font-size:10.5px;letter-spacing:.14em;
  backdrop-filter:blur(6px);opacity:.78;
  transition:opacity .4s var(--ease),background .4s var(--ease);
}
.tile:hover .tile-zoom{opacity:1;background:rgba(176,82,44,.88);}
.tile-cap{margin-top:12px;display:flex;justify-content:space-between;align-items:baseline;gap:10px;}
.tile-name{font-size:16px;font-weight:500;letter-spacing:.01em;transition:color .3s;}
.tile:hover .tile-name{color:var(--accent);}
.tile-loc{font-size:11.5px;color:var(--sub);letter-spacing:.06em;white-space:nowrap;}
@media(max-width:900px){.gal-grid{grid-template-columns:repeat(2,1fr);gap:22px 14px;}}
@media(max-width:720px){.gal-grid{grid-template-columns:repeat(2,1fr);gap:18px 12px;}
  .tile-name{font-size:14.5px;} .tile-loc{font-size:10.5px;}}

/* 图集工具条：搜索 + 分区 + 视图切换 */
.gal-tools{display:flex;flex-direction:column;gap:12px;align-items:flex-end;}
.gal-search{
  position:relative;display:flex;align-items:center;gap:9px;width:min(420px,100%);
  border:1px solid var(--line);border-radius:99px;background:var(--surface);
  padding:0 8px 0 15px;transition:border-color .3s var(--ease),box-shadow .3s var(--ease);
}
.gal-search:focus-within{border-color:var(--ink-soft);box-shadow:0 3px 18px rgba(20,19,15,.07);}
.gal-search svg{width:15px;height:15px;flex:none;opacity:.45;}
.gal-search input{
  border:none;outline:none;background:transparent;width:100%;padding:11px 0;
  font-family:inherit;font-size:13px;color:var(--ink);letter-spacing:.01em;
}
.gal-search input::placeholder{color:var(--sub);}
.gal-search input::-webkit-search-cancel-button{-webkit-appearance:none;display:none;}
.gal-clear{
  width:24px;height:24px;flex:none;border-radius:50%;font-size:14px;line-height:1;
  color:var(--sub);display:none;align-items:center;justify-content:center;transition:all .25s;
}
.gal-clear:hover{color:var(--ink);background:var(--bg);}
.gal-search.has-value .gal-clear{display:flex;}
.gal-status{
  display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap;
  padding:0 0 16px;font-size:11.5px;letter-spacing:.06em;color:var(--sub);
}
.gal-status b{font-weight:500;color:var(--ink-soft);}
.gal-empty{display:none;padding:52px 0 24px;}
.gal-empty.show{display:block;}
.gal-empty p{font-size:15px;color:var(--ink-soft);}
.gal-empty span{display:block;margin-top:10px;font-size:12.5px;color:var(--sub);}
.gal-views{display:flex;gap:3px;padding:3px;border:1px solid var(--line);border-radius:99px;background:var(--surface);}
.gal-view{padding:7px 16px;border-radius:99px;font-size:12.5px;color:var(--sub);letter-spacing:.04em;transition:all .3s var(--ease);}
.gal-view:hover{color:var(--ink);}
.gal-view.active{background:var(--ink);color:#F6F4F0;}
@media(max-width:1240px){.gal-tools{align-items:flex-start;width:100%;} .gal-search{width:min(520px,100%);} .chips{justify-content:flex-start;} .gal-views{align-self:flex-start;}}

/* 数据表视图 */
.gal-data{display:none;}
.gal-data.open{display:block;}
.data-meta{
  display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap;
  padding:14px 0 18px;font-size:11.5px;color:var(--sub);letter-spacing:.06em;
  border-top:1px solid var(--line);
}
.data-meta b{font-weight:500;color:var(--ink-soft);}
.data-export{
  font-size:11.5px;letter-spacing:.06em;color:var(--ink);border:1px solid var(--line);
  border-radius:99px;padding:7px 14px;background:var(--surface);transition:all .3s var(--ease);
}
.data-export:hover{border-color:var(--ink);}
.data-wrap{overflow-x:auto;border-bottom:1px solid var(--line);}
table.data{width:100%;border-collapse:collapse;min-width:1040px;}
table.data th{
  position:sticky;top:0;z-index:3;text-align:left;white-space:nowrap;
  font-size:11px;font-weight:400;letter-spacing:.14em;color:var(--sub);
  padding:0 14px 12px;background:var(--bg);border-bottom:1px solid var(--line);
  cursor:pointer;user-select:none;
}
table.data th:hover{color:var(--ink);}
table.data th.sortable::after{content:"↕";margin-left:7px;font-size:9px;opacity:.45;}
table.data th.sorted-asc::after{content:"↑";opacity:.9;color:var(--accent);}
table.data th.sorted-desc::after{content:"↓";opacity:.9;color:var(--accent);}
table.data th.plain{cursor:default;}
table.data th.plain::after{content:"";}
table.data td{
  padding:15px 14px;border-bottom:1px solid var(--line);font-size:13px;color:var(--ink-soft);
  vertical-align:top;line-height:1.6;
}
table.data tr.row{cursor:pointer;transition:background .25s;}
table.data tr.row:hover td{background:var(--surface);}
table.data tr.row:hover .td-name{color:var(--accent);}
.td-idx{display:block;font-size:11.5px;color:var(--sub);font-variant-numeric:tabular-nums;letter-spacing:.06em;}
.td-name{display:block;font-size:14.5px;font-weight:500;color:var(--ink);letter-spacing:.01em;transition:color .25s;}
.td-loc{display:block;font-size:11px;color:var(--sub);letter-spacing:.08em;margin-top:4px;}
.td-price{font-variant-numeric:tabular-nums;white-space:nowrap;font-size:13.5px;color:var(--ink);}
.td-hours,.td-best{font-size:12.5px;color:var(--sub);}
.td-whc{font-size:12px;color:var(--olive);white-space:nowrap;}
.data-note{padding:16px 0 0;font-size:11.5px;line-height:1.9;color:var(--sub);max-width:760px;}

/* 景点档案层 */
.sheet{
  position:fixed;inset:0;z-index:64;display:flex;align-items:center;justify-content:center;
  padding:clamp(12px,3.5vh,40px);background:rgba(20,19,15,.5);backdrop-filter:blur(12px);
  opacity:0;pointer-events:none;transition:opacity .4s var(--ease);
}
.sheet.open{opacity:1;pointer-events:auto;}
.sheet-card{
  position:relative;width:min(1180px,96vw);max-height:88svh;background:var(--surface);
  border-radius:22px;overflow:hidden;display:grid;grid-template-columns:.92fr 1.08fr;
  box-shadow:0 40px 110px -44px rgba(0,0,0,.7);
  transform:translateY(16px) scale(.985);transition:transform .5s var(--ease);
}
.sheet.open .sheet-card{transform:none;}
.sheet-media{position:relative;background:#1a1a18;min-height:0;}
.sheet-media img{width:100%;height:100%;object-fit:cover;display:block;}
.sheet-media .sheet-badge{
  position:absolute;left:18px;top:18px;padding:6px 12px;border-radius:99px;
  font-size:10.5px;letter-spacing:.12em;color:#fff;background:rgba(20,19,15,.55);
  backdrop-filter:blur(8px);
}
.sheet-body{overflow-y:auto;padding:clamp(22px,3vw,42px);-webkit-overflow-scrolling:touch;}
.sheet-kicker{font-size:10.5px;letter-spacing:.2em;color:var(--accent);text-transform:uppercase;}
.sheet-title{font-size:clamp(26px,3vw,34px);font-weight:500;letter-spacing:-.01em;line-height:1.2;margin:10px 0 6px;}
.sheet-loc{font-size:12px;letter-spacing:.14em;color:var(--sub);}
.sheet-tags{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px;}
.sheet-tag{font-size:11px;letter-spacing:.06em;color:var(--ink-soft);border:1px solid var(--line);border-radius:99px;padding:4px 10px;}
.sheet-intro{margin-top:20px;font-size:14.5px;line-height:1.95;color:var(--ink-soft);}
.sheet-facts{display:grid;grid-template-columns:1fr 1fr;gap:0 clamp(16px,2vw,30px);margin-top:26px;}
.fact-item{padding:13px 0;border-top:1px solid var(--line);}
.fact-item span{display:block;font-size:10.5px;letter-spacing:.16em;color:var(--sub);}
.fact-item b{display:block;font-size:14px;font-weight:500;color:var(--ink);margin-top:6px;line-height:1.55;}
.sheet-tips{margin-top:26px;padding-top:18px;border-top:1px solid var(--line);}
.sheet-tips .st-label{font-size:10.5px;letter-spacing:.18em;color:var(--sub);}
.sheet-tips ul{margin-top:10px;list-style:none;}
.sheet-tips li{font-size:13px;line-height:1.85;color:var(--ink-soft);padding-left:20px;position:relative;}
.sheet-tips li::before{content:"";position:absolute;left:0;top:.8em;width:9px;height:1px;background:var(--accent);}
.sheet-src{margin-top:22px;font-size:11px;line-height:1.8;color:var(--sub);}
.sheet-src a{color:var(--ink);border-bottom:1px solid var(--line);}
.sheet-nav{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:26px;padding-top:18px;border-top:1px solid var(--line);}
.sheet-nav button{font-size:12px;letter-spacing:.08em;color:var(--ink-soft);padding:9px 4px;transition:color .25s;}
.sheet-nav button:hover{color:var(--accent);}
.sheet-close{
  position:absolute;right:14px;top:14px;z-index:4;width:38px;height:38px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;font-size:17px;
  background:rgba(255,255,255,.9);color:var(--ink);backdrop-filter:blur(6px);
  box-shadow:0 4px 16px rgba(0,0,0,.12);transition:background .25s;
}
.sheet-close:hover{background:#fff;}
@media(max-width:900px){
  .sheet{padding:0;align-items:stretch;}
  .sheet-card{width:100%;max-height:100svh;height:100svh;border-radius:0;grid-template-columns:1fr;grid-template-rows:38svh 1fr;}
  .sheet-close{right:12px;top:12px;}
  .sheet-media img{object-position:center;}
  .sheet-facts{grid-template-columns:1fr 1fr;}
  .sheet-body{padding:20px 18px 30px;}
}

/* 大图浏览层 */
.lb{
  position:fixed;inset:0;z-index:80;display:flex;align-items:center;justify-content:center;
  background:rgba(16,15,13,.95);backdrop-filter:blur(12px);
  opacity:0;pointer-events:none;transition:opacity .4s var(--ease);
}
.lb.open{opacity:1;pointer-events:auto;}
.lb figure{max-width:min(1120px,90vw);margin:0;text-align:center;transform:scale(.97);transition:transform .5s var(--ease);}
.lb.open figure{transform:none;}
.lb img{max-width:100%;max-height:72vh;border-radius:12px;object-fit:contain;box-shadow:0 30px 80px -30px rgba(0,0,0,.9);}
.lb figcaption{color:#EDE8DF;margin-top:18px;}
.lb-name{display:block;font-size:17px;font-weight:500;letter-spacing:.03em;}
.lb-loc{display:block;font-size:11.5px;letter-spacing:.16em;opacity:.6;margin-top:6px;}
.lb-close,.lb-arrow{
  position:absolute;display:flex;align-items:center;justify-content:center;
  color:#EDE8DF;border:1px solid rgba(237,232,223,.22);border-radius:50%;
  transition:background .3s,border-color .3s;
}
.lb-close{top:26px;right:26px;width:44px;height:44px;font-size:18px;}
.lb-arrow{top:50%;transform:translateY(-50%);width:46px;height:46px;font-size:16px;}
.lb-prev{left:clamp(12px,3vw,40px);}
.lb-next{right:clamp(12px,3vw,40px);}
.lb-close:hover,.lb-arrow:hover{background:rgba(237,232,223,.12);border-color:rgba(237,232,223,.5);}
@media(max-width:720px){
  .lb-arrow{width:38px;height:38px;top:auto;bottom:26px;transform:none;}
  .lb-prev{left:20px;} .lb-next{right:20px;}
  .lb img{max-height:62vh;}
}

/* ===== 锦囊 ===== */
.notes{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(20px,3vw,40px);}
.note{padding-top:26px;border-top:1px solid var(--ink);}
.note-num{font-size:11px;letter-spacing:.2em;color:var(--sub);}
.note-title{font-size:20px;font-weight:500;margin:14px 0 16px;}
.note ul{list-style:none;display:flex;flex-direction:column;gap:11px;}
.note li{font-size:13.5px;line-height:1.75;color:var(--sub);padding-left:14px;position:relative;}
.note li::before{content:"";position:absolute;left:0;top:.72em;width:5px;height:1px;background:var(--accent);}
@media(max-width:860px){.notes{grid-template-columns:1fr;gap:36px;}}

/* ===== 页脚 ===== */
.footer{background:var(--ink);color:#EDE8DF;padding:clamp(48px,8vh,88px) 0 36px;margin-top:clamp(40px,8vh,90px);}
.f-top{display:flex;justify-content:space-between;gap:40px;flex-wrap:wrap;padding-bottom:clamp(36px,6vh,60px);border-bottom:1px solid rgba(237,232,223,.14);}
.f-brand{font-size:clamp(26px,3.4vw,40px);font-weight:500;letter-spacing:.1em;}
.f-slogan{font-size:13px;opacity:.6;margin-top:12px;letter-spacing:.04em;}
.f-cols{display:flex;gap:clamp(32px,5vw,80px);flex-wrap:wrap;}
.f-col{display:flex;flex-direction:column;gap:9px;}
.f-col .fc-label{font-size:11px;letter-spacing:.2em;opacity:.45;margin-bottom:6px;}
.f-col a{font-size:13px;opacity:.72;transition:opacity .25s;}
.f-col a:hover{opacity:1;}
.f-bottom{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;padding-top:26px;font-size:11.5px;opacity:.44;letter-spacing:.04em;line-height:1.8;}
.f-bottom span{max-width:640px;}

/* 回到顶部 */
.to-top{
  position:fixed;right:24px;bottom:24px;z-index:60;
  width:44px;height:44px;border-radius:50%;background:rgba(20,19,15,.86);color:#F6F4F0;
  display:flex;align-items:center;justify-content:center;font-size:15px;
  opacity:0;pointer-events:none;transform:translateY(10px);
  transition:opacity .4s var(--ease),transform .4s var(--ease);backdrop-filter:blur(8px);
}
.to-top.show{opacity:1;pointer-events:auto;transform:none;}

/* 揭示动画：默认可见，进入视口时播放一次上浮 */
.reveal{opacity:1;}
.reveal.in{animation:rise .95s var(--ease) both;}
@keyframes rise{from{opacity:0;transform:translateY(22px);}to{opacity:1;transform:none;}}
@media(prefers-reduced-motion:reduce){
  .reveal.in{animation:none;}
  html{scroll-behavior:auto;}
  .hero-img{transform:none!important;}
}
/* ===== 地图 / 对比 / 清单 ===== */
.gal-map,.gal-compare{display:none;}
.gal-map.open,.gal-compare.open{display:block;}

.gal-map{position:relative;border:1px solid var(--line);border-radius:22px;background:var(--surface);padding:clamp(10px,1.6vw,22px) clamp(8px,1.4vw,20px) 6px;overflow:hidden;}
.note-tight{display:none;}
@media(max-width:720px){.note-wide{display:none;}.note-tight{display:inline;}}
.map-note{position:absolute;right:18px;top:16px;font-size:10.5px;letter-spacing:.1em;color:var(--sub);}
.gp{width:100%;height:auto;display:block;}
.gal-map .gp-wrap{overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;}
.gp-grid line{stroke:#E7E2D7;stroke-width:.7;}
.gp-axis text{font-size:8px;fill:#A79E90;letter-spacing:.1em;}
.gp-dot{cursor:pointer;}
.gp-dot circle{fill:var(--dot-c,#B0522C);transition:r .25s var(--ease),opacity .3s;}
.gp-dot:hover circle{r:7.5;}
.gp-dot text{font-size:10.5px;fill:#3A3730;}
.gp-dot:hover text{fill:#B0522C;}
.gp-dot.dim{opacity:.15;pointer-events:none;}
.map-legend{display:flex;flex-wrap:wrap;gap:6px 18px;padding:12px 10px 16px;border-top:1px solid var(--line);margin-top:4px;}
.map-legend.compact{display:grid;grid-template-columns:1fr 1fr;gap:0 14px;padding:6px 4px 10px;}
.lg-item{display:flex;align-items:center;gap:7px;padding:6px 2px;width:100%;text-align:left;color:var(--ink-soft);font-size:11.5px;letter-spacing:.03em;transition:color .25s var(--ease);}
.lg-item:hover{color:var(--ink);}
.lg-item b{font-weight:400;color:var(--sub);font-size:9.5px;letter-spacing:.06em;font-variant-numeric:tabular-nums;}
.lg-item i{width:6px;height:6px;border-radius:50%;flex:none;}
.map-legend span{display:flex;align-items:center;gap:7px;font-size:10.5px;letter-spacing:.08em;color:var(--sub);}
.map-legend i{width:7px;height:7px;border-radius:50%;display:block;}

/* 对比 */
.cmp-head{display:flex;align-items:flex-end;gap:clamp(10px,1.6vw,22px);padding:2px 0 18px;flex-wrap:wrap;border-bottom:1px solid var(--line);}
.cmp-pick{flex:1;min-width:170px;}
.cmp-pick span{display:block;font-size:10.5px;letter-spacing:.16em;color:var(--sub);margin-bottom:8px;}
.cmp-pick select{
  width:100%;font-family:inherit;font-size:14px;color:var(--ink);
  border:1px solid var(--line);border-radius:12px;padding:12px 36px 12px 14px;
  appearance:none;-webkit-appearance:none;
  background-color:var(--surface);
  background-image:linear-gradient(45deg,transparent 50%,#78726A 50%),linear-gradient(135deg,#78726A 50%,transparent 50%);
  background-position:calc(100% - 20px) 52%,calc(100% - 14px) 52%;
  background-size:6px 6px,6px 6px;background-repeat:no-repeat;
}
.cmp-vs{font-size:11px;letter-spacing:.2em;color:var(--sub);padding-bottom:14px;}
.cmp-hero{display:grid;grid-template-columns:1fr 1fr;gap:clamp(10px,1.8vw,26px);margin-top:22px;}
.cmp-hero figure{margin:0;}
.cmp-hero img{width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:14px;background:#EAE6DF;}
.cmp-hero figcaption{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-top:10px;}
.cmp-hero b{font-size:15px;font-weight:500;}
.cmp-hero span{font-size:10.5px;color:var(--sub);letter-spacing:.1em;white-space:nowrap;}
.cmp-table{margin-top:12px;border-top:1px solid var(--line);}
.cmp-row{display:grid;grid-template-columns:96px 1fr 1fr;gap:clamp(10px,1.8vw,26px);padding:13px 0;border-bottom:1px solid var(--line);}
.cr-label{font-size:10.5px;letter-spacing:.14em;color:var(--sub);padding-top:2px;}
.cr-val{font-size:13px;line-height:1.75;color:var(--ink-soft);}
.cr-val.diff{color:var(--ink);font-weight:500;}
@media(max-width:720px){.cmp-row{grid-template-columns:72px 1fr 1fr;gap:8px;} .cr-val{font-size:12px;}}

/* 清单按钮与抽屉 */
.list-fab{
  position:fixed;left:clamp(14px,2.4vw,28px);bottom:clamp(14px,2.4vw,28px);z-index:42;
  display:flex;align-items:center;gap:9px;padding:10px 17px;border-radius:99px;
  background:var(--surface);border:1px solid var(--line);color:var(--ink);
  font-size:12.5px;letter-spacing:.06em;box-shadow:0 12px 30px -14px rgba(20,19,15,.3);
  transition:all .3s var(--ease);
}
.list-fab:hover{border-color:var(--ink-soft);transform:translateY(-1px);}
.list-fab b{font-weight:500;color:var(--accent);font-variant-numeric:tabular-nums;}
.drawer-veil{position:fixed;inset:0;z-index:60;background:rgba(20,19,15,.4);backdrop-filter:blur(6px);opacity:0;pointer-events:none;transition:opacity .4s var(--ease);}
.drawer-veil.open{opacity:1;pointer-events:auto;}
.drawer{
  position:fixed;right:0;top:0;bottom:0;width:min(400px,92vw);z-index:61;
  background:var(--surface);display:flex;flex-direction:column;
  transform:translateX(100%);transition:transform .5s var(--ease);
  box-shadow:-30px 0 80px -40px rgba(0,0,0,.45);
}
.drawer.open{transform:none;}
.dr-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:24px 22px 16px;border-bottom:1px solid var(--line);}
.dr-title{font-size:19px;font-weight:500;}
.dr-sub{font-size:11px;color:var(--sub);margin-top:6px;letter-spacing:.05em;}
.dr-close{width:32px;height:32px;flex:none;border-radius:50%;font-size:15px;background:var(--bg);color:var(--ink);}
.dr-list{flex:1;overflow-y:auto;padding:6px 22px;}
.dr-item{display:flex;gap:12px;align-items:center;padding:13px 0;border-bottom:1px solid var(--line);}
.dr-item img{width:46px;height:46px;border-radius:10px;object-fit:cover;flex:none;background:#EAE6DF;}
.dr-info{min-width:0;}
.di-name{display:block;font-size:13.5px;}
.di-loc{display:block;font-size:10px;color:var(--sub);letter-spacing:.1em;margin-top:3px;}
.di-price{display:block;font-size:11.5px;color:var(--ink-soft);margin-top:4px;}
.di-x{margin-left:auto;width:26px;height:26px;flex:none;border-radius:50%;color:var(--sub);font-size:14px;}
.dr-empty{padding:38px 0;font-size:13px;color:var(--sub);line-height:1.9;}
.dr-foot{padding:16px 22px 22px;border-top:1px solid var(--line);}
.dr-people{display:flex;align-items:center;gap:10px;font-size:11px;color:var(--sub);letter-spacing:.08em;}
.dr-people button{width:26px;height:26px;border-radius:50%;border:1px solid var(--line);font-size:14px;line-height:1;color:var(--ink-soft);}
.dr-people .pval{font-size:13px;color:var(--ink);min-width:14px;text-align:center;}
.dr-sum{display:flex;justify-content:space-between;align-items:baseline;margin-top:16px;}
.dr-sum span{font-size:11px;color:var(--sub);letter-spacing:.08em;}
.dr-sum b{font-size:21px;font-weight:500;font-variant-numeric:tabular-nums;}
.dr-note{font-size:10.5px;color:var(--sub);line-height:1.8;margin-top:8px;}
.dr-actions{display:flex;gap:9px;margin-top:14px;}
.dr-btn{flex:1;padding:11px;border-radius:11px;font-size:12px;letter-spacing:.08em;border:1px solid var(--line);color:var(--ink-soft);}
.dr-btn.primary{background:var(--ink);border-color:var(--ink);color:#F6F4F0;}

/* 档案里的加入清单 */
.sheet-actions{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap;}
.sheet-add{padding:9px 16px;border-radius:99px;border:1px solid var(--line);font-size:12px;letter-spacing:.06em;color:var(--ink-soft);transition:all .3s var(--ease);}
.sheet-add:hover{border-color:var(--ink);color:var(--ink);}
.sheet-add.on{background:var(--ink);border-color:var(--ink);color:#F6F4F0;}





/* ===== 动效：统一节奏与缓动 ===== */
:root{
  --ease-out:cubic-bezier(.22,.61,.36,1);
  --ease-soft:cubic-bezier(.4,0,.2,1);
  --ease-sheet:cubic-bezier(.32,.72,0,1);
}
html{scroll-padding-top:calc(var(--nav-h) + 14px);}

/* 进入视口：短位移 + 缓出，只播一次（延迟由脚本按同组顺序给） */
@keyframes rise{from{opacity:0;transform:translate3d(0,16px,0);}to{opacity:1;transform:none;}}
.reveal.in{animation:rise .82s var(--ease) both;}

/* 首屏：文字自上而下依次浮现 */
@keyframes heroIn{from{opacity:0;transform:translate3d(0,20px,0);}to{opacity:1;transform:none;}}
.hero .kicker{animation:heroIn 1s var(--ease) .04s both;}
.hero h1{animation:heroIn 1.1s var(--ease) .12s both;}
.hero .hero-sub{animation:heroIn 1.1s var(--ease) .22s both;}
.hero .hero-actions{animation:heroIn 1.1s var(--ease) .32s both;}
.hero .hero-foot{animation:heroIn 1.2s var(--ease) .44s both;}

/* 交互反馈：短、可感知，但不抢注意力 */
.nav{transition:border-color .45s var(--ease-soft),background-color .45s var(--ease-soft),box-shadow .45s var(--ease-soft);}
.nav.scrolled{box-shadow:0 12px 30px -30px rgba(20,19,15,.5);}
.btn{transition:transform .4s var(--ease),background-color .3s var(--ease-soft),border-color .3s var(--ease-soft),color .3s var(--ease-soft);}
.btn:active{transform:translateY(-1px) scale(.985);}
.tab{transition:background-color .28s var(--ease-soft),color .28s var(--ease-soft),box-shadow .4s var(--ease-soft);}
.chip{transition:background-color .26s var(--ease-soft),color .26s var(--ease-soft),border-color .26s var(--ease-soft),transform .18s var(--ease-out);}
.gal-view{transition:background-color .28s var(--ease-soft),color .28s var(--ease-soft),transform .18s var(--ease-out);}
.month{transition:background-color .32s var(--ease-soft),color .32s var(--ease-soft),border-radius .32s var(--ease-soft);}
.chip:active,.gal-view:active,.tab:active,.month:active{transform:scale(.97);}
.gal-search{transition:border-color .3s var(--ease-soft),box-shadow .4s var(--ease-soft);}
.list-fab{transition:transform .4s var(--ease),border-color .3s var(--ease-soft),box-shadow .4s var(--ease-soft);}
.to-top{transition:opacity .45s var(--ease-soft),transform .45s var(--ease-sheet);}

/* 图集：悬停只放大图片，按压缩一点点 */
.tile-media{transition:transform .5s var(--ease-out);}
.tile-media img{transition:transform 1s var(--ease-out),filter .6s var(--ease-soft);}
.tile:hover .tile-media img{transform:scale(1.045);}
.tile:active .tile-media{transform:scale(.994);}

/* 攻略 tab 与筛选后的轻淡入 */
@keyframes panelIn{from{opacity:0;transform:translate3d(0,10px,0);}to{opacity:1;transform:none;}}
.panel{animation:panelIn .4s var(--ease-out) both;}
@keyframes viewIn{from{opacity:0;transform:translate3d(0,12px,0);}to{opacity:1;transform:none;}}
.gal-data.open,.gal-compare.open,.gal-map.open{animation:viewIn .42s var(--ease-out) both;}
.gal-grid.view-in,.season-list.view-in{animation:viewIn .4s var(--ease-out) both;}
@keyframes tileIn{from{opacity:0;transform:translate3d(0,10px,0) scale(.995);}to{opacity:1;transform:none;}}
.tile.tile-in{animation:tileIn .42s var(--ease-out) both;}
@keyframes rowIn{from{opacity:0;}to{opacity:1;}}
.data tbody tr{animation:rowIn .28s var(--ease-soft) both;}

/* 景点档案层：整层淡入，卡片轻推上来，正文元素依次出现 */
.sheet{transition:opacity .38s var(--ease-soft);}
.sheet-card{transform:translate3d(0,24px,0) scale(.984);transition:transform .62s var(--ease-sheet);}
.sheet .sheet-body{transition:opacity .2s var(--ease-soft),transform .2s var(--ease-soft);}
.sheet.swapping .sheet-body{opacity:.12;transform:translate3d(0,6px,0);}
@keyframes sheetIn{from{opacity:0;transform:translate3d(0,10px,0);}to{opacity:1;transform:none;}}
.sheet.open .sheet-kicker{animation:sheetIn .5s var(--ease-out) .06s both;}
.sheet.open .sheet-title{animation:sheetIn .5s var(--ease-out) .1s both;}
.sheet.open .sheet-tags{animation:sheetIn .5s var(--ease-out) .16s both;}
.sheet.open .sheet-actions{animation:sheetIn .5s var(--ease-out) .2s both;}
.sheet.open .sheet-intro{animation:sheetIn .55s var(--ease-out) .24s both;}
.sheet.open .sheet-facts{animation:sheetIn .55s var(--ease-out) .28s both;}
.sheet.open .sheet-tips{animation:sheetIn .55s var(--ease-out) .32s both;}
.sheet.open .sheet-src{animation:sheetIn .55s var(--ease-out) .36s both;}
.sheet.open .sheet-nav{animation:sheetIn .55s var(--ease-out) .4s both;}

/* 清单抽屉与大图浏览层 */
.drawer{transition:transform .58s var(--ease-sheet);}
.drawer-veil{transition:opacity .36s var(--ease-soft);}
.lb{transition:opacity .4s var(--ease-soft);}
.lb figure{transition:transform .62s var(--ease-sheet);}

/* 系统开了「减少动态效果」就全部停掉 */
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{
    animation-duration:.001ms!important;animation-delay:0ms!important;
    transition-duration:.001ms!important;transition-delay:0ms!important;
    scroll-behavior:auto!important;
  }
  .reveal.in{animation:none!important;}
  .hero .kicker,.hero h1,.hero .hero-sub,.hero .hero-actions,.hero .hero-foot{opacity:1!important;transform:none!important;}
}

/* ===== 预约与闭馆 ===== */
.book{border-top:1px solid var(--line);margin-top:clamp(6px,1vw,14px);}
.book-head,.book-row{display:grid;grid-template-columns:.86fr 1.54fr 1.5fr;gap:clamp(12px,2.2vw,30px);align-items:baseline;}
.book-head{padding:12px 0 10px;border-bottom:1px solid var(--line);}
.book-head span{font-size:10.5px;letter-spacing:.18em;color:var(--sub);}
.book-row{padding:20px 0;border-bottom:1px solid var(--line);transition:background-color .3s var(--ease-soft);}
.book-row:hover{background:rgba(20,19,15,.018);}
.book-name{font-size:16px;font-weight:500;letter-spacing:.01em;}
.book-name em{display:block;font-style:normal;font-size:10.5px;letter-spacing:.1em;color:var(--sub);margin-top:5px;}
.book-how,.book-warn{font-size:13px;line-height:1.85;color:var(--ink-soft);}
.book-warn{color:var(--sub);}
.book-how b{font-weight:500;color:var(--ink);}
.book-link{
  display:inline-flex;align-items:center;gap:4px;font-size:10.5px;letter-spacing:.08em;
  color:var(--accent);border-bottom:1px solid rgba(176,82,44,.28);padding-bottom:1px;transition:border-color .25s;
}
.book-link:hover{border-bottom-color:var(--accent);}
.book-meta{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--sub);letter-spacing:.05em;line-height:1.9;}
.book-meta span:first-child{font-size:10.5px;letter-spacing:.18em;}
.fineprint{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(18px,3vw,40px);padding-top:clamp(24px,3vh,36px);}
.fineprint div{font-size:11.5px;line-height:1.95;color:var(--sub);}
.fineprint b{display:block;font-size:11px;font-weight:500;letter-spacing:.14em;color:var(--ink-soft);margin-bottom:6px;}
@media(max-width:820px){
  .book-head{display:none;}
  .book-row{grid-template-columns:1fr;gap:8px;padding:18px 0;}
  .book-name{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap;}
  .book-name em{margin-top:0;}
  .fineprint{grid-template-columns:1fr;gap:16px;}
  .book-meta{display:none;}
}

/* 档案：复制要点与快捷键提示 */
.sheet-hint{font-size:10.5px;letter-spacing:.06em;color:var(--sub);}
.sheet-hint kbd{
  font-family:inherit;font-size:10px;letter-spacing:.04em;color:var(--ink-soft);
  border:1px solid var(--line);border-radius:5px;padding:1px 5px;margin:0 2px;background:var(--bg);
}

/* 打印：只留内容，去掉所有浮层与固定件 */
@media print{
  .nav,.to-top,.list-fab,.drawer,.drawer-veil,.lb,.sheet-close,.sheet-nav,.sheet-actions,
  .hero,.gal-tools,.gal-status,.gal-empty,.map-note,.gal-view,.data-meta button{display:none!important;}
  body{background:#fff;color:#111;}
  .sheet{position:static;opacity:1!important;background:none;backdrop-filter:none;padding:0;display:block;}
  .sheet-card{box-shadow:none;border-radius:0;max-height:none;display:block;transform:none!important;}
  .sheet-media{display:none;}
  .sheet-body{overflow:visible;padding:0;}
  .data-wrap{max-height:none;overflow:visible;}
  .data tbody tr{animation:none;}
  a{color:#111;}
}

/* ===== 联网：档案里的实时天气 ===== */
.sheet-live{
  display:flex;align-items:flex-start;gap:9px;margin-top:18px;padding:11px 14px;border-radius:12px;
  font-size:12.5px;line-height:1.75;color:var(--ink-soft);background:rgba(108,115,88,.08);
  transition:background-color .4s var(--ease-soft),color .4s var(--ease-soft);
}
.sheet-live.idle{background:rgba(20,19,15,.035);color:var(--sub);}
.sheet-live .dot{width:6px;height:6px;border-radius:50%;background:var(--olive);flex:none;margin-top:8px;}
.sheet-live.idle .dot{background:#C3BCB0;}
.sheet-live .dot.live{animation:livePulse 2.4s var(--ease-soft) infinite;}
.sheet-live b{font-weight:500;color:var(--ink);}
.sheet-live em{font-style:normal;color:var(--sub);font-size:11.5px;letter-spacing:.03em;}
@keyframes livePulse{0%,100%{opacity:1;transform:scale(1);}50%{opacity:.45;transform:scale(.8);}}
.sheet.open .sheet-live{animation:sheetIn .5s var(--ease-out) .26s both;}
@media(prefers-reduced-motion:reduce){.sheet-live .dot.live{animation:none;}}
@media(max-width:640px){.sheet-live{font-size:12px;padding:10px 12px;}}"""

# ---------------------------------------------------------------- 脚本（内嵌原生 JS，无构建步骤）

APP_JS = r"""

/* ===== 导航与滚动 ===== */
const nav = document.getElementById('nav');
const toTop = document.getElementById('toTop');
const heroImg = document.getElementById('heroImg');

function onScroll(){
  const y = window.scrollY;
  nav.classList.toggle('scrolled', y > 24);
  toTop.classList.toggle('show', y > window.innerHeight * 0.8);
  if (heroImg && !reduceMotion && y < window.innerHeight * 1.2){
    heroImg.style.transform = 'translate3d(0,' + (y * 0.16) + 'px,0)';
  }
}
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let ticking = false;
window.addEventListener('scroll', function(){
  if (!ticking){
    window.requestAnimationFrame(function(){ onScroll(); ticking = false; });
    ticking = true;
  }
}, {passive:true});
onScroll();

toTop.addEventListener('click', function(){
  window.scrollTo({top:0, behavior: reduceMotion ? 'auto' : 'smooth'});
});

/* ===== 揭示动画 ===== */
const revealEls = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window && !reduceMotion){
  const io = new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if (!e.isIntersecting) return;
      const el = e.target;
      /* 同组元素按顺序错开 70ms，最多 5 个，避免整块同时弹出来 */
      const group = Array.prototype.filter.call(el.parentNode ? el.parentNode.children : [], function(n){
        return n.classList && n.classList.contains('reveal');
      });
      const idx = Math.max(0, group.indexOf(el));
      el.style.animationDelay = (Math.min(idx, 5) * 70) + 'ms';
      el.classList.add('in');
      io.unobserve(el);
    });
  }, {threshold:0, rootMargin:'0px 0px -6% 0px'});
  revealEls.forEach(function(el){
    io.observe(el);
  });
}

/* ===== 目的地筛选 ===== */
const chips = document.getElementById('chips');
const cards = Array.prototype.slice.call(document.querySelectorAll('#destGrid .card'));
chips.addEventListener('click', function(e){
  const btn = e.target.closest('.chip');
  if (!btn) return;
  chips.querySelectorAll('.chip').forEach(function(c){ c.classList.remove('active'); });
  btn.classList.add('active');
  const region = btn.dataset.region;
  cards.forEach(function(card){
    const match = region === 'all' || card.dataset.region === region;
    card.style.display = match ? '' : 'none';
  });
});

/* ===== 攻略 tabs ===== */
const tabs = document.getElementById('tabs');
tabs.addEventListener('click', function(e){
  const btn = e.target.closest('.tab');
  if (!btn) return;
  tabs.querySelectorAll('.tab').forEach(function(t){ t.classList.remove('active'); });
  btn.classList.add('active');
  document.querySelectorAll('.panel').forEach(function(p){ p.classList.remove('open'); });
  const target = document.getElementById(btn.dataset.panel);
  if (target) target.classList.add('open');
});

/* ===== 逐月推荐 ===== */
const months = [
  {m:'一月', tag:'雪', w:'北方最冷，南方的海岛刚好。',
   list:[['哈尔滨','冰雪大世界与中央大街，穿最厚的一套。'],['三亚','20℃ 以上，避开春节人潮就选月初。'],['长白山','滑雪季正盛，雪场之外的温泉也不错。']]},
  {m:'二月', tag:'寒', w:'依旧是南暖北寒，机票是全年低点。',
   list:[['昆明','四季如春，适合作为云南第一站。'],['厦门','街头巷尾都慢，海风不刺骨。'],['三亚','春节后价格回落，海水最清。']]},
  {m:'三月', tag:'春', w:'江南回暖，油菜花从南往北开。',
   list:[['婺源','油菜花期，村落与梯田最上镜。'],['杭州','苏堤春晓，早起的西湖最好。'],['扬州','早茶配瘦西湖，一天安排得刚好。']]},
  {m:'四月', tag:'花', w:'最舒服的过渡月，人还没到最多。',
   list:[['苏州','园林与平江路，雨天也好看。'],['杭州','清明前后茶山新绿。'],['桂林','雨水多但山水最润，竹筏价格低。']]},
  {m:'五月', tag:'暖', w:'南方开始热，高原进入好时节。',
   list:[['大理','雨季前，洱海环湖最舒服。'],['丽江','白天二十度左右，夜里要加衣。'],['桂林','漓江水量足，适合坐船。']]},
  {m:'六月', tag:'夏', w:'避暑是关键词，往高处和北边走。',
   list:[['喀什','日照长，晚上九点才天黑。'],['青海湖','环湖骑行季开始，昼夜温差大。'],['呼伦贝尔','草原刚绿，蚊虫还没到高峰。']]},
  {m:'七月', tag:'暑', w:'最热的一个月，去草原和高原。',
   list:[['青海湖','油菜花与湖岸同时在线。'],['甘南','草原、寺庙与凉爽的夏天。'],['贵阳','避暑之都，周边瀑布多。']]},
  {m:'八月', tag:'凉', w:'仍是旺季，选西北线更稳妥。',
   list:[['喀纳斯','湖与森林最浓的颜色。'],['呼伦贝尔','草原最盛，牧草正高。'],['青岛','海风解暑，记得避开周末。']]},
  {m:'九月', tag:'秋', w:'全国最均衡的月份，去哪都不亏。',
   list:[['敦煌','暑气退去，鸣沙山的日落最好看。'],['喀什','秋高气爽，老城光线柔和。'],['喀纳斯','初雪与金黄同时出现。']]},
  {m:'十月', tag:'金', w:'秋色巅峰，也是摄影季。',
   list:[['敦煌','胡杨与沙漠，白天温度正好。'],['婺源','晒秋与徽派村落。'],['西安','城墙与银杏，适合古城漫步。']]},
  {m:'十一月', tag:'霜', w:'南方转凉，滇西进入最舒服的时候。',
   list:[['大理','旱季开始，日照稳定。'],['厦门','二十度上下，穿一件外套就够。'],['成都','阴天多，但茶馆照样坐得满。']]},
  {m:'十二月', tag:'冬', w:'北方已入深冬，南方刚好是最舒服的季节。',
   list:[['厦门','冬季均温 15℃，老别墅区适合慢慢走。'],['西双版纳','旱季，热带雨林与夜市都舒服。'],['泉州','老城、寺庙与小吃，人少价低。']]}
];

const monthBar = document.getElementById('monthBar');
const seasonMonth = document.getElementById('seasonMonth');
const seasonWeather = document.getElementById('seasonWeather');
const seasonList = document.getElementById('seasonList');

months.forEach(function(item, i){
  const btn = document.createElement('button');
  btn.className = 'month' + (i === 11 ? ' active' : '');
  btn.dataset.index = String(i);
  btn.innerHTML = '<span class="m-num">' + (i + 1) + '</span><span class="m-tag">' + item.tag + '</span>';
  monthBar.appendChild(btn);
});

function renderSeason(i, animate){
  const item = months[i];
  seasonMonth.textContent = item.m;
  seasonWeather.textContent = item.w;
  seasonList.innerHTML = item.list.map(function(x){
    return '<div class="season-item"><span class="si-name">' + x[0] + '</span><span class="si-why">' + x[1] + '</span></div>';
  }).join('');
  monthBar.querySelectorAll('.month').forEach(function(b){
    b.classList.toggle('active', Number(b.dataset.index) === i);
  });
  if (animate && !reduceMotion){
    seasonList.classList.remove('view-in');
    void seasonList.offsetWidth;
    seasonList.classList.add('view-in');
  }
}

monthBar.addEventListener('click', function(e){
  const btn = e.target.closest('.month');
  if (!btn) return;
  renderSeason(Number(btn.dataset.index), true);
});

renderSeason(11);

/* ===== 景区数据库（18 条记录，均为真实公开数据） ===== */
/* 数据来自 SQLite，由模板注入；搜索时通过 /api/spots 覆盖 visibleSet */
const SPOTS = window.YUANSHAN_SPOTS || [];

SPOTS.forEach(function(s, i){ s.order = i + 1; });
const spotMap = {};
SPOTS.forEach(function(s){ spotMap[s.name] = s; });

/* ===== 名胜图集：分区筛选 + 视图切换 ===== */
const galChips = document.getElementById('galChips');
const tiles = Array.prototype.slice.call(document.querySelectorAll('#galGrid .tile'));
const galData = document.getElementById('galData');
const galGrid = document.getElementById('galGrid');
const galSearch = document.getElementById('galSearch');
const galSearchWrap = document.getElementById('galSearchWrap');
const galClear = document.getElementById('galClear');
const galStatus = document.getElementById('galStatus');
const galEmpty = document.getElementById('galEmpty');

let activeRegion = 'all';
let activeView = 'grid';
let query = '';

/* ===== 搜索与筛选：交给后端 SQLite ===== */
let visibleSet = null;      // null 表示全部可见
let searchToken = 0;        // 防止慢请求覆盖新结果

function spotVisible(s){
  if (!s) return false;
  return visibleSet === null || visibleSet.has(s.name);
}

let debounceTimer = null;

function applyFilters(immediate){
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(function(){ requestSpots(); }, immediate ? 0 : 140);
}

function requestSpots(){
  const token = ++searchToken;
  const params = new URLSearchParams();
  if (query) params.set('q', query);
  if (activeRegion !== 'all') params.set('region', activeRegion);

  fetch('/api/spots?' + params.toString())
    .then(function(r){ return r.json(); })
    .then(function(data){
      if (token !== searchToken) return;
      visibleSet = new Set(data.items.map(function(s){ return s.name; }));
      renderFiltered();
    })
    .catch(function(){
      if (token !== searchToken) return;
      visibleSet = null;
      renderFiltered();
    });
}

/* 用当前 visibleSet 刷新四个视图 */
let lastVisibleKey = null;

/* 筛选结果变了，才让屏幕里的图块轻轻浮现一次；首屏交给滚动揭示 */
function pulseTiles(){
  if (reduceMotion) return;
  const shown = tiles.filter(function(t){ return t.style.display !== 'none'; });
  const key = shown.map(function(t){ return t.dataset.name; }).join('|');
  const firstRun = lastVisibleKey === null;
  if (key === lastVisibleKey) return;
  lastVisibleKey = key;
  if (firstRun) return;

  const vh = window.innerHeight;
  shown.slice(0, 12).forEach(function(t, i){
    const r = t.getBoundingClientRect();
    if (r.top > vh || r.bottom < 0) return;
    t.classList.remove('tile-in');
    void t.offsetWidth;
    t.style.animationDelay = Math.min(i, 8) * 22 + 'ms';
    t.classList.add('tile-in');
  });
}

function renderFiltered(){
  tiles.forEach(function(t){
    t.style.display = spotVisible(spotMap[t.dataset.name]) ? '' : 'none';
  });
  renderTable();
  const n = currentCount();
  updateStatus(n);
  galEmpty.classList.toggle('show', n === 0 && activeView === 'grid');
  paintMap();
  pulseTiles();
}

function applyRegion(region){
  activeRegion = region;
  applyFilters();
}

if (galChips){
  galChips.addEventListener('click', function(e){
    const btn = e.target.closest('.chip');
    if (!btn) return;
    galChips.querySelectorAll('.chip').forEach(function(c){ c.classList.remove('active'); });
    btn.classList.add('active');
    applyRegion(btn.dataset.region);
  });
}

if (galSearch){
  galSearch.addEventListener('input', function(){
    query = galSearch.value.trim();
    galSearchWrap.classList.toggle('has-value', !!galSearch.value);
    applyFilters();
  });
  galSearch.addEventListener('keydown', function(e){
    if (e.key === 'Enter'){
      const first = SPOTS.filter(spotVisible)[0];
      if (first) openSheet(first.name);
    }
    if (e.key === 'Escape'){ galSearch.value = ''; query = ''; galSearchWrap.classList.remove('has-value'); applyFilters(); }
  });
}
if (galClear){
  galClear.addEventListener('click', function(){
    galSearch.value = '';
    query = '';
    galSearchWrap.classList.remove('has-value');
    applyFilters();
    galSearch.focus();
  });
}

document.querySelectorAll('.gal-view').forEach(function(btn){
  btn.addEventListener('click', function(){
    document.querySelectorAll('.gal-view').forEach(function(b){ b.classList.remove('active'); });
    btn.classList.add('active');
    setView(btn.dataset.view);
  });
});

/* ===== 数据库：表格渲染与排序 ===== */
const dataBody = document.getElementById('dataBody');
const dataCount = document.getElementById('dataCount');
let sortKey = 'order';
let sortDir = 1;

function whcText(v){
  return v ? v + ' 年' : '—';
}

function renderTable(){
  const list = SPOTS.filter(spotVisible);
  const sorted = list.slice();
  if (sortKey === 'order'){
    sorted.sort(function(a, b){ return (a.order - b.order) * sortDir; });
  } else {
    sorted.sort(function(a, b){
      let x = a[sortKey], y = b[sortKey];
      if (typeof x === 'number' && typeof y === 'number') return (x - y) * sortDir;
      return String(x).localeCompare(String(y), 'zh-Hans-CN') * sortDir;
    });
  }

  dataBody.innerHTML = sorted.map(function(s){
    return '<tr class="row" data-name="' + s.name + '">' +
      '<td><span class="td-idx">' + (s.order < 10 ? '0' : '') + s.order + '</span></td>' +
      '<td><span class="td-name">' + s.name + '</span><span class="td-loc">' + s.loc + '</span></td>' +
      '<td><span>' + s.type + '</span><span class="td-loc">' + s.level + '</span></td>' +
      '<td><span>' + s.region + '</span></td>' +
      '<td class="td-price"><span>' + s.price + '</span></td>' +
      '<td class="td-hours"><span>' + s.hours + '</span></td>' +
      '<td class="td-best"><span>' + s.best + '</span></td>' +
      '<td class="td-whc"><span>' + whcText(s.whc) + '</span></td>' +
    '</tr>';
  }).join('');

  if (dataCount) dataCount.textContent = String(list.length);

  dataBody.querySelectorAll('tr.row').forEach(function(tr){
    tr.addEventListener('click', function(){ openSheet(tr.dataset.name); });
  });

  document.querySelectorAll('#dataTable th.sortable').forEach(function(th){
    th.classList.remove('sorted-asc', 'sorted-desc');
    if (th.dataset.sort === sortKey){
      th.classList.add(sortDir === 1 ? 'sorted-asc' : 'sorted-desc');
    }
  });
}

document.querySelectorAll('#dataTable th.sortable').forEach(function(th){
  th.addEventListener('click', function(){
    const key = th.dataset.sort;
    if (sortKey === key){ sortDir = -sortDir; } else { sortKey = key; sortDir = 1; }
    renderTable();
  });
});

/* 导出 CSV */
const dataExport = document.getElementById('dataExport');
if (dataExport){
  dataExport.addEventListener('click', function(){
    const params = new URLSearchParams();
    if (query) params.set('q', query);
    if (activeRegion !== 'all') params.set('region', activeRegion);
    window.location.href = '/api/export.csv?' + params.toString();
  });
}

/* ===== 视图切换：图集 / 数据表 / 对比 / 地图 ===== */
const galCompare = document.getElementById('galCompare');
const galMap = document.getElementById('galMap');

function currentCount(){ return SPOTS.filter(spotVisible).length; }

function updateStatus(n){
  if (!galStatus) return;
  if (activeView === 'compare'){
    galStatus.innerHTML = '任选两处，逐项对比';
    return;
  }
  if (activeView === 'map'){
    galStatus.innerHTML = '圆点按大区着色 · 点击查看档案';
    return;
  }
  if (query){
    galStatus.innerHTML = '找到 <b>' + n + '</b> 处 · 「' + query.replace(/</g, '&lt;') + '」' +
      (activeRegion === 'all' ? '' : ' · ' + activeRegion);
  } else if (activeRegion !== 'all'){
    galStatus.innerHTML = activeRegion + ' · <b>' + n + '</b> 处';
  } else {
    galStatus.innerHTML = '<b>' + SPOTS.length + '</b> 处地标 · 点击任意一张查看档案';
  }
}

function setView(v){
  activeView = v;
  galGrid.style.display = v === 'grid' ? '' : 'none';
  galData.classList.toggle('open', v === 'data');
  galCompare.classList.toggle('open', v === 'compare');
  galMap.classList.toggle('open', v === 'map');
  galEmpty.classList.toggle('show', currentCount() === 0 && v === 'grid');
  if (v === 'grid' && !reduceMotion){
    galGrid.classList.remove('view-in');
    void galGrid.offsetWidth;
    galGrid.classList.add('view-in');
  }
  if (v === 'compare') renderCompare();
  updateStatus(currentCount());
}

/* ===== 地图：经纬度散点（无第三方底图） ===== */
const REGION_COLOR = {
  '华北': '#B0522C',
  '华东': '#6C7358',
  '华中': '#9A6A4A',
  '华南': '#C08A3E',
  '西南': '#7C5E52',
  '西北': '#8A7A5C'
};

/* [名称, 经度, 纬度, 标签位置 r=右侧 / l=左侧 / a=上方] */
const COORDS = [
  ['故宫', 116.39, 39.92, 'r'],
  ['慕田峪长城', 116.56, 40.43, 'a', -10, -14],
  ['平遥古城', 112.17, 37.19, 'r'],
  ['泰山', 117.13, 36.19, 'r'],
  ['黄山', 118.16, 30.13, 'r'],
  ['上海外滩', 121.49, 31.24, 'r'],
  ['福建土楼', 117.06, 24.60, 'r'],
  ['张家界', 110.47, 29.32, 'r'],
  ['桂林漓江', 110.29, 25.27, 'r'],
  ['三亚亚龙湾', 109.64, 18.23, 'r'],
  ['九寨沟', 103.92, 33.26, 'r'],
  ['稻城亚丁', 100.33, 28.45, 'l'],
  ['布达拉宫', 91.11, 29.66, 'r'],
  ['玉龙雪山', 100.18, 27.10, 'r'],
  ['莫高窟', 94.81, 40.04, 'l'],
  ['张掖丹霞', 100.12, 38.96, 'r'],
  ['青海湖', 100.20, 36.89, 'r'],
  ['喀纳斯', 87.02, 48.70, 'r']
];

function px(lon){ return 40 + (lon - 73) / 62 * 810; }
function py(lat){ return 50 + (54 - lat) / 36 * 430; }

function buildMap(){
  const svg = document.getElementById('gpSvg');
  if (!svg) return;
  let out = '<g class="gp-grid">';
  [80, 90, 100, 110, 120, 130].forEach(function(lon){
    out += '<line x1="' + px(lon).toFixed(1) + '" y1="50" x2="' + px(lon).toFixed(1) + '" y2="480"/>';
  });
  [20, 30, 40, 50].forEach(function(lat){
    out += '<line x1="40" y1="' + py(lat).toFixed(1) + '" x2="850" y2="' + py(lat).toFixed(1) + '"/>';
  });
  out += '</g><g class="gp-axis">';
  [80, 100, 120].forEach(function(lon){
    out += '<text x="' + px(lon).toFixed(1) + '" y="496" text-anchor="middle">' + lon + '°E</text>';
  });
  [20, 30, 40, 50].forEach(function(lat){
    out += '<text x="34" y="' + (py(lat) + 3).toFixed(1) + '" text-anchor="end">' + lat + '°N</text>';
  });
  out += '</g>';

  const compact = window.matchMedia('(max-width:720px)').matches;
  COORDS.forEach(function(c, i){
    const s = spotMap[c[0]];
    if (!s) return;
    const x = px(c[1]) + (c[4] || 0), y = py(c[2]) + (c[5] || 0);
    const color = REGION_COLOR[s.region] || '#B0522C';
    if (compact){
      out += '<g class="gp-dot" data-name="' + s.name + '" style="--dot-c:' + color + '">' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="6.5"/>' +
      '</g>';
    } else {
      let lx = x + 9, ly = y + 3.5, anchor = 'start';
      if (c[3] === 'l'){ lx = x - 9; anchor = 'end'; }
      if (c[3] === 'a'){ lx = x; ly = y - 9; anchor = 'middle'; }
      out += '<g class="gp-dot" data-name="' + s.name + '" style="--dot-c:' + color + '">' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="5"/>' +
        '<text x="' + lx.toFixed(1) + '" y="' + ly.toFixed(1) + '" text-anchor="' + anchor + '">' + s.name + '</text>' +
      '</g>';
    }
  });
  svg.innerHTML = out;

  svg.querySelectorAll('.gp-dot').forEach(function(g){
    g.addEventListener('click', function(){ openSheet(g.dataset.name); });
  });

  const legend = document.getElementById('mapLegend');
  if (compact){
    legend.className = 'map-legend compact';
    legend.innerHTML = COORDS.map(function(c, i){
      const s = spotMap[c[0]];
      if (!s) return '';
      const color = REGION_COLOR[s.region] || '#B0522C';
      return '<button class="lg-item" data-name="' + s.name + '"><i style="background:' + color + '"></i>' + s.name + '</button>';
    }).join('');
    legend.querySelectorAll('.lg-item').forEach(function(b){
      b.addEventListener('click', function(){ openSheet(b.dataset.name); });
    });
  } else {
    legend.className = 'map-legend';
    legend.innerHTML = Object.keys(REGION_COLOR).map(function(r){
      return '<span><i style="background:' + REGION_COLOR[r] + '"></i>' + r + '</span>';
    }).join('');
  }
}

let mapMq = null;
function watchMap(){
  const mq = window.matchMedia('(max-width:720px)');
  if (mapMq && mapMq.matches === mq.matches) return;
  mapMq = mq;
  buildMap(); paintMap();
}
window.addEventListener('resize', function(){ setTimeout(watchMap, 180); });

function paintMap(){
  document.querySelectorAll('#gpSvg .gp-dot').forEach(function(g){
    const s = spotMap[g.dataset.name];
    g.classList.toggle('dim', !s || !spotVisible(s));
  });
}

/* ===== 两处对比 ===== */
const cmpA = document.getElementById('cmpA');
const cmpB = document.getElementById('cmpB');
const cmpBody = document.getElementById('cmpBody');

if (cmpA && cmpB){
  SPOTS.forEach(function(s){
    cmpA.insertAdjacentHTML('beforeend', '<option value="' + s.name + '">' + s.name + ' · ' + s.loc + '</option>');
    cmpB.insertAdjacentHTML('beforeend', '<option value="' + s.name + '">' + s.name + ' · ' + s.loc + '</option>');
  });
  cmpA.value = '故宫';
  cmpB.value = '黄山';
}

function renderCompare(){
  if (!cmpBody) return;
  const aName = cmpA.value;
  const bName = cmpB.value;
  fetch('/api/compare?a=' + encodeURIComponent(aName) + '&b=' + encodeURIComponent(bName))
    .then(function(r){ return r.json(); })
    .then(function(d){ drawCompare(d.a, d.b); })
    .catch(function(){ drawCompare(spotMap[aName] || SPOTS[0], spotMap[bName] || SPOTS[1]); });
}

function drawCompare(a, b){
  if (!a || !b) return;

  function hero(s){
    return '<figure><img src="' + s.img + '" alt="' + s.name + '">' +
      '<figcaption><b>' + s.name + '</b><span>' + s.loc + '</span></figcaption></figure>';
  }

  function row(label, x, y){
    const diff = String(x) !== String(y);
    return '<div class="cmp-row"><span class="cr-label">' + label + '</span>' +
      '<span class="cr-val' + (diff ? ' diff' : '') + '">' + x + '</span>' +
      '<span class="cr-val' + (diff ? ' diff' : '') + '">' + y + '</span></div>';
  }

  cmpBody.innerHTML =
    '<div class="cmp-hero">' + hero(a) + hero(b) + '</div>' +
    '<div class="cmp-table">' +
      row('所在地', a.loc, b.loc) +
      row('类型', a.type, b.type) +
      row('等级', a.level, b.level) +
      row('门票', a.price, b.price) +
      row('开放时间', a.hours, b.hours) +
      row('最佳季节', a.best, b.best) +
      row('世界遗产', whcText(a.whc), whcText(b.whc)) +
      row('体量', a.scale, b.scale) +
      row('一句话', a.intro, b.intro) +
    '</div>';

  cmpBody.querySelectorAll('.cmp-hero img').forEach(function(img, i){
    img.addEventListener('click', function(){ openSheet(i === 0 ? a.name : b.name); });
  });
}

if (cmpA) cmpA.addEventListener('change', function(){ renderCompare(); });
if (cmpB) cmpB.addEventListener('change', function(){ renderCompare(); });

/* ===== 我的清单：本地保存 + 门票估算 ===== */
const LIST_KEY = 'yuanshan-spot-list-v1';
const listFab = document.getElementById('listFab');
const listCount = document.getElementById('listCount');
const drawer = document.getElementById('drawer');
const drawerVeil = document.getElementById('drawerVeil');
const drList = document.getElementById('drList');
const drCount = document.getElementById('drCount');
const drTotal = document.getElementById('drTotal');
const drPeople = document.getElementById('drPeople');
const drNote = document.getElementById('drNote');
const sheetAdd = document.getElementById('sheetAdd');

let myList = [];
try {
  const raw = JSON.parse(localStorage.getItem(LIST_KEY) || '[]');
  if (Array.isArray(raw)) myList = raw.filter(function(n){ return !!spotMap[n]; });
} catch (e){ myList = []; }
let people = 2;

function saveList(){
  try { localStorage.setItem(LIST_KEY, JSON.stringify(myList)); } catch (e){}
}

function yuan(n){ return '¥' + Number(n).toLocaleString('zh-CN'); }

function renderList(){
  listCount.textContent = String(myList.length);
  drCount.textContent = String(myList.length);

  if (!myList.length){
    drList.innerHTML = '<div class="dr-empty">还没有选景点。打开任意一张图片，在档案里点「加入我的清单」，这里会自动算出门票和人数合计。</div>';
  } else {
    drList.innerHTML = myList.map(function(n){
      const s = spotMap[n];
      return '<div class="dr-item">' +
        '<img src="' + s.img + '" alt="' + s.name + '">' +
        '<div class="dr-info"><span class="di-name">' + s.name + '</span>' +
        '<span class="di-loc">' + s.loc + '</span>' +
        '<span class="di-price">' + s.price + '</span></div>' +
        '<button class="di-x" data-remove="' + s.name + '" aria-label="移除 ' + s.name + '">×</button>' +
      '</div>';
    }).join('');
    drList.querySelectorAll('[data-remove]').forEach(function(btn){
      btn.addEventListener('click', function(){ toggleList(btn.dataset.remove); });
    });
  }

  const perPerson = myList.reduce(function(sum, n){ return sum + (spotMap[n].priceNum || 0); }, 0);
  const total = perPerson * people;
  drTotal.textContent = yuan(total);
  drNote.textContent = myList.length
    ? '每人 ' + yuan(perPerson) + ' × ' + people + ' 人。按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费。'
    : '按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费。';

  if (drExport){
    const empty = !myList.length;
    drExport.disabled = empty;
    drExport.style.opacity = empty ? '.4' : '';
    drExport.style.pointerEvents = empty ? 'none' : '';
  }
  if (sheetAdd){
    const inList = myList.indexOf(sheetName) !== -1;
    sheetAdd.classList.toggle('on', inList);
    sheetAdd.textContent = inList ? '✓ 已在清单 · 点此移除' : '＋ 加入我的清单';
  }
}

function toggleList(name){
  const i = myList.indexOf(name);
  if (i === -1) myList.push(name); else myList.splice(i, 1);
  saveList();
  renderList();
}

function openDrawer(){
  drawer.classList.add('open');
  drawerVeil.classList.add('open');
  document.body.style.overflow = 'hidden';
}
function closeDrawer(){
  drawer.classList.remove('open');
  drawerVeil.classList.remove('open');
  document.body.style.overflow = '';
}

if (listFab) listFab.addEventListener('click', openDrawer);
const drClose = document.getElementById('drClose');
if (drClose) drClose.addEventListener('click', closeDrawer);
if (drawerVeil) drawerVeil.addEventListener('click', closeDrawer);
if (sheetAdd) sheetAdd.addEventListener('click', function(){ toggleList(sheetName); });

const sheetCopy = document.getElementById('sheetCopy');
if (sheetCopy) sheetCopy.addEventListener('click', function(){
  const s = spotMap[sheetName];
  if (!s) return;
  const text = s.name + '｜' + s.loc + '｜门票 ' + s.price + '｜' + s.hours;
  const done = function(){
    sheetCopy.textContent = '已复制';
    sheetCopy.classList.add('on');
    setTimeout(function(){ sheetCopy.textContent = '复制要点'; sheetCopy.classList.remove('on'); }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(done).catch(done);
  } else {
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (err) {}
    document.body.removeChild(ta); done();
  }
});

document.getElementById('drPlus').addEventListener('click', function(){
  people = Math.min(9, people + 1);
  drPeople.textContent = String(people);
  renderList();
});
document.getElementById('drMinus').addEventListener('click', function(){
  people = Math.max(1, people - 1);
  drPeople.textContent = String(people);
  renderList();
});

document.getElementById('drClear').addEventListener('click', function(){
  myList = [];
  saveList();
  renderList();
});

document.getElementById('drExport').addEventListener('click', function(){
  if (!myList.length){ openDrawer(); return; }
  const perPerson = myList.reduce(function(sum, n){ return sum + (spotMap[n].priceNum || 0); }, 0);
  const lines = [
    '远山 · 我的清单',
    '导出时间：' + new Date().toLocaleDateString('zh-CN'),
    '共 ' + myList.length + ' 处 · ' + people + ' 人同行',
    ''
  ];
  myList.forEach(function(n, i){
    const s = spotMap[n];
    lines.push((i + 1) + '. ' + s.name + '（' + s.loc + '）');
    lines.push('   门票：' + s.price + ' · 开放：' + s.hours + ' · 最佳季节：' + s.best);
  });
  lines.push('');
  lines.push('门票合计：' + yuan(perPerson * people) + '（每人 ' + yuan(perPerson) + ' × ' + people + ' 人）');
  lines.push('');
  lines.push('说明：按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费；出行前请核对景区当日公告。');

  const blob = new Blob([lines.join('\n')], {type:'text/plain;charset=utf-8'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = '远山·我的清单.txt';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(a.href);
});

watchMap();
/* ===== 景点档案层 ===== */
const sheet = document.getElementById('sheet');
const sheetImg = document.getElementById('sheetImg');
const sheetRegion = document.getElementById('sheetRegion');
const sheetKicker = document.getElementById('sheetKicker');
const sheetTitle = document.getElementById('sheetTitle');
const sheetLoc = document.getElementById('sheetLoc');
const sheetTags = document.getElementById('sheetTags');
const sheetIntro = document.getElementById('sheetIntro');
const sheetFacts = document.getElementById('sheetFacts');
const sheetLive = document.getElementById('sheetLive');
let liveSeq = 0;

function renderWeather(ok, data){
  if (!sheetLive) return;
  if (!ok || !data){
    sheetLive.className = 'sheet-live idle';
    sheetLive.innerHTML = '<span class="dot"></span><span>实时天气暂时取不到（联网后自动显示，档案内容不受影响）。</span>';
    return;
  }
  const note = data.source === 'live' ? '' : '<em>（缓存）</em>';
  sheetLive.className = 'sheet-live';
  sheetLive.innerHTML = '<span class="dot live"></span><span>' + data.summary + note + '</span>';
}

function loadWeather(name){
  if (!sheetLive) return;
  const seq = ++liveSeq;
  sheetLive.className = 'sheet-live idle';
  sheetLive.innerHTML = '<span class="dot"></span><span>正在按坐标获取实时天气……</span>';
  const timer = setTimeout(function(){
    if (seq !== liveSeq) return;
    liveSeq++;
    renderWeather(false, null);
  }, 9000);
  fetch('/api/weather/' + encodeURIComponent(name), {headers: {'Accept': 'application/json'}})
    .then(function(r){ return r.ok ? r.json() : {ok: false}; })
    .then(function(d){
      clearTimeout(timer);
      if (seq !== liveSeq) return;
      renderWeather(d && d.ok, d && d.data);
    })
    .catch(function(){
      clearTimeout(timer);
      if (seq !== liveSeq) return;
      renderWeather(false, null);
    });
}
const sheetTips = document.getElementById('sheetTips');
const sheetSrc = document.getElementById('sheetSrc');
const sheetBody = document.getElementById('sheetBody');
let sheetName = '故宫';

function visibleNames(){
  const names = SPOTS.filter(spotVisible).map(function(s){ return s.name; });
  return names.length ? names : SPOTS.map(function(s){ return s.name; });
}

function coordOf(name){
  for (var i = 0; i < COORDS.length; i++){ if (COORDS[i][0] === name) return COORDS[i]; }
  return null;
}

function openSheet(name){
  const s = spotMap[name];
  if (!s) return;
  sheetName = name;
  sheetImg.src = s.img;
  sheetImg.alt = name;
  sheetRegion.textContent = s.region;
  sheetKicker.textContent = s.loc.replace(' · ', ' / ') + ' · Landmark File';
  sheetTitle.textContent = s.name;
  sheetLoc.textContent = s.type;
  const tagList = [s.level];
  if (s.whc) tagList.push('世界遗产 ' + s.whc + ' 年');
  if (!s.priceNum) tagList.push('免费开放');
  sheetTags.innerHTML = tagList.map(function(t){
    return '<span class="sheet-tag">' + t + '</span>';
  }).join('');
  sheetIntro.textContent = s.intro;
  const c = coordOf(name);
  const coordText = c ? c[1].toFixed(2) + '°E · ' + c[2].toFixed(2) + '°N' : '—';
  sheetFacts.innerHTML = [
    ['门票', s.price],
    ['开放时间', s.hours],
    ['最佳季节', s.best],
    ['世界遗产', whcText(s.whc)],
    ['体量', s.scale],
    ['所在地', s.loc],
    ['坐标', coordText],
    ['分区', s.region + ' · ' + s.type]
  ].map(function(f){
    return '<div class="fact-item"><span>' + f[0] + '</span><b>' + f[1] + '</b></div>';
  }).join('');
  sheetTips.innerHTML = s.tips.map(function(t){ return '<li>' + t + '</li>'; }).join('');
  sheetSrc.innerHTML = '数据核对：' + s.src + ' · <a href="' + s.url + '" target="_blank" rel="noopener">查看官方页面</a> ｜ 价格与时间为 2025—2026 年公开资料整理，出行前以景区当日公告为准。';
  loadWeather(name);
  sheetBody.scrollTop = 0;
  sheet.classList.add('open');
  document.body.style.overflow = 'hidden';
  renderList();
}

function closeSheet(){
  sheet.classList.remove('open');
  document.body.style.overflow = '';
}

function stepSheet(dir){
  const names = visibleNames();
  if (!names.length) return;
  const i = names.indexOf(sheetName);
  const next = names[(i + dir + names.length) % names.length];
  if (reduceMotion){ openSheet(next); return; }
  sheet.classList.add('swapping');
  setTimeout(function(){
    openSheet(next);
    requestAnimationFrame(function(){ sheet.classList.remove('swapping'); });
  }, 150);
}

tiles.forEach(function(t){
  t.addEventListener('click', function(){ openSheet(t.dataset.name); });
});

document.getElementById('sheetClose').addEventListener('click', closeSheet);
document.getElementById('sheetPrev').addEventListener('click', function(){ stepSheet(-1); });
document.getElementById('sheetNext').addEventListener('click', function(){ stepSheet(1); });
sheet.addEventListener('click', function(e){
  if (e.target === sheet) closeSheet();
});
document.addEventListener('keydown', function(e){
  if (!sheet.classList.contains('open')) return;
  if (e.key === 'Escape') closeSheet();
  if (e.key === 'ArrowLeft') stepSheet(-1);
  if (e.key === 'ArrowRight') stepSheet(1);
});

/* 全局快捷键：/ 搜景点 · L 开关清单 · Esc 关浮层 */
document.addEventListener('keydown', function(e){
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const el = e.target || {};
  const tag = (el.tagName || '').toLowerCase();
  const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || el.isContentEditable;

  if (e.key === '/' && !typing && galSearch){
    e.preventDefault();
    document.getElementById('gallery').scrollIntoView({behavior: reduceMotion ? 'auto' : 'smooth', block: 'start'});
    setTimeout(function(){ galSearch.focus(); }, reduceMotion ? 0 : 420);
    return;
  }
  if (e.key === 'Escape'){
    if (drawer.classList.contains('open')) closeDrawer();
    return;
  }
  if ((e.key === 'l' || e.key === 'L') && !typing){
    if (drawer.classList.contains('open')) closeDrawer(); else openDrawer();
  }
});

renderFiltered();
applyFilters(true);
renderList();
"""

# ---------------------------------------------------------------- 数据库

SCHEMA = """
CREATE TABLE IF NOT EXISTS spots (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ord       INTEGER NOT NULL,
    name      TEXT    NOT NULL UNIQUE,
    region    TEXT    NOT NULL,
    loc       TEXT    NOT NULL,
    type      TEXT    NOT NULL,
    level     TEXT    NOT NULL,
    price     TEXT    NOT NULL,
    price_num INTEGER NOT NULL DEFAULT 0,
    hours     TEXT    NOT NULL,
    best      TEXT    NOT NULL,
    whc       INTEGER NOT NULL DEFAULT 0,
    scale     TEXT    NOT NULL,
    intro     TEXT    NOT NULL,
    tips      TEXT    NOT NULL,
    src       TEXT    NOT NULL,
    url       TEXT    NOT NULL,
    img       TEXT    NOT NULL,
    alt       TEXT    NOT NULL,
    lon       REAL,
    lat       REAL,
    label_pos TEXT,
    dx        REAL DEFAULT 0,
    dy        REAL DEFAULT 0,
    haystack  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_spots_region ON spots(region);
CREATE TABLE IF NOT EXISTS weather (
    name       TEXT PRIMARY KEY,
    fetched_at REAL NOT NULL,
    payload    TEXT NOT NULL
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_haystack(s):
    """把一条记录压成一段可被 LIKE 命中的小写文本。"""
    parts = [
        s["name"], s["loc"], s["region"], s["type"], s["level"],
        s["price"], s["hours"], s["best"], s["scale"], s["intro"],
        " ".join(s["tips"]),
        "%d 年 世界遗产" % s["whc"] if s["whc"] else "",
    ]
    return " ".join(parts).lower()


def init_db(reset=False):
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    conn = connect()
    conn.executescript(SCHEMA)
    rows = [
        (
            i, s["name"], s["region"], s["loc"], s["type"], s["level"],
            s["price"], s["priceNum"], s["hours"], s["best"], s["whc"],
            s["scale"], s["intro"], json.dumps(s["tips"], ensure_ascii=False),
            s["src"], s["url"], s["img"], s["alt"],
            s["lon"], s["lat"], s["pos"], s["dx"], s["dy"], build_haystack(s),
        )
        for i, s in enumerate(SPOTS, start=1)
    ]
    conn.executemany(
        """INSERT OR REPLACE INTO spots
           (ord, name, region, loc, type, level, price, price_num, hours, best,
            whc, scale, intro, tips, src, url, img, alt, lon, lat, label_pos,
            dx, dy, haystack)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows,
    )
    conn.commit()
    conn.close()


def row_to_spot(row):
    """数据库行 → 前端/接口使用的字典。"""
    return {
        "order": row["ord"],
        "name": row["name"],
        "region": row["region"],
        "loc": row["loc"],
        "type": row["type"],
        "level": row["level"],
        "price": row["price"],
        "priceNum": row["price_num"],
        "hours": row["hours"],
        "best": row["best"],
        "whc": row["whc"],
        "scale": row["scale"],
        "intro": row["intro"],
        "tips": json.loads(row["tips"]),
        "src": row["src"],
        "url": row["url"],
        "img": row["img"],
        "alt": row["alt"],
        "lon": row["lon"],
        "lat": row["lat"],
        "pos": row["label_pos"] or "r",
        "dx": row["dx"] or 0,
        "dy": row["dy"] or 0,
    }


def like_escape(kw):
    return kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def query_spots(q="", region="all"):
    """多关键词空格分隔取交集，均按 AND 组合；region 为 all 时不限制大区。"""
    sql = "SELECT * FROM spots WHERE 1 = 1"
    args = []
    if region and region != "all":
        sql += " AND region = ?"
        args.append(region)
    for kw in (q or "").lower().split():
        sql += " AND haystack LIKE ? ESCAPE '\\'"
        args.append("%" + like_escape(kw) + "%")
    sql += " ORDER BY ord"
    conn = connect()
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [row_to_spot(r) for r in rows]


def get_spot(name):
    conn = connect()
    row = conn.execute("SELECT * FROM spots WHERE name = ?", (name,)).fetchone()
    conn.close()
    return row_to_spot(row) if row else None


# ---------------------------------------------------------------- 联网：实时天气（Open-Meteo，免密钥）

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_TTL = 1800  # 30 分钟内的重复打开直接用库里的缓存，不重复打接口

WMO_TEXT = {
    0: "晴", 1: "大部晴朗", 2: "多云", 3: "阴",
    45: "有雾", 48: "雾凇",
    51: "零星毛毛雨", 53: "毛毛雨", 55: "较密毛毛雨",
    56: "冻毛毛雨", 57: "强冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "强冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒",
    80: "阵雨", 81: "较强阵雨", 82: "强阵雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷阵雨", 96: "雷暴伴冰雹", 99: "强雷暴伴冰雹",
}


def _t(value):
    """温度取整；-0.4 这种不要显示成 -0。"""
    if value is None:
        return "--"
    n = int(round(float(value)))
    return "0" if n == 0 else str(n)


def _hhmm(iso):
    """'2026-12-15T07:28' → '07:28'"""
    if not iso or "T" not in iso:
        return ""
    return iso.split("T", 1)[1][:5]


def fetch_weather(lon, lat):
    """按经纬度取当日实况与日出日落；失败抛异常，由上层的缓存兜底。"""
    query = urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "daily": "sunrise,sunset,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Shanghai",
        "forecast_days": 1,
    })
    req = urllib.request.Request(
        WEATHER_URL + "?" + query,
        headers={"User-Agent": "YuanshanTravelGuide/1.0 (+local)"},
    )
    with urllib.request.urlopen(req, timeout=6) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    cur = raw.get("current") or {}
    daily = raw.get("daily") or {}
    code = int(cur.get("weather_code", -1))
    temp = cur.get("temperature_2m")
    tmax = (daily.get("temperature_2m_max") or [None])[0]
    tmin = (daily.get("temperature_2m_min") or [None])[0]
    sunrise = _hhmm((daily.get("sunrise") or [""])[0])
    sunset = _hhmm((daily.get("sunset") or [""])[0])

    text = WMO_TEXT.get(code, "天气")
    parts = ["今日 %s" % text]
    if temp is not None:
        parts.append("现 %s℃" % _t(temp))
    if tmax is not None and tmin is not None:
        parts.append("%s—%s℃" % (_t(tmin), _t(tmax)))
    if sunrise and sunset:
        parts.append("日出 %s · 日落 %s" % (sunrise, sunset))
    wind = cur.get("wind_speed_10m")
    if wind is not None:
        parts.append("风 %s km/h" % _t(wind))

    return {
        "summary": " · ".join(parts),
        "text": text,
        "temp": temp,
        "tmax": tmax,
        "tmin": tmin,
        "sunrise": sunrise,
        "sunset": sunset,
        "wind": wind,
        "code": code,
        "observed_at": cur.get("time", ""),
    }


def get_weather(name, lon, lat):
    """先读缓存；过期再联网。联网失败时只要库里有旧数据就照用（标记 stale）。"""
    conn = connect()
    row = conn.execute("SELECT fetched_at, payload FROM weather WHERE name = ?", (name,)).fetchone()
    conn.close()

    if row and time.time() - row["fetched_at"] < WEATHER_TTL:
        data = json.loads(row["payload"])
        data["source"] = "cache"
        return data

    if lon is None or lat is None:
        return None

    try:
        data = fetch_weather(lon, lat)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, KeyError, OSError):
        if row:
            data = json.loads(row["payload"])
            data["source"] = "stale"
            data["summary"] = data.get("summary", "") + "（离线缓存）"
            return data
        return None

    conn = connect()
    conn.execute(
        "INSERT OR REPLACE INTO weather (name, fetched_at, payload) VALUES (?,?,?)",
        (name, time.time(), json.dumps(data, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()
    data["source"] = "live"
    return data


# ---------------------------------------------------------------- 页面与接口

app = Flask(__name__)
app.json.ensure_ascii = False  # 接口直接输出中文


def render_page(status=200, regions=None):
    spots = query_spots()
    html = render_template_string(
        PAGE_TEMPLATE,
        css=STYLE_CSS,
        js=APP_JS,
        spots=spots,
        spots_json=json.dumps(spots, ensure_ascii=False),
        total=len(spots) if status == 200 else len(SPOTS),
        regions=regions if regions is not None else [
            {"name": r, "count": sum(1 for s in spots if s["region"] == r)}
            for r in ["华北", "华东", "华中", "华南", "西南", "西北"]
        ],
    )
    return Response(html, status=status, mimetype="text/html; charset=utf-8")


@app.get("/")
def index():
    return render_page()


@app.get("/api/spots")
def api_spots():
    items = query_spots(request.args.get("q", ""), request.args.get("region", "all"))
    return jsonify({"count": len(items), "items": items})


@app.get("/api/spots/<path:name>")
def api_spot(name):
    spot = get_spot(name)
    if not spot:
        abort(404, description="没有这处景点")
    return jsonify(spot)


@app.get("/api/compare")
def api_compare():
    a = get_spot(request.args.get("a", ""))
    b = get_spot(request.args.get("b", ""))
    if not a or not b:
        abort(404, description="对比的两处景点都要存在")
    return jsonify({"a": a, "b": b})


@app.get("/api/quote")
def api_quote():
    """清单预算：按名称列表求和，人数 1—9。"""
    names = [n for n in request.args.get("names", "").split(",") if n.strip()]
    try:
        people = max(1, min(9, int(request.args.get("people", 2))))
    except ValueError:
        people = 2
    items = [s for s in (get_spot(n.strip()) for n in names) if s]
    per_person = sum(s["priceNum"] for s in items)
    return jsonify({
        "people": people,
        "items": [{"name": s["name"], "price": s["price"], "priceNum": s["priceNum"]} for s in items],
        "per_person": per_person,
        "total": per_person * people,
    })


@app.get("/api/export.csv")
def api_export():
    """当前筛选结果导出为 CSV（带 BOM，Excel 直接打开不乱码）。"""
    items = query_spots(request.args.get("q", ""), request.args.get("region", "all"))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "景点", "所在地", "分区", "类型", "等级", "门票", "门票参考价(元)",
        "开放时间", "最佳季节", "世界遗产年份", "体量", "数据来源", "官网",
    ])
    for s in items:
        writer.writerow([
            s["name"], s["loc"], s["region"], s["type"], s["level"], s["price"],
            s["priceNum"], s["hours"], s["best"], s["whc"] or "", s["scale"],
            s["src"], s["url"],
        ])
    body = "\ufeff" + buf.getvalue()
    zh_name = quote("远山·全国名胜数据集.csv")
    return Response(
        body,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 'attachment; filename="yuanshan-spots.csv"; filename*=UTF-8\'\'' + zh_name},
    )


@app.get("/api/weather/<path:name>")
def api_weather(name):
    """实时天气 + 日出日落；取不到也返回 200，前端据此显示离线提示。"""
    spot = get_spot(name)
    if not spot:
        abort(404, description="没有这处景点")
    data = get_weather(spot["name"], spot["lon"], spot["lat"])
    if not data:
        return jsonify({"ok": False, "name": spot["name"], "error": "天气服务暂时连不上"})
    return jsonify({"ok": True, "name": spot["name"], "data": data})


@app.get("/api/regions")
def api_regions():
    conn = connect()
    rows = conn.execute(
        "SELECT region, COUNT(*) AS n FROM spots GROUP BY region ORDER BY MIN(ord)"
    ).fetchall()
    conn.close()
    return jsonify([{"region": r["region"], "count": r["n"]} for r in rows])


@app.errorhandler(404)
def not_found(err):
    if request.path.startswith("/api/"):
        return jsonify({"error": str(getattr(err, "description", "not found"))}), 404
    return render_page(status=404, regions=[])


# ---------------------------------------------------------------- 启动

def free_port(host, start, tries=20):
    """从 start 往后找一个没被占用的端口：5000 被别的项目占了也能起来。"""
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host if host != "0.0.0.0" else "", port))
                return port
            except OSError:
                continue
    return start


def main():
    parser = argparse.ArgumentParser(description="远山 · 国内旅行指南（单文件版）")
    parser.add_argument("--reset", action="store_true", help="删除并重建数据库")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    parser.add_argument("--host", default="127.0.0.1", help="默认只本机可访问；填 0.0.0.0 可让局域网访问")
    parser.add_argument("--debug", action="store_true", help="开启调试模式（改代码自动重载）")
    parser.add_argument("--json", action="store_true", help="只导出 spots.json，不启动服务")
    parser.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    args = parser.parse_args()

    if args.json:
        out = BASE_DIR / "spots.json"
        out.write_text(json.dumps(SPOTS, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已导出 %d 条数据：%s" % (len(SPOTS), out))
        return

    init_db(reset=args.reset)
    if args.reset:
        print("数据库已重建：%s" % DB_PATH)

    port = free_port(args.host, args.port)
    url = "http://%s:%d" % ("127.0.0.1" if args.host == "0.0.0.0" else args.host, port)
    print("")
    print("  远山 · 国内旅行指南 已启动")
    print("  浏览器打开：%s" % url)
    print("  数据库文件：%s" % DB_PATH)
    print("  停止服务：在这个窗口按 Ctrl + C")
    print("")

    if not args.no_browser:
        threading.Thread(
            target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True
        ).start()

    try:
        app.run(host=args.host, port=port, debug=args.debug, use_reloader=args.debug)
    except OSError as exc:
        print("端口 %d 启动失败：%s" % (port, exc))
        print("可以换个端口再试：python 远山-纯Python单文件版.py --port 8000")
        raise SystemExit(1)


init_db()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已停止。")
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        if os.name == "nt":
            input("\n出错了，按回车关闭窗口……")
#（注：内容由AI生成）
