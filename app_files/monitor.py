# -*- coding: utf-8 -*-
import tkinter as tk
import threading
import time
import json
import os
import sys
import urllib.request
import urllib.parse
import ssl
import math
import xml.etree.ElementTree as ET
import webbrowser
import datetime
import ctypes
import io
import base64
import struct
import zlib

try:
    from today_highlights_ui import open_today_highlights_window
except Exception:
    def open_today_highlights_window(root, news_pool):
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(BASE_DIR, "apple_v18_cfg.json")
CRYPTO_RANK_FILE = os.path.join(BASE_DIR, "crypto_daily_rank.json")
GHOST_PNG = os.path.join(BASE_DIR, "ghost_icon.png")
GHOST_ICO = os.path.join(BASE_DIR, "ghost_icon.ico")
ICON_DIR = os.path.join(BASE_DIR, "coin_icons")
os.makedirs(ICON_DIR, exist_ok=True)
TRANS_CACHE = {}

DEFAULT_WATCHLIST = [
    "BTC-USD", "ETH-USD",
    "0050.TW", "0056.TW", "00878.TW", "00919.TW",
    "2330.TW", "2412.TW", "2882.TW",
    "NVDA", "AAPL", "GOOGL", "MSFT", "META", "TSLA", "AMD", "INTC", "TSM",
    "^TWII", "^GSPC"
]

ZH_GLOSSARY = {
    "Federal Reserve": "聯準會",
    "Fed": "聯準會",
    "Treasury": "公債／財政部",
    "Yield": "殖利率",
    "Recession": "經濟衰退",
    "Inflation": "通膨",
    "Tariff": "關稅",
    "Tariffs": "關稅",
    "Wall Street": "華爾街",
    "Rate Hike": "升息",
    "Rate Hikes": "升息",
    "Rate Cut": "降息",
    "Rate Cuts": "降息",
    "Market": "市場",
    "Stocks": "股市",
    "Bitcoin": "比特幣",
    "Ethereum": "以太幣",
    "Crypto": "加密貨幣",
    "AI": "人工智慧",
    "Semiconductor": "半導體",
    "Earnings": "財報",
    "Bank": "銀行",
    "Bond": "債券",
    "Dollar": "美元",
    "Oil": "原油",
    "Gold": "黃金",
}

def build_png_bytes(w, h, raw_rgba):
    raw_rows = bytearray()
    stride = w * 4
    for row in range(h):
        raw_rows.append(0)
        raw_rows.extend(raw_rgba[row * stride:(row + 1) * stride])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows), 9))
        + chunk(b"IEND", b"")
    )

def ensure_ghost_assets():
    if os.path.exists(GHOST_PNG) and os.path.exists(GHOST_ICO) and os.path.getsize(GHOST_PNG) > 200:
        try:
            with open(GHOST_PNG, "rb") as f:
                return f.read()
        except Exception:
            pass
    W, H = 128, 128
    rgba = bytearray(W * H * 4)

    def put_px(x, y, r, g, b, a=255):
        if 0 <= x < W and 0 <= y < H:
            idx = (y * W + x) * 4
            if a >= 250 or rgba[idx + 3] == 0:
                rgba[idx:idx+4] = bytes((r, g, b, a))
            else:
                fa = a / 255.0
                rgba[idx] = int(r * fa + rgba[idx] * (1 - fa))
                rgba[idx+1] = int(g * fa + rgba[idx+1] * (1 - fa))
                rgba[idx+2] = int(b * fa + rgba[idx+2] * (1 - fa))
                rgba[idx+3] = min(255, int(a + rgba[idx+3] * (1 - fa)))

    def fill_circle(cx, cy, rad, col):
        r, g, b, a = col
        x0, x1 = max(0, int(cx - rad - 1)), min(W - 1, int(cx + rad + 1))
        y0, y1 = max(0, int(cy - rad - 1)), min(H - 1, int(cy + rad + 1))
        r2 = rad * rad
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r2:
                    put_px(x, y, r, g, b, a)

    def draw_thick_arc(cx, cy, rx, ry, a_start, a_end, thick, col):
        steps = 200
        for i in range(steps + 1):
            ang = a_start + (a_end - a_start) * i / steps
            px = cx + rx * math.cos(ang)
            py = cy + ry * math.sin(ang)
            fill_circle(px, py, thick, col)

    def draw_thick_seg(x1, y1, x2, y2, thick, col):
        dist = max(1, int(math.hypot(x2 - x1, y2 - y1) * 2))
        for i in range(dist + 1):
            t = i / dist
            fill_circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, thick, col)

    def ghost_edges(y):
        t = (y - 30.0) / 70.0
        if t < 0:
            return None
        if t < 0.35:
            u = t / 0.35
            half = 31.0 * math.sqrt(max(0.0, 1.0 - (1.0 - u) ** 2))
        else:
            u = (t - 0.35) / 0.65
            half = 31.0 + 10.0 * (u ** 1.15)
        return 58.0 - half, 58.0 + half

    for y in range(30, 103):
        ed = ghost_edges(y)
        if not ed:
            continue
        lx, rx = ed
        for x in range(int(lx), int(rx) + 1):
            bot = 97.0 + 3.5 * math.sin((x - 21.0) * 0.18)
            if y <= bot:
                put_px(x, y, 255, 255, 255, 255)

    blk = (18, 18, 22, 255)
    prev_l, prev_r = None, None
    for y in range(30, 99):
        ed = ghost_edges(y)
        if not ed:
            continue
        lx, rx = ed
        if prev_l is not None:
            draw_thick_seg(prev_l[0], prev_l[1], lx, y, 2.8, blk)
            draw_thick_seg(prev_r[0], prev_r[1], rx, y, 2.8, blk)
        else:
            draw_thick_seg(lx, y, rx, y, 2.8, blk)
        prev_l, prev_r = (lx, y), (rx, y)

    prev_b = None
    for x in range(18, 100):
        by = 97.0 + 3.5 * math.sin((x - 21.0) * 0.18)
        if prev_b is not None:
            draw_thick_seg(prev_b[0], prev_b[1], x, by, 2.8, blk)
        prev_b = (x, by)

    fill_circle(47.0, 56.5, 3.7, blk)
    fill_circle(68.5, 56.5, 3.7, blk)
    draw_thick_arc(58.0, 59.5, 4.4, 4.0, 0.15 * math.pi, 0.85 * math.pi, 2.1, blk)
    draw_thick_arc(51.0, 78.0, 4.8, 6.0, -0.42 * math.pi, 0.42 * math.pi, 2.2, blk)
    draw_thick_arc(64.5, 78.0, 4.8, 6.0, 0.58 * math.pi, 1.42 * math.pi, 2.2, blk)

    draw_thick_arc(97.0, 59.0, 5.2, 7.2, -0.35 * math.pi, 0.35 * math.pi, 2.0, blk)
    draw_thick_arc(103.0, 60.0, 5.2, 6.6, -0.30 * math.pi, 0.30 * math.pi, 2.0, blk)

    pink = (244, 114, 114, 255)
    hx, hy = 96.0, 32.0
    for y in range(18, 46):
        for x in range(81, 112):
            nx = (x - hx) / 8.2
            ny = -(y - hy) / 8.2
            val = (nx * nx + ny * ny - 1.0) ** 3 - (nx * nx) * (ny ** 3)
            if val <= 0.0:
                put_px(x, y, *pink)
            elif val <= 0.55:
                put_px(x, y, *blk)

    png_bytes = build_png_bytes(W, H, rgba)
    try:
        with open(GHOST_PNG, "wb") as f:
            f.write(png_bytes)
    except Exception:
        pass

    iw, ih = 64, 64
    ico_rgba = bytearray(iw * ih * 4)
    for y in range(ih):
        sy = min(H - 1, int(y * H / ih))
        for x in range(iw):
            sx = min(W - 1, int(x * W / iw))
            sidx = (sy * W + sx) * 4
            didx = (y * iw + x) * 4
            ico_rgba[didx:didx+4] = rgba[sidx:sidx+4]
    ico_png = build_png_bytes(iw, ih, ico_rgba)
    ico_hdr = struct.pack("<HHH", 0, 1, 1)
    ico_dir = struct.pack("<BBBBHHII", iw, ih, 0, 0, 1, 32, len(ico_png), 6 + 16)
    try:
        with open(GHOST_ICO, "wb") as f:
            f.write(ico_hdr + ico_dir + ico_png)
    except Exception:
        pass
    return png_bytes

def get_work_area(root):
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        rect = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return 0, 0, sw, sh - 48

TRANS_LOCK = threading.Lock()
TRANS_CACHE_FILE = os.path.join(BASE_DIR, "news_zh_cache.json")

def _load_disk_trans_cache():
    if os.path.exists(TRANS_CACHE_FILE):
        try:
            d = json.load(open(TRANS_CACHE_FILE, "r", encoding="utf-8"))
            if isinstance(d, dict):
                TRANS_CACHE.update(d)
        except Exception:
            pass

def _save_disk_trans_cache():
    try:
        with TRANS_LOCK:
            items = list(TRANS_CACHE.items())[-600:]
        json.dump(dict(items), open(TRANS_CACHE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

_load_disk_trans_cache()

def _has_zh(s):
    return sum(1 for ch in (s or "") if '\u4e00' <= ch <= '\u9fff') >= 2

def glossary_fallback_zh(text):
    out = text
    for k, v in ZH_GLOSSARY.items():
        if k.lower() in out.lower():
            out = f"{out}｜{v}"
            break
    return out

def _google_gtx_single(text, ctx):
    for ep in (
        "https://translate.googleapis.com/translate_a/single",
        "https://clients5.google.com/translate_a/t",
    ):
        try:
            if "clients5" in ep:
                url = f"{ep}?client=dict-chrome-ex&sl=en&tl=zh-TW&q={urllib.parse.quote(text)}"
            else:
                url = f"{ep}?client=gtx&sl=en&tl=zh-TW&dt=t&q={urllib.parse.quote(text)}"
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "*/*",
                },
            )
            with urllib.request.urlopen(req, timeout=7, context=ctx) as r:
                raw = r.read().decode("utf-8")
                data = json.loads(raw)
                if isinstance(data, list) and data:
                    if isinstance(data[0], str):
                        res = data[0].strip()
                    elif isinstance(data[0], list):
                        res = "".join([seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0]]).strip()
                    else:
                        res = ""
                    if res and _has_zh(res):
                        return res
        except Exception:
            pass
    return ""

def _mymemory_single(text, ctx):
    try:
        mm_url = f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(text[:450])}&langpair=en|zh-TW"
        mm_req = urllib.request.Request(mm_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(mm_req, timeout=7, context=ctx) as r:
            mm_data = json.loads(r.read().decode("utf-8"))
            mm_txt = ((mm_data.get("responseData") or {}).get("translatedText") or "").strip()
            if mm_txt and _has_zh(mm_txt) and "MYMEMORY WARNING" not in mm_txt.upper():
                return mm_txt
    except Exception:
        pass
    return ""

def translate_batch_zh(texts):
    clean_list = []
    for raw in texts:
        t = (raw or "").strip()
        if t and t not in clean_list:
            clean_list.append(t)

    need = []
    for t in clean_list:
        with TRANS_LOCK:
            cached = TRANS_CACHE.get(t)
        if cached and _has_zh(cached):
            continue
        if _has_zh(t):
            with TRANS_LOCK:
                TRANS_CACHE[t] = t
            continue
        need.append(t)

    if need:
        ctx = ssl._create_unverified_context()
        chunk_size = 10
        updated = False
        for i in range(0, len(need), chunk_size):
            chunk = need[i:i + chunk_size]
            joined = "\n".join(chunk)
            zh_joined = _google_gtx_single(joined, ctx)
            parts = [p.strip() for p in zh_joined.split("\n")] if zh_joined else []

            if len(parts) == len(chunk) and all(_has_zh(p) for p in parts):
                with TRANS_LOCK:
                    for orig, zh_p in zip(chunk, parts):
                        TRANS_CACHE[orig] = zh_p
                updated = True
            else:
                for orig in chunk:
                    res = _google_gtx_single(orig, ctx) or _mymemory_single(orig, ctx)
                    if res and _has_zh(res):
                        with TRANS_LOCK:
                            TRANS_CACHE[orig] = res
                        updated = True
                    time.sleep(0.12)
            time.sleep(0.18)

        if updated:
            _save_disk_trans_cache()

    out_map = {}
    for t in clean_list:
        with TRANS_LOCK:
            val = TRANS_CACHE.get(t, "")
        out_map[t] = val if _has_zh(val) else glossary_fallback_zh(t)
    return out_map

def translate_zh(text):
    t = (text or "").strip()
    if not t:
        return ""
    return translate_batch_zh([t]).get(t, glossary_fallback_zh(t))

MACRO_RAW = [
    ("^TNX", "美國10年期公債殖利率", "美債市場", "反映長天期利率與資金避險情緒，4.5% 以上常牽動科技股估值。", "10 year Treasury yield bond market"),
    ("^FVX", "美國5年期公債殖利率", "美債市場", "反映中期利率預期與資金輪動節奏。", "5 year Treasury yield Federal Reserve"),
    ("^TYX", "美國30年期公債殖利率", "美債市場", "反映超長天期利率與通膨預期。", "30 year Treasury yield inflation"),
    ("^IRX", "美國3個月國庫券殖利率", "美債市場", "反映短端利率與聯準會政策利率路徑。", "3 month Treasury bill yield Fed"),
    ("DX-Y.NYB", "美元指數 (DXY)", "國際外匯", "反映美元對一籃子主要貨幣強弱，影響全球資產與原物料定價。", "US dollar index DXY forex"),
    ("TWD=X", "美元 / 台幣匯率 (USD/TWD)", "國際外匯", "觀察外資進出與台幣強弱，影響台股與出口族群表現。", "USD TWD exchange rate Taiwan dollar"),
    ("JPY=X", "美元 / 日圓匯率 (USD/JPY)", "國際外匯", "反映日圓走勢與套利交易平倉風險。", "USD JPY exchange rate Bank of Japan"),
    ("EURUSD=X", "歐元 / 美元匯率 (EUR/USD)", "國際外匯", "反映歐美央行政策與資金流向。", "EUR USD exchange rate ECB Fed"),
    ("CNY=X", "美元 / 人民幣匯率 (USD/CNH)", "國際外匯", "觀察中國經濟與匯率波動對亞洲市場影響。", "USD CNY exchange rate China yuan"),
    ("GC=F", "黃金期貨 (Gold)", "貴金屬", "避險資產與抗通膨指標，地緣風險升溫時常受青睞。", "Gold price market safe haven"),
    ("SI=F", "白銀期貨 (Silver)", "貴金屬", "兼具貴金屬避險與工業應用需求。", "Silver price commodity market"),
    ("PL=F", "白金期貨 (Platinum)", "貴金屬", "貴金屬與工業催化需求指標。", "Platinum price commodity"),
    ("PA=F", "鈀金期貨 (Palladium)", "貴金屬", "貴金屬與汽車催化劑供需指標。", "Palladium price commodity"),
    ("CL=F", "WTI 原油期貨", "能源商品", "美國原油基準報價，牽動通膨預期與能源類股。", "WTI crude oil price inflation"),
    ("BZ=F", "布蘭特原油期貨", "能源商品", "全球原油基準報價，反映供應與地緣局勢。", "Brent crude oil price OPEC"),
    ("NG=F", "天然氣期貨", "能源商品", "反映季節氣候與能源供需變化。", "Natural gas price energy"),
    ("HG=F", "期銅報價 (Copper)", "工業金屬", "常被視為全球景氣與 AI 基礎建設用電擴張風向球。", "Copper price global economy"),
    ("ZC=F", "玉米期貨 (Corn)", "農糧與通膨", "反映全球農糧供應與食品通膨壓力。", "Corn futures agriculture inflation"),
    ("ZW=F", "小麥期貨 (Wheat)", "農糧與通膨", "反映全球穀物供需與氣候影響。", "Wheat futures food inflation"),
    ("ZS=F", "黃豆期貨 (Soybeans)", "農糧與通膨", "反映農糧與飼料成本變化。", "Soybeans futures agriculture"),
]
MACRO_LIST = [
    {"symbol": sym, "label": lbl, "cat": "總經商品", "sub_cat": sc, "role": role, "kw": kw}
    for sym, lbl, sc, role, kw in MACRO_RAW
]

CP_FALLBACK = [
    {"symbol": "BTC-USD", "ticker": "BTC", "rank": 1, "label": "Bitcoin (BTC)", "cat": "加密貨幣", "role": "加密市場龍頭，資金風向與流動性指標。", "kw": "Bitcoin BTC crypto market", "image": "https://assets.coingecko.com/coins/images/1/large/bitcoin.png"},
    {"symbol": "ETH-USD", "ticker": "ETH", "rank": 2, "label": "Ethereum (ETH)", "cat": "加密貨幣", "role": "智慧合約與鏈上生態核心資產。", "kw": "Ethereum ETH crypto market", "image": "https://assets.coingecko.com/coins/images/279/large/ethereum.png"},
    {"symbol": "USDT-USD", "ticker": "USDT", "rank": 3, "label": "Tether (USDT)", "cat": "加密貨幣", "role": "主要美元穩定幣，反映市場資金水位。", "kw": "USDT stablecoin crypto", "image": "https://assets.coingecko.com/coins/images/325/large/Tether.png"},
    {"symbol": "USDC-USD", "ticker": "USDC", "rank": 4, "label": "USDC (USDC)", "cat": "加密貨幣", "role": "合規美元穩定幣之一，常用於鏈上結算。", "kw": "USDC stablecoin crypto", "image": "https://assets.coingecko.com/coins/images/6319/large/usdc.png"},
    {"symbol": "BNB-USD", "ticker": "BNB", "rank": 5, "label": "BNB (BNB)", "cat": "加密貨幣", "role": "交易所與生態代幣代表。", "kw": "BNB Binance crypto", "image": "https://assets.coingecko.com/coins/images/825/large/bnb-icon2_2x.png"},
]

IDX_RAW = [
    ("^GSPC", "標普 500 指數 (S&P 500)", "美股大盤核心指標", "S&P 500 stock market"),
    ("^IXIC", "那斯達克綜合指數 (NASDAQ)", "科技與成長股走勢指標", "Nasdaq tech stocks AI"),
    ("^DJI", "道瓊工業指數 (Dow Jones)", "美國大型藍籌股指標", "Dow Jones stocks market"),
    ("^NDX", "那斯達克 100 指數 (NASDAQ 100)", "大型科技與 AI 龍頭指標", "Nasdaq 100 big tech"),
    ("^SOX", "費城半導體指數 (SOX)", "半導體與 AI 晶片供應鏈指標", "semiconductor chip stocks"),
    ("^RUT", "羅素 2000 指數 (Russell 2000)", "美國中小型股風險偏好指標", "Russell 2000 small cap stocks"),
    ("^VIX", "恐慌指數 (CBOE VIX)", "未來 30 天隱含波動率指標", "VIX volatility market fear"),
    ("^TNX", "美國10年期公債殖利率", "反映長天期利率與資金避險情緒，4.5% 以上常牽動科技股估值。", "10 year Treasury yield bond market"),
    ("DX-Y.NYB", "美元指數 (DXY)", "美元強弱指標", "US dollar index DXY"),
    ("^FVX", "美國5年期公債殖利率", "反映中期利率預期與資金輪動節奏。", "5 year Treasury yield Federal Reserve"),
    ("^N225", "日經 225 指數 (Nikkei 225)", "日本股市大盤指標", "Nikkei 225 Japan"),
    ("^HSI", "香港恆生指數 (Hang Seng)", "港股市場指標", "Hang Seng index"),
    ("^KS11", "韓國綜合股價指數 (KOSPI)", "韓股與記憶體/半導體供應鏈指標", "KOSPI Korea"),
    ("^GDAXI", "德國 DAX 指數", "歐洲主要股市指標", "DAX Germany index"),
    ("^FTSE", "英國富時 100 指數", "英國股市指標", "FTSE 100 UK"),
]
IDX = [{"symbol": sym, "label": lbl, "cat": "全球指數", "role": role, "kw": kw} for sym, lbl, role, kw in IDX_RAW]

TW_INDEX = {
    "symbol": "^TWII",
    "label": "加權指數 (TAIEX)",
    "cat": "台股大盤",
    "kind": "INDEX",
    "role": "台灣證券交易所加權股價指數，反映台股整體大盤與權值股走勢。",
    "kw": "台股 加權指數 TAIEX"
}

US_TECH_100_RAW = [
    ("NVDA", "NVIDIA 輝達", "AI 運算與 GPU 晶片龍頭"),
    ("AAPL", "Apple 蘋果", "消費電子裝置與生態系龍頭"),
    ("GOOGL", "Alphabet Google", "搜尋、YouTube、雲端與 Gemini AI"),
    ("MSFT", "Microsoft 微軟", "Azure 雲端、Copilot 與企業軟體"),
    ("AMZN", "Amazon 亞馬遜", "AWS 雲端運算與電商物流"),
    ("META", "Meta 臉書/IG", "社群平台、廣告與 AI 模型"),
    ("AVGO", "Broadcom 博通", "網通晶片與客製化 AI 晶片"),
    ("TSLA", "Tesla 特斯拉", "電動車、能源儲能與自駕/機器人"),
    ("MU", "Micron 美光", "HBM 與 DRAM/NAND 記憶體大廠"),
    ("PLTR", "Palantir", "企業與國防資料分析 AI 軟體"),
    ("NFLX", "Netflix 網飛", "串流影音平台龍頭"),
    ("ORCL", "Oracle 甲骨文", "資料庫與雲端基礎設施"),
    ("CRM", "Salesforce", "企業 CRM 與 AI 客服平台"),
    ("CSCO", "Cisco 思科", "企業網路與資安設備"),
    ("AMD", "AMD 超微", "CPU 與 AI GPU 晶片大廠"),
    ("IBM", "IBM", "混合雲與企業 AI 服務"),
    ("NOW", "ServiceNow", "企業工作流自動化 AI 平台"),
    ("INTU", "Intuit", "財稅與中小企業財務軟體"),
    ("TXN", "Texas Instruments 德儀", "類比與嵌入式半導體"),
    ("QCOM", "Qualcomm 高通", "行動處理器與連網晶片"),
    ("AMAT", "Applied Materials 應材", "半導體晶圓製造設備"),
    ("LRCX", "Lam Research 科林研發", "蝕刻與沉積半導體設備"),
    ("KLAC", "KLA 科磊", "半導體製程檢測與量測設備"),
    ("ADI", "Analog Devices 亞德諾", "高效能類比與混合訊號晶片"),
    ("ARM", "ARM 安謀", "處理器架構與 IP 授權"),
    ("CRWD", "CrowdStrike", "雲端端點與 AI 資安平台"),
    ("PANW", "Palo Alto Networks", "網路與雲端資安大廠"),
    ("SNPS", "Synopsys 新思", "晶片設計 EDA 工具與 IP"),
    ("CDNS", "Cadence 益華", "晶片設計 EDA 軟體與系統驗證"),
    ("ADBE", "Adobe", "創意設計與數位媒體軟體"),
    ("ASML", "ASML 艾司摩爾", "高階微影設備龍頭"),
    ("TSM", "TSMC 台積電 ADR", "全球晶圓代工龍頭"),
    ("MRVL", "Marvell 邁威爾", "資料中心網路與客製化晶片"),
    ("ANET", "Arista Networks", "資料中心高速網路交換器"),
    ("INTC", "Intel 英特爾", "x86 處理器與晶圓代工"),
    ("COIN", "Coinbase", "美國上市加密貨幣交易所"),
    ("MSTR", "Strategy (MSTR)", "企業比特幣儲備與軟體公司"),
    ("DELL", "Dell 戴爾", "AI 伺服器與企業 IT 基礎設施"),
    ("SNOW", "Snowflake", "雲端資料倉儲與資料平台"),
    ("NET", "Cloudflare", "全球邊緣網路與資安服務"),
]
STK = [
    {"symbol": sym, "label": lbl, "cat": "美股科技/AI", "role": role, "kw": f"{lbl} stock AI tech"}
    for sym, lbl, role in US_TECH_100_RAW
]

TW_ETFS = [
    {"symbol": "0050.TW", "label": "0050 元大台灣50", "cat": "台股ETF", "kind": "ETF", "role": "追蹤台灣市值前 50 大上市公司之 ETF。", "kw": "0050 元大台灣50"},
    {"symbol": "0056.TW", "label": "0056 元大高股息", "cat": "台股ETF", "kind": "ETF", "role": "台股高股息主題 ETF 代表之一。", "kw": "0056 元大高股息"},
    {"symbol": "00878.TW", "label": "00878 國泰永續高股息", "cat": "台股ETF", "kind": "ETF", "role": "結合 ESG 與高股息篩選之台股 ETF。", "kw": "00878 國泰永續高股息"},
    {"symbol": "00919.TW", "label": "00919 群益台灣精選高息", "cat": "台股ETF", "kind": "ETF", "role": "台股精選高股息 ETF。", "kw": "00919 群益台灣精選高息"},
    {"symbol": "00929.TW", "label": "00929 復華台灣科技優息", "cat": "台股ETF", "kind": "ETF", "role": "聚焦台灣科技股之月配息 ETF。", "kw": "00929 復華台灣科技優息"},
    {"symbol": "006208.TW", "label": "006208 富邦台50", "cat": "台股ETF", "kind": "ETF", "role": "追蹤台灣 50 指數之 ETF。", "kw": "006208 富邦台50"},
]

TW_STOCKS_100_RAW = [
    ("2330.TW", "2330 台積電", "全球晶圓代工龍頭"),
    ("2317.TW", "2317 鴻海", "AI 伺服器與電子代工龍頭"),
    ("2454.TW", "2454 聯發科", "手機與邊緣 AI 晶片設計龍頭"),
    ("2308.TW", "2308 台達電", "電源供應與 AI 機櫃散熱/能源管理"),
    ("2881.TW", "2881 富邦金", "台灣大型金融控股公司"),
    ("2882.TW", "2882 國泰金", "台灣大型金融控股公司"),
    ("3711.TW", "3711 日月光投控", "全球半導體封測龍頭"),
    ("2382.TW", "2382 廣達", "AI 伺服器與筆電 ODM 大廠"),
    ("2412.TW", "2412 中華電", "台灣電信龍頭與防禦型標的"),
    ("2891.TW", "2891 中信金", "台灣金融控股公司"),
    ("6669.TW", "6669 緯穎", "雲端資料中心 AI 伺服器大廠"),
    ("2345.TW", "2345 智邦", "資料中心高速網路交換器大廠"),
    ("2303.TW", "2303 聯電", "成熟製程晶圓代工大廠"),
    ("2886.TW", "2886 兆豐金", "公股金融控股公司"),
    ("2383.TW", "2383 台光電", "高階銅箔基板 CCL 大廠"),
    ("3017.TW", "3017 奇鋐", "伺服器與 AI 散熱模組大廠"),
    ("2884.TW", "2884 玉山金", "金融控股公司"),
    ("2885.TW", "2885 元大金", "證券與金融控股公司"),
    ("2327.TW", "2327 國巨", "被動元件大廠"),
    ("3231.TW", "3231 緯創", "AI 伺服器與 PC 代工大廠"),
    ("1216.TW", "1216 統一", "台灣食品與流通龍頭"),
    ("2603.TW", "2603 長榮", "貨櫃航運龍頭之一"),
    ("2357.TW", "2357 華碩", "AI PC、主機板與伺服器品牌"),
    ("3008.TW", "3008 大立光", "高階手機鏡頭光學龍頭"),
    ("3661.TW", "3661 世芯-KY", "客製化 AI ASIC 設計服務大廠"),
    ("2379.TW", "2379 瑞昱", "網通與音訊 IC 設計大廠"),
    ("3034.TW", "3034 聯詠", "顯示驅動與 SoC IC 設計大廠"),
    ("3443.TW", "3443 創意", "ASIC 設計服務與矽智財大廠"),
    ("3037.TW", "3037 欣興", "ABF 載板與 PCB 大廠"),
    ("6415.TW", "6415 矽力*-KY", "電源管理 IC 設計大廠"),
]
TW_STOCKS = [
    {"symbol": sym, "label": lbl, "cat": "台股個股", "kind": "STOCK", "role": role, "kw": lbl}
    for sym, lbl, role in TW_STOCKS_100_RAW
]

# 活潑有層次的冰藍紫／深靛藍賽博光感雙主題
THEMES = {
    "light": {
        "bg": "#EEF2FF", "card": "#FFFFFF", "summary_card": "#E0E7FF", "border": "#C7D2FE",
        "seg_bg": "#DCE4FF", "seg_act": "#FFFFFF", "inp_bg": "#FFFFFF",
        "txt": "#1E1B4B", "sub": "#5B6387", "accent": "#2563EB",
        "purple": "#7C3AED", "teal": "#0D9488", "amber": "#D97706", "rose": "#E11D48",
        "green": "#059669", "red": "#E11D48", "star_on": "#F59E0B", "star_off": "#A5B4FC",
        "pill": "#E0E7FF", "pop_bg": "#F8FAFF", "pop_hdr": "#E0E7FF", "icon": "🌙",
        "chart_bg": "#F5F7FF", "grid": "#DCE4FF"
    },
    "dark": {
        "bg": "#0B1020", "card": "#141C33", "summary_card": "#1E294B", "border": "#28355E",
        "seg_bg": "#16203C", "seg_act": "#273766", "inp_bg": "#141C33",
        "txt": "#F1F5F9", "sub": "#94A3B8", "accent": "#38BDF8",
        "purple": "#A78BFA", "teal": "#2DD4BF", "amber": "#FBBF24", "rose": "#FB7185",
        "green": "#34D399", "red": "#FB7185", "star_on": "#FBBF24", "star_off": "#475569",
        "pill": "#1E294B", "pop_bg": "#0F1629", "pop_hdr": "#1B2645", "icon": "☀️",
        "chart_bg": "#11192E", "grid": "#233054"
    }
}

CHART_RANGES = [
    ("1天", "1d", "5m"),
    ("5天", "5d", "30m"),
    ("1個月", "1mo", "1d"),
    ("6個月", "6mo", "1d"),
    ("本年迄今", "ytd", "1d"),
    ("1年", "1y", "1d"),
    ("5年", "5y", "1wk"),
    ("最久", "max", "1mo")
]

ALL_CATEGORIES = [
    {"id": 0, "name": "自選清單", "desc": "個人關注標的與即時報價"},
    {"id": 1, "name": "總經商品", "desc": "公債殖利率、外匯、黃金與原油"},
    {"id": 2, "name": "加密Top100", "desc": "全球市值前 100 加密貨幣"},
    {"id": 3, "name": "全球指數", "desc": "美股與全球主要市場指數"},
    {"id": 4, "name": "美股科技100", "desc": "美股科技與 AI 產業代表標的"},
    {"id": 5, "name": "台股焦點", "desc": "台股大盤、ETF 與權值股"},
    {"id": 6, "name": "總經新聞50", "desc": "全球總經與市場雙語新聞"},
]
DEFAULT_TAB_ORDER = [0, 1, 2, 3, 4, 5, 6]


STARTUP_VBS_PATH = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
    "MarketMonitor_Startup.vbs"
)

def is_autostart_enabled():
    try:
        return os.path.exists(STARTUP_VBS_PATH)
    except Exception:
        return False

def set_autostart_enabled(enable):
    try:
        os.makedirs(os.path.dirname(STARTUP_VBS_PATH), exist_ok=True)
        if enable:
            py_exe = os.path.abspath(sys.executable or "python.exe")
            py_dir = os.path.dirname(py_exe)
            pythonw_exe = os.path.join(py_dir, "pythonw.exe")
            runner_exe = pythonw_exe if os.path.exists(pythonw_exe) else py_exe
            script_path = os.path.abspath(__file__)
            work_dir = os.path.dirname(script_path)
            line1 = 'Set WshShell = CreateObject("WScript.Shell")'
            line2 = 'WshShell.CurrentDirectory = "' + work_dir + '"'
            line3 = 'WshShell.Run """' + runner_exe + '"" ""' + script_path + '""", 0, False'
            vbs_content = line1 + chr(13) + chr(10) + line2 + chr(13) + chr(10) + line3 + chr(13) + chr(10)
            with open(STARTUP_VBS_PATH, "w", encoding="mbcs", errors="replace") as vf:
                vf.write(vbs_content)
            return True, "已開啟「開機自動啟動」"
        else:
            if os.path.exists(STARTUP_VBS_PATH):
                os.remove(STARTUP_VBS_PATH)
            return True, "已取消「開機自動啟動」"
    except Exception as exc:
        return False, f"設定失敗：{exc}"
def load_cfg():
    if os.path.exists(CFG_FILE):
        try:
            d = json.load(open(CFG_FILE, "r", encoding="utf-8"))
            wl = d.get("watchlist")
            if not isinstance(wl, list) or not wl:
                wl = list(DEFAULT_WATCHLIST)
            t_ord = d.get("tab_order")
            if not isinstance(t_ord, list) or not t_ord:
                t_ord = list(DEFAULT_TAB_ORDER)
            else:
                t_ord = [int(x) for x in t_ord if int(x) in DEFAULT_TAB_ORDER]
                if not t_ord:
                    t_ord = list(DEFAULT_TAB_ORDER)
            t_hid = d.get("hidden_tabs")
            if not isinstance(t_hid, list):
                t_hid = []
            else:
                t_hid = [int(x) for x in t_hid if int(x) in DEFAULT_TAB_ORDER and int(x) not in t_ord]
            c_items = d.get("custom_items")
            if not isinstance(c_items, dict):
                c_items = {}
            return (
                d.get("theme", "light"),
                int(d.get("font_size", 10)),
                wl,
                t_ord,
                t_hid,
                c_items,
                float(d.get("detail_scale", 1.0)),
            )
        except Exception:
            pass
    save_cfg("light", 10, list(DEFAULT_WATCHLIST), list(DEFAULT_TAB_ORDER), [], {})
    return "light", 10, list(DEFAULT_WATCHLIST), list(DEFAULT_TAB_ORDER), [], {}, 1.0

def save_cfg(th, fs=10, watchlist=None, tab_order=None, hidden_tabs=None, custom_items=None, detail_scale=None):
    try:
        old = {}
        if os.path.exists(CFG_FILE):
            try:
                old = json.load(open(CFG_FILE, "r", encoding="utf-8"))
            except Exception:
                old = {}
        payload = {
            "theme": th,
            "font_size": fs,
            "watchlist": list(watchlist) if watchlist is not None else old.get("watchlist", list(DEFAULT_WATCHLIST)),
            "tab_order": list(tab_order) if tab_order is not None else old.get("tab_order", list(DEFAULT_TAB_ORDER)),
            "hidden_tabs": list(hidden_tabs) if hidden_tabs is not None else old.get("hidden_tabs", []),
            "custom_items": dict(custom_items) if custom_items is not None else old.get("custom_items", {}),
            "detail_scale": float(detail_scale) if detail_scale is not None else float(old.get("detail_scale", 1.0)),
        }
        json.dump(payload, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def _infer_target_tab_and_meta(sym, name, qtype="", exch=""):
    s_up = (sym or "").upper()
    qt = (qtype or "").upper()
    if s_up.endswith("-USD") or qt == "CRYPTOCURRENCY":
        tkr = s_up.replace("-USD", "")
        return 2, {
            "symbol": s_up, "ticker": tkr, "label": f"{name} ({tkr})" if name else s_up,
            "cat": "加密貨幣", "role": f"線上搜尋加密貨幣標的（{exch or 'Crypto'}）",
            "kw": f"{name} {tkr} crypto", "target_tab": 2
        }
    if s_up.endswith(".TW") or s_up.endswith(".TWO"):
        code_num = s_up.split(".")[0]
        is_etf = (qt == "ETF") or code_num.startswith("00")
        return 5, {
            "symbol": s_up, "label": f"{code_num} {name}" if name and code_num not in name else (name or s_up),
            "cat": "台股ETF" if is_etf else "台股個股",
            "kind": "ETF" if is_etf else "STOCK",
            "role": f"線上搜尋台股標的（{exch or 'TWSE/TPEx'}）",
            "kw": f"{code_num} {name}", "target_tab": 5
        }
    if s_up.startswith("^") or qt == "INDEX":
        return 3, {
            "symbol": s_up, "label": f"{name} ({s_up})" if name else s_up,
            "cat": "全球指數", "role": f"線上搜尋市場指數（{exch or 'Index'}）",
            "kw": f"{name} {s_up} index", "target_tab": 3
        }
    if "=F" in s_up or "=X" in s_up or qt in ("FUTURE", "CURRENCY", "COMMODITY"):
        sub_c = "國際外匯" if "=X" in s_up else "總經期貨商品"
        return 1, {
            "symbol": s_up, "label": f"{name} ({s_up})" if name else s_up,
            "cat": "總經商品", "sub_cat": sub_c,
            "role": f"線上搜尋總經商品（{exch or sub_c}）",
            "kw": f"{name} {s_up}", "target_tab": 1
        }
    return 4, {
        "symbol": s_up, "label": f"{name} ({s_up})" if name else s_up,
        "cat": "美股科技/AI", "role": f"線上搜尋美股/ETF（{exch or 'US'}）",
        "kw": f"{name} {s_up} stock", "target_tab": 4
    }

def search_yahoo_online(query_str):
    q = (query_str or "").strip()
    if not q:
        return []
    ctx = ssl._create_unverified_context()
    queries_to_try = [q]
    if q.isdigit() and 4 <= len(q) <= 6:
        queries_to_try.append(f"{q}.TW")
    seen = set()
    results = []
    for q_item in queries_to_try:
        url = f"https://query2.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(q_item)}&quotesCount=12&newsCount=0"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        try:
            with urllib.request.urlopen(req, timeout=5, context=ctx) as r:
                data = json.loads(r.read().decode("utf-8"))
                for qd in (data.get("quotes") or []):
                    sym = (qd.get("symbol") or "").strip().upper()
                    if not sym or sym in seen:
                        continue
                    qtype = (qd.get("quoteType") or "").upper()
                    if qtype not in ("EQUITY", "ETF", "INDEX", "CRYPTOCURRENCY", "FUTURE", "CURRENCY", "MUTUALFUND"):
                        continue
                    seen.add(sym)
                    disp_name = (qd.get("shortname") or qd.get("longname") or sym).strip()
                    exch = (qd.get("exchDisp") or qd.get("exchange") or "").strip()
                    _, meta = _infer_target_tab_and_meta(sym, disp_name, qtype, exch)
                    meta["is_online_result"] = True
                    results.append(meta)
        except Exception:
            pass
    return results[:12]

def fq(sym):
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=2d&interval=1d",
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5, context=ctx) as r:
            m = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]["meta"]
            p = float(m.get("regularMarketPrice") or 0.0)
            pc = float(m.get("chartPreviousClose") or m.get("previousClose") or p)
            mc = float(m.get("marketCap") or 0.0)
            vl = float(m.get("regularMarketVolume") or 0.0)
            if p <= 0:
                return {"ok": False}
            sc = mc if mc > 0 else (p * vl if vl > 0 else p)
            return {"ok": True, "price": p, "pct": ((p - pc) / pc * 100.0) if pc else 0.0, "cur": m.get("currency", "USD"), "sc": sc}
    except Exception:
        return {"ok": False}

def fetch_chart_series(sym, rng, ivl):
    ctx = ssl._create_unverified_context()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval={ivl}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"})
    try:
        with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
            res = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]
            meta = res.get("meta", {})
            ts_list = res.get("timestamp") or []
            closes = res["indicators"]["quote"][0].get("close") or []
            pts = []
            for ts, c in zip(ts_list, closes):
                if ts is not None and c is not None and float(c) > 0:
                    pts.append((int(ts), float(c)))
            cur = meta.get("currency", "USD")
            prev_close = float(meta.get("chartPreviousClose") or (pts[0][1] if pts else 0.0))
            return {"ok": True, "pts": pts, "cur": cur, "prev_close": prev_close}
    except Exception:
        return {"ok": False, "pts": [], "cur": "USD", "prev_close": 0.0}


def _stooq_5y_start_price(sym, ctx, hdrs):
    s_up = (sym or "").strip().upper()
    cand_codes = []
    if s_up == "^GSPC":
        cand_codes = ["^SPX"]
    elif s_up == "^NDX":
        cand_codes = ["^NDX"]
    elif s_up == "^DJI":
        cand_codes = ["^DJI"]
    elif s_up == "^IXIC":
        cand_codes = ["^NDQ"]
    elif s_up == "^TWII":
        cand_codes = ["^TWII"]
    elif s_up.endswith(".TW"):
        cand_codes = [f"{s_up[:-3]}.TW"]
    elif s_up.endswith("-USD"):
        tkr = s_up[:-4].lower()
        cand_codes = [f"{tkr}.v"]
    elif s_up.isalpha():
        cand_codes = [f"{s_up.lower()}.us"]

    cutoff_str = (datetime.date.today() - datetime.timedelta(days=1825)).strftime("%Y-%m-%d")
    for code in cand_codes:
        try:
            url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(code)}&i=d"
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=7, context=ctx) as r:
                lines = r.read().decode("utf-8", errors="ignore").splitlines()
                for ln in lines[1:]:
                    cols = ln.strip().split(",")
                    if len(cols) >= 5 and cols[0] >= cutoff_str:
                        try:
                            val = float(cols[4])
                            if val > 0:
                                return val
                        except Exception:
                            pass
        except Exception:
            pass
    return None

def fetch_wallstreet_ma_and_periods(sym):
    ctx = ssl._create_unverified_context()
    q_sym = urllib.parse.quote(sym)
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        url_5y = f"https://query1.finance.yahoo.com/v8/finance/chart/{q_sym}?range=5y&interval=1d"
        req_5y = urllib.request.Request(url_5y, headers=hdrs)
        with urllib.request.urlopen(req_5y, timeout=8, context=ctx) as r:
            res = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]
            meta = res.get("meta", {})
            ts_list = res.get("timestamp") or []
            closes_raw = res["indicators"]["quote"][0].get("close") or []
            pairs = [(int(t), float(c)) for t, c in zip(ts_list, closes_raw) if t is not None and c is not None and float(c) > 0]
            if len(pairs) < 5:
                return {"ok": False}

            cs = [x[1] for x in pairs]
            now_p = float(meta.get("regularMarketPrice") or cs[-1])
            if now_p <= 0:
                now_p = cs[-1]

            prev_1d = cs[-2] if len(cs) >= 2 else now_p
            try:
                url_1d = f"https://query1.finance.yahoo.com/v8/finance/chart/{q_sym}?range=5d&interval=1d"
                req_1d = urllib.request.Request(url_1d, headers=hdrs)
                with urllib.request.urlopen(req_1d, timeout=6, context=ctx) as r1:
                    res1 = json.loads(r1.read().decode("utf-8"))["chart"]["result"][0]
                    meta1 = res1.get("meta", {})
                    c1_list = [float(x) for x in (res1["indicators"]["quote"][0].get("close") or []) if x is not None and float(x) > 0]
                    if len(c1_list) >= 2 and abs(c1_list[-1] - now_p) / max(1e-9, now_p) < 0.03:
                        prev_1d = c1_list[-2]
                    elif meta1.get("chartPreviousClose") and float(meta1.get("chartPreviousClose")) > 0:
                        prev_1d = float(meta1.get("chartPreviousClose"))
            except Exception:
                pass

            p_5d = cs[-6] if len(cs) >= 6 else cs[0]
            p_7d = cs[-8] if len(cs) >= 8 else cs[0]
            p_1m = cs[-22] if len(cs) >= 22 else cs[0]
            p_6m = cs[-127] if len(cs) >= 127 else cs[0]
            p_1y = cs[-253] if len(cs) >= 253 else cs[0]

            cur_year = datetime.datetime.now().year
            ytd_base = cs[0]
            for idx_y, (t_sec, c_val) in enumerate(pairs):
                if datetime.datetime.fromtimestamp(t_sec).year == cur_year:
                    ytd_base = pairs[idx_y - 1][1] if idx_y > 0 else c_val
                    break

            # 多來源找 5 年前起點價格：5y日線 -> 5y週線 -> 5y月線 -> Stooq -> max月線/週線
            p_5y = None
            has_5y = False

            if len(cs) >= 800:
                p_5y = cs[0]
                has_5y = True

            if not has_5y:
                for rng_p, ivl_p, min_cnt, pick_mode in [
                    ("5y", "1wk", 100, "first"),
                    ("5y", "1mo", 18, "first"),
                    ("max", "1mo", 24, "60_or_first"),
                    ("max", "1wk", 120, "260_or_first"),
                ]:
                    try:
                        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{q_sym}?range={rng_p}&interval={ivl_p}"
                        req_x = urllib.request.Request(u, headers=hdrs)
                        with urllib.request.urlopen(req_x, timeout=7, context=ctx) as rx:
                            res_x = json.loads(rx.read().decode("utf-8"))["chart"]["result"][0]
                            cx = [
                                float(x) for x in (res_x["indicators"]["quote"][0].get("close") or [])
                                if x is not None and float(x) > 0
                            ]
                            if len(cx) >= min_cnt:
                                if pick_mode == "60_or_first":
                                    p_5y = cx[-60] if len(cx) >= 60 else cx[0]
                                elif pick_mode == "260_or_first":
                                    p_5y = cx[-260] if len(cx) >= 260 else cx[0]
                                else:
                                    p_5y = cx[0]
                                has_5y = True
                                break
                    except Exception:
                        pass

            if not has_5y:
                st_p = _stooq_5y_start_price(sym, ctx, hdrs)
                if st_p and st_p > 0:
                    p_5y = st_p
                    has_5y = True

            def _calc_chg(base):
                if not base or base <= 0:
                    return 0.0, 0.0
                d = now_p - base
                return d, (d / base * 100.0)

            periods = [
                ("1天", *_calc_chg(prev_1d), True),
                ("5天", *_calc_chg(p_5d), True),
                ("7天", *_calc_chg(p_7d), True),
                ("1個月", *_calc_chg(p_1m), True),
                ("半年", *_calc_chg(p_6m), True),
                ("本年至今", *_calc_chg(ytd_base), True),
                ("1年", *_calc_chg(p_1y), True),
                ("5年", (*_calc_chg(p_5y), True) if (has_5y and p_5y and p_5y > 0) else (0.0, 0.0, False)),
            ]

            def _sma(n):
                if len(cs) < n:
                    return sum(cs) / len(cs)
                return sum(cs[-n:]) / float(n)

            ma20 = _sma(20)
            ma50 = _sma(50)
            ma100 = _sma(100)
            ma200 = _sma(200)

            prev_ma50 = sum(cs[-55:-5]) / 50.0 if len(cs) >= 55 else ma50
            prev_ma200 = sum(cs[-205:-5]) / 200.0 if len(cs) >= 205 else ma200
            cross_note = "無近期交叉訊號"
            if prev_ma50 <= prev_ma200 and ma50 > ma200:
                cross_note = "🔥 近期出現【黃金交叉】（50MA 向上突破 200MA，機構長線轉多訊號）"
            elif prev_ma50 >= prev_ma200 and ma50 < ma200:
                cross_note = "⚠️ 近期出現【死亡交叉】（50MA 向下跌破 200MA，機構長線轉空警戒）"
            elif ma50 > ma200:
                cross_note = "50MA 位於 200MA 上方（中期多頭架構維持）"
            else:
                cross_note = "50MA 位於 200MA 下方（中期空頭架構壓制）"

            rets = [(cs[i] - cs[i - 1]) / cs[i - 1] for i in range(max(1, len(cs) - 20), len(cs)) if cs[i - 1] > 0]
            daily_vol = (sum(r * r for r in rets) / len(rets)) ** 0.5 if rets else 0.015
            move_10d_pct = max(2.0, min(18.0, daily_vol * (10 ** 0.5) * 100.0))

            return {
                "ok": True,
                "now_p": now_p,
                "cs": cs,
                "periods": periods,
                "ma20": ma20,
                "ma50": ma50,
                "ma100": ma100,
                "ma200": ma200,
                "cross_note": cross_note,
                "move_10d_pct": move_10d_pct,
            }
    except Exception:
        return {"ok": False}

def fetch_crypto_top100_daily():
    today_str = datetime.date.today().isoformat()
    saved = {}
    if os.path.exists(CRYPTO_RANK_FILE):
        try:
            saved = json.load(open(CRYPTO_RANK_FILE, "r", encoding="utf-8"))
        except Exception:
            saved = {}

    if saved.get("date") == today_str and len(saved.get("items", [])) >= 50:
        return saved["items"], saved.get("added", []), saved.get("removed", []), saved.get("prev_date", "")

    ctx = ssl._create_unverified_context()
    url = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&page=1&sparkline=false"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            arr = json.loads(r.read().decode("utf-8"))
            new_items = []
            for idx_i, coin in enumerate(arr[:100], start=1):
                sym_raw = str(coin.get("symbol") or "").upper()
                name_raw = str(coin.get("name") or sym_raw)
                y_sym = f"{sym_raw}-USD"
                price = float(coin.get("current_price") or 0.0)
                pct = float(coin.get("price_change_percentage_24h") or 0.0)
                mcap = float(coin.get("market_cap") or 0.0)
                img_url = str(coin.get("image") or "")
                new_items.append({
                    "symbol": y_sym,
                    "coin_id": coin.get("id", ""),
                    "ticker": sym_raw,
                    "rank": idx_i,
                    "label": f"{name_raw} ({sym_raw})",
                    "cat": "加密貨幣",
                    "role": f"全球市值第 {idx_i} 名加密貨幣（市值 ${mcap/1e9:,.2f}B）",
                    "kw": f"{name_raw} {sym_raw} crypto",
                    "image": img_url,
                    "init_price": price,
                    "init_pct": pct,
                    "init_sc": mcap
                })

            old_items = saved.get("items", [])
            old_syms = [x["symbol"] for x in old_items]
            new_syms = [x["symbol"] for x in new_items]
            if old_syms:
                added = [x["label"] for x in new_items if x["symbol"] not in set(old_syms)]
                removed = [x["label"] for x in old_items if x["symbol"] not in set(new_syms)]
                prev_date = saved.get("date", "")
            else:
                added, removed, prev_date = [], [], today_str

            payload = {"date": today_str, "prev_date": prev_date, "items": new_items, "added": added, "removed": removed}
            json.dump(payload, open(CRYPTO_RANK_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            return new_items, added, removed, prev_date
    except Exception:
        if saved.get("items"):
            return saved["items"], saved.get("added", []), saved.get("removed", []), saved.get("prev_date", "")
        return list(CP_FALLBACK), [], [], today_str

def download_real_coin_png(ticker, img_url):
    tkr = (ticker or "coin").strip()
    safe_name = "".join(ch for ch in tkr.lower() if ch.isalnum()) or "coin"
    png_path = os.path.join(ICON_DIR, f"{safe_name}.png")
    if os.path.exists(png_path) and os.path.getsize(png_path) > 120:
        try:
            with open(png_path, "rb") as f:
                return f.read()
        except Exception:
            pass
    if not img_url:
        return None
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/*"})
    try:
        with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
            raw = r.read()
            if not raw:
                return None
            if raw[:8] == b"\x89PNG\r\n\x1a\n":
                with open(png_path, "wb") as f:
                    f.write(raw)
                return raw
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(raw)).convert("RGBA").resize((32, 32))
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                out_bytes = buf.getvalue()
                with open(png_path, "wb") as f:
                    f.write(out_bytes)
                return out_bytes
            except Exception:
                return None
    except Exception:
        return None

def fetch_headlines(kw, count=5, lang="en", do_translate=True):
    ctx = ssl._create_unverified_context()
    q = urllib.parse.quote(kw)
    url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en" if lang == "en" else f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw_items = []
    try:
        with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
            root = ET.fromstring(r.read())
            for item in root.findall(".//item")[:count]:
                el = item.find("title")
                lk = item.find("link")
                pub = item.find("pubDate")
                if el is not None and el.text:
                    t = el.text.strip()
                    src = ""
                    if " - " in t:
                        t, src = t.rsplit(" - ", 1)
                        t, src = t.strip(), src.strip()
                    raw_items.append({
                        "en": t, "zh": t, "src": src,
                        "link": (lk.text.strip() if lk is not None and lk.text else ""),
                        "pub": (pub.text.strip() if pub is not None and pub.text else "")
                    })
    except Exception:
        pass

    if raw_items and do_translate:
        zh_map = translate_batch_zh([x["en"] for x in raw_items])
        for x in raw_items:
            x["zh"] = zh_map.get(x["en"], x["en"])
    return raw_items

def fetch_top50_economic_headlines():
    queries = [
        "Federal Reserve interest rate inflation economy",
        "US stock market Wall Street earnings policy",
        "Bank of Japan yen economy global markets",
        "US China tariffs trade economy policy"
    ]
    seen_titles = set()
    collected = []
    for q in queries:
        items = fetch_headlines(q, count=16, lang="en", do_translate=False)
        for it in items:
            key = it["en"].lower()[:60]
            if key not in seen_titles:
                seen_titles.add(key)
                collected.append(it)
            if len(collected) >= 50:
                break
        if len(collected) >= 50:
            break

    top50 = collected[:50]
    if top50:
        zh_map = translate_batch_zh([x["en"] for x in top50])
        for x in top50:
            x["zh"] = zh_map.get(x["en"], x["en"])
    return top50

def fetch_target_mean(sym):
    ctx = ssl._create_unverified_context()
    url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{urllib.parse.quote(sym)}?modules=financialData"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=4, context=ctx) as r:
            fd = json.loads(r.read().decode("utf-8"))["quoteSummary"]["result"][0]["financialData"]
            tm = fd.get("targetMeanPrice", {}).get("raw")
            cnt = fd.get("numberOfAnalystOpinions", {}).get("raw")
            if tm:
                return float(tm), int(cnt or 0)
    except Exception:
        pass
    return None, 0

def fetch_crypto_fear_greed():
    ctx = ssl._create_unverified_context()
    url = "https://api.alternative.me/fng/?limit=2"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=4, context=ctx) as r:
            arr = json.loads(r.read().decode("utf-8")).get("data") or []
            if arr:
                val = int(arr[0].get("value", 50))
                prev = int(arr[1].get("value", val)) if len(arr) > 1 else val
                return {"ok": True, "val": val, "diff": val - prev}
    except Exception:
        pass
    return {"ok": False}

def fmt_pct_str(val):
    return f"{'+' if val >= 0 else ''}{val:.2f}%"

def build_fear_and_wallstreet_block(cache, market_type="US"):
    vix_q = cache.get("^VIX", {})
    tnx_q = cache.get("^TNX", {})
    dxy_q = cache.get("DX-Y.NYB", {})
    gspc_q = cache.get("^GSPC", {})
    twii_q = cache.get("^TWII", {})
    twd_q = cache.get("TWD=X", {})
    gold_q = cache.get("GC=F", {})
    oil_q = cache.get("CL=F", {})

    vix_val = vix_q.get("price") if vix_q.get("ok") else None
    vix_pct = vix_q.get("pct") if vix_q.get("ok") else None
    tnx_val = tnx_q.get("price") if tnx_q.get("ok") else None
    tnx_pct = tnx_q.get("pct") if tnx_q.get("ok") else None
    dxy_val = dxy_q.get("price") if dxy_q.get("ok") else None
    dxy_pct = dxy_q.get("pct") if dxy_q.get("ok") else None
    gspc_val = gspc_q.get("price") if gspc_q.get("ok") else None
    gspc_pct = gspc_q.get("pct") if gspc_q.get("ok") else None
    twii_val = twii_q.get("price") if twii_q.get("ok") else None
    twii_pct = twii_q.get("pct") if twii_q.get("ok") else None
    twd_val = twd_q.get("price") if twd_q.get("ok") else None
    twd_pct = twd_q.get("pct") if twd_q.get("ok") else None
    gold_val = gold_q.get("price") if gold_q.get("ok") else None
    gold_pct = gold_q.get("pct") if gold_q.get("ok") else None
    oil_val = oil_q.get("price") if oil_q.get("ok") else None
    oil_pct = oil_q.get("pct") if oil_q.get("ok") else None

    if market_type == "CRYPTO":
        fg = fetch_crypto_fear_greed()
        if fg.get("ok"):
            fg_val = fg["val"]
            fg_diff = fg["diff"]
            fear_score = max(1, min(99, 100 - fg_val))
            diff_s = f"{'+' if fg_diff >= 0 else ''}{fg_diff}"
            fear_pct_str = f"市場恐慌指數 {fear_score}%（貪婪指數 {fg_val} / 100，較前日 {diff_s} 點）"
            scale_line = f"情緒量尺：0～24 極度恐慌｜25～49 恐慌｜50～74 貪婪｜75～100 極度貪婪（目前 {fg_val} 點）"
            if fg_val <= 24:
                fear_level = f"情緒極度恐慌（較中性 50 偏低 -{50 - fg_val} 點）"
                action_line = "市場處於恐慌拋售區，可分批觀察主流幣支撐並保留適度穩定幣。"
            elif fg_val <= 49:
                fear_level = f"偏弱與觀望氣氛（較中性 50 偏低 -{50 - fg_val} 點）"
                action_line = "市場氣氛偏保守，建議控制槓桿並留意關鍵支撐區表現。"
            elif fg_val <= 74:
                fear_level = f"偏樂觀與貪婪氣氛（較中性 50 偏高 +{fg_val - 50} 點）"
                action_line = "市場氣氛偏多，注意追高風險並做好停利與倉位控管。"
            else:
                fear_level = f"情緒極度貪婪（較中性 50 偏高 +{fg_val - 50} 點）"
                action_line = "FOMO 情緒升溫，短線波動風險增加，可適度分批鎖定獲利。"
        else:
            fear_pct_str = "暫無恐慌指數資料"
            fear_level = "可參考全球 VIX 風險指標"
            scale_line = "情緒量尺：0～24 極度恐慌｜25～49 恐慌｜50～74 貪婪｜75～100 極度貪婪"
            action_line = "請結合大盤與流動性變化審慎評估。"
        hdr_title = "📊 加密貨幣市場情緒指標（Crypto Fear & Greed）\n"
    elif market_type == "TW":
        if vix_val is None:
            fear_pct_str = "暫無資料"
            fear_level = "台股波動率參考中"
            scale_line = "波動參考：<16 溫和｜16～24 正常｜24～32 偏高｜>32 劇烈"
            action_line = "暫無即時數據，建議留意大盤量能與權值股走勢。"
        else:
            tw_drop_addon = max(0.0, -(twii_pct or 0.0) * 1.8)
            tw_est_vix = round(vix_val * 1.12 + tw_drop_addon, 2)
            fear_score = int(max(5, min(99, round((tw_est_vix - 12.0) / 26.0 * 100.0))))
            exp_1d_pct = tw_est_vix / math.sqrt(252.0)
            exp_30d_pct = tw_est_vix / math.sqrt(12.0)
            tw_chg_s = fmt_pct_str(twii_pct) if twii_pct is not None else "0.00%"
            fear_pct_str = f"台股波動情緒 {fear_score}%（參考波動度 {tw_est_vix:.2f}，大盤漲跌 {tw_chg_s}）"
            scale_line = f"波動參考：<16 溫和｜16～24 正常｜24～32 偏高｜>32 劇烈（目前 {tw_est_vix:.2f}）"
            if tw_est_vix >= 32:
                fear_level = f"市場波動劇烈（高於常態 24 約 +{tw_est_vix - 24:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，建議嚴控槓桿與部位。"
            elif tw_est_vix >= 24:
                fear_level = f"市場波動偏高（高於常態 24 約 +{tw_est_vix - 24:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，留意盤中震盪與支撐。"
            elif tw_est_vix >= 16:
                fear_level = "市場波動正常（介於 16～24 區間）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，可依既有策略分批操作。"
            else:
                fear_level = f"市場波動溫和（低於 16 約 {16 - tw_est_vix:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，留意低波動後的變盤時點。"
        hdr_title = "📊 台股市場波動與情緒參考\n"
    else:
        if vix_val is None:
            fear_level = "暫無資料（參考區間 14～20）"
            fear_pct_str = "--"
            scale_line = "VIX 參考：<14 低波動｜14～20 常態｜20～28 升溫｜>28 恐慌"
            action_line = "暫無即時數據，建議觀察美股指數與公債殖利率變化。"
        else:
            fear_score = int(max(5, min(99, round((vix_val - 10.0) / 25.0 * 100.0))))
            vix_chg_str = fmt_pct_str(vix_pct) if vix_pct is not None else "0.00%"
            exp_30d_pct = vix_val / math.sqrt(12.0)
            exp_1d_pct = vix_val / math.sqrt(252.0)
            fear_pct_str = f"市場恐慌強度 {fear_score}%（CBOE VIX {vix_val:.2f}，漲跌 {vix_chg_str}）"
            scale_line = f"VIX 參考：<14 低波動｜14～20 常態｜20～28 升溫｜>28 恐慌（目前 {vix_val:.2f}）"
            if vix_val >= 28:
                fear_level = f"恐慌情緒升溫（高於 20 約 +{vix_val - 20:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，注意風險控管。"
            elif vix_val >= 20:
                fear_level = f"波動度偏高（高於 20 約 +{vix_val - 20:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，留意震盪加劇。"
            elif vix_val >= 14:
                fear_level = "波動度常態（介於 14～20 區間）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，維持紀律配置。"
            else:
                fear_level = f"市場氣氛平穩（低於 14 約 {14 - vix_val:.2f} 點）"
                action_line = f"隱含日波動約 ±{exp_1d_pct:.2f}%、30日約 ±{exp_30d_pct:.1f}%，留意突發消息波動。"
        hdr_title = "📊 全球市場恐慌與波動指標（CBOE VIX）\n"

    tnx_str = f"{tnx_val:.2f}%（日變動 {fmt_pct_str(tnx_pct)}）" if (tnx_val is not None and tnx_pct is not None) else "暫無資料"
    dxy_str = f"{dxy_val:.2f}（日變動 {fmt_pct_str(dxy_pct)}）" if (dxy_val is not None and dxy_pct is not None) else "暫無資料"
    sp_str = f"{gspc_val:,.0f} 點（日變動 {fmt_pct_str(gspc_pct)}）" if (gspc_val is not None and gspc_pct is not None) else "暫無資料"
    tw_str = f"{twii_val:,.0f} 點（日變動 {fmt_pct_str(twii_pct)}）" if (twii_val is not None and twii_pct is not None) else "暫無資料"
    twd_str = f"{twd_val:.2f} 元（日變動 {fmt_pct_str(twd_pct)}）" if (twd_val is not None and twd_pct is not None) else "暫無資料"
    gold_str = f"${gold_val:,.1f}（日變動 {fmt_pct_str(gold_pct)}）" if (gold_val is not None and gold_pct is not None) else "暫無資料"
    oil_str = f"${oil_val:,.2f}（日變動 {fmt_pct_str(oil_pct)}）" if (oil_val is not None and oil_pct is not None) else "暫無資料"

    res_segs = [
        (hdr_title, "sec_hdr"),
        ("• 恐慌指數強度：", "bold_label"),
        (f"{fear_pct_str}\n", "highlight"),
        ("• 目前狀態判讀：", "bold_label"),
        (f"{fear_level}\n", "body"),
        ("• 參考量尺：", "bold_label"),
        (f"{scale_line}\n", "sub_note"),
        ("• 波動與策略提醒：", "bold_label"),
        (f"{action_line}\n\n", "body"),
        ("🌐 跨市場總經數據總覽（利率／匯率／商品／指數）\n", "sec_hdr"),
        ("• 10年期公債殖利率（參考 4.50%）：", "bold_label"),
        (f"{tnx_str}\n", "up" if (tnx_pct is not None and tnx_pct >= 0) else "down"),
        ("• 美元指數 DXY（參考 105.0）：", "bold_label"),
        (f"{dxy_str}\n", "up" if (dxy_pct is not None and dxy_pct >= 0) else "down"),
        ("• 美元 / 台幣匯率：", "bold_label"),
        (f"{twd_str}\n", "up" if (twd_pct is not None and twd_pct >= 0) else "down"),
        ("• 黃金 / WTI 原油：", "bold_label"),
        (f"金 {gold_str} ／ 油 {oil_str}\n", "body"),
        ("• 標普 500 指數：", "bold_label"),
        (f"{sp_str}\n", "up" if (gspc_pct is not None and gspc_pct >= 0) else "down"),
    ]
    if market_type == "TW":
        res_segs.extend([
            ("• 台股加權指數：", "bold_label"),
            (f"{tw_str}\n\n", "up" if (twii_pct is not None and twii_pct >= 0) else "down"),
        ])
    else:
        res_segs.append(("\n", "body"))
    return res_segs

def build_board_segments(tab_idx, items, cache, crypto_diff_info):
    board_names = [
        "自選清單綜合觀察",
        "總經利率、匯率與原物料觀察",
        "加密貨幣 Top 100 觀察",
        "全球市場指數 觀察",
        "美股科技 / AI 觀察",
        "台股大盤 / ETF / 個股 觀察"
    ]
    board_kws = [
        "US Taiwan stocks crypto market outlook today",
        "Treasury yield dollar gold oil inflation Federal Reserve",
        "Bitcoin Ethereum crypto market today",
        "S&P 500 Nasdaq Federal Reserve market outlook",
        "US tech AI stocks NVIDIA Microsoft market outlook",
        "Taiwan stock market TSMC market outlook"
    ]
    safe_idx = tab_idx if 0 <= tab_idx < len(board_names) else 0
    b_name = board_names[safe_idx]
    headlines = fetch_headlines(board_kws[safe_idx], count=4, lang="en")

    up_cnt, dn_cnt, pcts = 0, 0, []
    for it in items[:50]:
        q = cache.get(it["symbol"])
        if q and q.get("ok"):
            p = q["pct"]
            pcts.append(p)
            if p >= 0:
                up_cnt += 1
            else:
                dn_cnt += 1
    avg_pct = (sum(pcts) / len(pcts)) if pcts else 0.0
    total_tracked = up_cnt + dn_cnt
    bull_now = int((up_cnt / total_tracked * 100)) if total_tracked > 0 else 50

    if safe_idx == 1:
        tnx_p = (cache.get("^TNX") or {}).get("pct", 0.0)
        dxy_p = (cache.get("DX-Y.NYB") or {}).get("pct", 0.0)
        if tnx_p > 0.8 or dxy_p > 0.4:
            mood = "美債殖利率與美元偏強，留意高估值成長股與匯率波動。"
        elif tnx_p < -0.8 and dxy_p < -0.2:
            mood = "殖利率與美元走弱，有利風險資產與黃金表現。"
        else:
            mood = "總經利率與匯率處於震盪整理，觀察後續經濟數據與政策動向。"
        v_1m = "短線留意通膨與利率預期變化，殖利率高檔時估值彈性受限。"
        v_6m = "中期觀察經濟成長韌性與資金在各類資產間的輪動節奏。"
        v_1y = "長期仍以企業獲利、生產力提升與實質利率路徑為核心。"
    elif avg_pct > 0.6:
        mood = "追蹤標的普遍偏強，市場風險偏好較高。"
        v_1m = "短線動能偏多，留意漲多後的技術面震盪與獲利了結賣壓。"
        v_6m = "中期趨勢偏正向，建議搭配分批布局與風險停利機制。"
        v_1y = "長期以基本面與產業趨勢為依歸，避免單一重押。"
    elif avg_pct < -0.6:
        mood = "追蹤標的普遍承壓，市場氣氛偏向保守防禦。"
        v_1m = "短線回檔壓力較大，觀察關鍵支撐區是否止穩。"
        v_6m = "中期等待基本面與資金面重新確認方向，控管部位風險。"
        v_1y = "長期視角下可分批檢視體質穩健標的，但避免過度槓桿。"
    else:
        mood = "市場多空拉鋸、橫盤震盪，等待新的催化劑明朗。"
        v_1m = "短線以區間震盪看待，留意消息面造成的急漲急跌。"
        v_6m = "中期觀察利率、財報與流動性變化對趨勢的引導。"
        v_1y = "長期持續追蹤核心資產表現與資產配置比重。"

    segs = [
        (f"📌 即時市場與總經摘要｜{b_name}\n\n", "sec_hdr"),
        ("• 追蹤標的漲跌統計：", "bold_label"),
        (f"上漲 {up_cnt} 檔 ／ 下跌 {dn_cnt} 檔，平均漲跌 ", "body"),
        (fmt_pct_str(avg_pct), "up" if avg_pct >= 0 else "down"),
        (f"（上漲占比 {bull_now}%）\n", "body"),
        ("• 盤面氣氛判讀：", "bold_label"),
        (f"{mood}\n\n", "highlight"),
    ]

    m_type_tab = "CRYPTO" if safe_idx == 2 else ("TW" if safe_idx == 5 else "US")
    segs.extend(build_fear_and_wallstreet_block(cache, m_type_tab))

    if safe_idx == 2:
        added, removed, p_date = crypto_diff_info
        add_s = "、".join(added) if added else "今日無新增進榜幣種"
        rem_s = "、".join(removed) if removed else "今日無退出前 100 幣種"
        segs.extend([
            ("🪙 加密貨幣 Top 100 每日榜單變動\n", "sec_hdr"),
            (f"• 上次比對基準：{p_date or '今日首次建立基準'}\n", "sub_note"),
            ("• 新進前 100：", "up"),
            (f"{add_s}\n", "body"),
            ("• 退出前 100：", "down"),
            (f"{rem_s}\n\n", "body"),
        ])

    segs.extend([
        ("🧭 1 個月 / 6 個月 / 1 年 觀察重點\n", "sec_hdr"),
        ("• 1 個月觀察：", "bold_label"),
        (f"{v_1m}\n", "body"),
        ("• 6 個月觀察：", "bold_label"),
        (f"{v_6m}\n", "body"),
        ("• 1 年觀察：", "bold_label"),
        (f"{v_1y}\n", "body"),
        ("• 近期頭條摘要：", "bold_label"),
    ])
    if headlines:
        h0 = headlines[0]
        segs.extend([
            ("市場持續關注總經政策、利率與企業財報表現：", "body"),
            (f"\n  中文標題：{h0['zh']}", "zh_txt"),
            (f"\n  英文原文：{h0['en']}\n\n", "en_txt"),
        ])
    else:
        segs.append(("目前暫無最新頭條，稍後將自動更新。\n\n", "body"))

    segs.append(("📰 相關市場新聞（中文／英文）\n", "sec_hdr"))
    if headlines:
        for h in headlines:
            segs.append((f"• {h['zh']}\n", "zh_txt"))
            segs.append((f"   原文：{h['en']}\n", "en_txt"))
    else:
        segs.append(("• 暫無新聞資料，請稍後再試。\n", "sub_note"))

    segs.append(("\n※ 以上資訊僅供市場觀察與資料整理參考，不構成投資建議，實際交易請自行評估風險。", "sub_note"))
    return segs

def build_item_segments(it, cache=None):
    cache = cache or {}
    sym = it["symbol"]
    label = it["label"]
    role = it.get("role", "市場標的")
    kw = it.get("kw", label)
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1y&interval=1d",
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
    )
    headlines = fetch_headlines(kw, count=4, lang="en")
    tm_price, _ = fetch_target_mean(sym)

    try:
        with urllib.request.urlopen(req, timeout=7, context=ctx) as r:
            res = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]
            cs = [float(x) for x in res["indicators"]["quote"][0]["close"] if x is not None]
            if len(cs) < 25:
                return [("目前歷史資料筆數不足，暫時無法計算完整 1 年技術統計。", "sub_note")]

            now_p = cs[-1]
            p_1m = cs[max(0, len(cs) - 22)]
            p_6m = cs[max(0, len(cs) - 126)]
            p_1y = cs[0]

            c_1m = (now_p - p_1m) / p_1m * 100.0
            c_6m = (now_p - p_6m) / p_6m * 100.0
            c_1y = (now_p - p_1y) / p_1y * 100.0

            hi_1y = max(cs)
            lo_1y = min(cs)
            pos_1y = ((now_p - lo_1y) / (hi_1y - lo_1y) * 100.0) if hi_1y > lo_1y else 50.0
            ma20 = sum(cs[-20:]) / 20.0
            ma60 = sum(cs[-min(60, len(cs)):]) / min(60, len(cs))

            pos_words = ["surge", "rally", "buy", "growth", "bull", "gain", "soar", "beat", "high", "ai", "upgrade"]
            neg_words = ["drop", "fall", "sell", "bear", "fear", "slump", "risk", "inflation", "cut", "loss", "warn"]
            pos_hits, neg_hits = 0, 0
            for h in headlines:
                hl = h["en"].lower()
                if any(w in hl for w in pos_words):
                    pos_hits += 1
                if any(w in hl for w in neg_words):
                    neg_hits += 1
            news_bias = (pos_hits - neg_hits) * 4

            bull_1m = int(max(18, min(85, 50 + c_1m * 1.6 + (4 if now_p > ma20 else -4) + news_bias)))
            bear_1m = 100 - bull_1m
            bull_6m = int(max(20, min(88, 52 + c_6m * 0.7 + (5 if now_p > ma60 else -5) + news_bias // 2)))
            bear_6m = 100 - bull_6m
            bull_1y = int(max(22, min(90, 54 + c_1y * 0.35 + (6 if tm_price and tm_price > now_p else 0))))
            bear_1y = 100 - bull_1y

            upside = ((tm_price - now_p) / now_p * 100.0) if (tm_price and tm_price > 0) else None
            prob_bonus = 7 if (upside and upside > 8) else (-7 if (upside and upside < -5) else 0)

            if now_p > ma20 and now_p > ma60 and c_6m > 0:
                prob = min(82, max(56, int(62 + min(12, c_1m) * 0.6 + prob_bonus)))
                exp_dir = f"短中期結構偏多，站穩 20 日均線（{ma20:,.2f}）之上。"
                exp_why = f"現價位於 20 日均線（{ma20:,.2f}）與 60 日均線（{ma60:,.2f}）上方，6 個月累計漲幅 {fmt_pct_str(c_6m)}，趨勢動能相對偏強。"
            elif now_p < ma20 and now_p < ma60:
                prob = min(78, max(54, int(60 + min(12, abs(c_1m)) * 0.5 - prob_bonus)))
                exp_dir = f"短線處於均線下方整理，留意 {ma20:,.2f} 附近反壓。"
                exp_why = f"現價低於 20 日均線（{ma20:,.2f}）與 60 日均線（{ma60:,.2f}），短線需留意量能變化與支撐力道。"
            else:
                prob = 58
                exp_dir = f"區間震盪整理格局，留意 {ma60:,.2f} 至 {hi_1y:,.2f} 區間。"
                exp_why = f"短長天期均線交錯，目前位於近 1 年高低區間約 {pos_1y:.0f}% 位置，等待突破方向明朗。"

            if c_6m > 8 and pos_1y >= 68:
                hist_ref = "歷史型態對照：強勢延續與高檔震盪階段"
                hist_out = "過去類似階段常伴隨較高波動，追價需留意回檔幅度與停利紀律。"
            elif c_1m < -3.0:
                hist_ref = "歷史型態對照：短線拉回修正階段"
                hist_out = "過去類似回檔階段常伴隨情緒降溫，建議等待止跌訊號與均線靠攏。"
            else:
                hist_ref = "歷史型態對照：盤整與方向選擇階段"
                hist_out = "盤整期間走勢較易受消息面影響，適合控制部位並觀察突破。"

            ws_ma = fetch_wallstreet_ma_and_periods(sym)
            ws_early = ws_ma
            period_segs = []
            if ws_early.get("ok"):
                pmap = {}
                for row_p in ws_early.get("periods", []):
                    if len(row_p) >= 4:
                        pmap[row_p[0]] = (row_p[1], row_p[2], row_p[3])
                    elif len(row_p) == 3:
                        pmap[row_p[0]] = (row_p[1], row_p[2], True)
                left_keys = ["1天", "5天", "7天", "1個月"]
                right_keys = ["半年", "本年至今", "1年", "5年"]
                period_segs.append(("📊 區間漲跌總覽（左：短中期 ／ 右：中長線）\n", "sec_hdr"))

                def _disp_w(s):
                    return sum(2 if ord(ch) > 127 else 1 for ch in s)

                def _pad_cell(s, target_w):
                    cur_w = _disp_w(s)
                    return s + (" " * max(1, target_w - cur_w))

                for lk, rk in zip(left_keys, right_keys):
                    ld, lr, lok = pmap.get(lk, (0.0, 0.0, True))
                    rd, rr, rok = pmap.get(rk, (0.0, 0.0, True))
                    if lok:
                        lsgn = "+" if ld >= 0 else ""
                        lnum = f"{lsgn}{ld:,.2f}" if abs(ld) >= 1 else f"{lsgn}{ld:,.4f}"
                        lraw = f"• {lk}: {lnum} ({fmt_pct_str(lr)})"
                        ltag = "up" if ld >= 0 else "down"
                    else:
                        lraw = f"• {lk}: 資料不足"
                        ltag = "sub_note"

                    if rk == "5年" and (not rok or (rd == 0 and rr == 0)):
                        try:
                            ctx5 = ssl._create_unverified_context()
                            h5 = {"User-Agent": "Mozilla/5.0"}
                            u5 = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=5y&interval=1mo"
                            with urllib.request.urlopen(urllib.request.Request(u5, headers=h5), timeout=6, context=ctx5) as r5:
                                j5 = json.loads(r5.read().decode("utf-8"))["chart"]["result"][0]
                                c5 = [float(x) for x in (j5["indicators"]["quote"][0].get("close") or []) if x is not None and float(x) > 0]
                                if len(c5) >= 12:
                                    base5 = c5[0]
                                    rd = now_p - base5
                                    rr = (rd / base5) * 100.0
                                    rok = True
                        except Exception:
                            pass

                    if rok and (rk != "5年" or rd != 0 or rr != 0):
                        rsgn = "+" if rd >= 0 else ""
                        rnum = f"{rsgn}{rd:,.2f}" if abs(rd) >= 1 else f"{rsgn}{rd:,.4f}"
                        rraw = f"• {rk}: {rnum} ({fmt_pct_str(rr)})"
                        rtag = "up" if rd >= 0 else "down"
                    else:
                        rraw = f"• {rk}: 無5年資料"
                        rtag = "sub_note"

                    period_segs.append((_pad_cell(lraw, 34), "mono_" + ltag if ltag in ("up", "down") else "mono_sub"))
                    period_segs.append((rraw + "\n", "mono_" + rtag if rtag in ("up", "down") else "mono_sub"))
                period_segs.append(("\n", "body"))

            segs = [
                (f"📈 {label}｜技術與市場觀察\n\n", "sec_hdr"),
            ] + period_segs + [
                ("• 趨勢判讀：", "bold_label"),
                (f"{exp_dir}\n", "highlight"),
                ("• 統計參考權重：", "bold_label"),
                (f"偏多訊號參考 {prob}% ／ 反向或震盪參考 {100 - prob}%\n", "bold_label"),
                ("• 觀察依據：", "bold_label"),
                (f"{exp_why}", "body"),
            ]
            if upside is not None:
                segs.append((" 分析師目標均價 ", "body"))
                segs.append((f"{tm_price:,.2f}", "body"))
                segs.append(("（潛在空間 ", "body"))
                segs.append((fmt_pct_str(upside), "up" if upside >= 0 else "down"))
                segs.append(("）", "body"))
            segs.append(("\n\n", "body"))

            cat_s = it.get("cat", "")
            m_type_it = "CRYPTO" if cat_s == "加密貨幣" else ("TW" if cat_s.startswith("台股") else "US")
            segs.extend(build_fear_and_wallstreet_block(cache, m_type_it))

            if ws_ma.get("ok"):
                m20, m50, m100, m200 = ws_ma["ma20"], ws_ma["ma50"], ws_ma["ma100"], ws_ma["ma200"]
                ma_rows = [
                    ("20日均線（月線・短線動能）", m20),
                    ("50日均線（季線・機構生命線）", m50),
                    ("100日均線（半年線・中期緩衝）", m100),
                    ("200日均線（年線・牛熊分界）", m200),
                ]
                above_cnt = sum(1 for _, mv in ma_rows if now_p >= mv)
                bias20 = (now_p - m20) / m20 * 100.0 if m20 else 0.0
                bias200 = (now_p - m200) / m200 * 100.0 if m200 else 0.0
                mv_pct = ws_ma["move_10d_pct"]

                if above_cnt == 4 and m20 > m50 > m100 > m200:
                    align_title = "標準多頭排列（4/4 均線全數站上，買盤結構最強）"
                    if bias20 > 7.5:
                        dn_pct = min(round(bias20 * 0.75 + mv_pct * 0.35, 1), 15.0)
                        up_pct = round(mv_pct * 0.85, 1)
                        ai_verdict = f"趨勢極強但短線正乖離偏大（高於月線 +{bias20:.1f}%），華爾街交易室通常防範獲利了結回測。"
                        range_msg = f"預估接下來 1～2 週潛在回檔修正幅度約 -{dn_pct:.1f}%（回測 20MA {m20:,.2f} 附近），若守穩仍有 +{up_pct:.1f}% 續攻空間。"
                    else:
                        dn_pct = round(max(1.8, min(mv_pct * 0.65, abs(bias20) + 2.2)), 1)
                        up_pct = round(mv_pct * 1.15, 1)
                        ai_verdict = "均線呈多頭扇形發散且乖離健康，機構資金持續偏多主導。"
                        range_msg = f"預估接下來短線下檔最大回測風險約 -{dn_pct:.1f}%（支撐看 {m20:,.2f}），上檔順勢延伸目標約 +{up_pct:.1f}%。"
                elif above_cnt >= 2:
                    align_title = f"高檔震盪／多空拉鋸（站上 {above_cnt}/4 條核心均線）"
                    sup_lv = m50 if now_p >= m50 else (m100 if now_p >= m100 else m200)
                    raw_drop = max(2.0, abs((now_p - sup_lv) / now_p * 100.0))
                    dn_pct = round(min(14.0, max(raw_drop, mv_pct * 0.8)), 1)
                    up_pct = round(mv_pct * 0.85, 1)
                    ai_verdict = "短線失去部分均線保護，華爾街演算法通常會測試下一道機構均線支撐。"
                    range_msg = f"若無法快速站回 20MA（{m20:,.2f}），預估接下來可能下探回測約 -{dn_pct:.1f}%（測試支撐 {sup_lv:,.2f}）；站穩則反彈約 +{up_pct:.1f}%。"
                else:
                    align_title = f"空頭壓制警戒（僅站上 {above_cnt}/4 條均線，上方層層反壓）"
                    dn_pct = round(min(18.0, mv_pct * 1.25), 1)
                    up_pct = round(mv_pct * 0.7, 1)
                    ai_verdict = "價格落於主要機構均線下方，反彈易遇解套賣壓，屬於防禦控管階段。"
                    range_msg = f"在未重新收復 50MA（{m50:,.2f}）前，預估接下來仍有 -{dn_pct:.1f}% 潛在下探測試風險；若出現止跌反彈，上方初步壓力約 +{up_pct:.1f}%（看 {m20:,.2f}）。"

                segs.extend([
                    ("🏛️ 華爾街機構 4 大核心均線儀表板\n", "sec_hdr"),
                ])
                for m_name, m_val in ma_rows:
                    b_pct = (now_p - m_val) / m_val * 100.0 if m_val else 0.0
                    st_tag = "up" if now_p >= m_val else "down"
                    st_word = "站上支撐" if now_p >= m_val else "跌破反壓"
                    segs.extend([
                        (f"• {m_name}：", "bold_label"),
                        (f"{m_val:,.2f}  ", "body"),
                        (f"({st_word} {fmt_pct_str(b_pct)})\n", st_tag),
                    ])
                segs.extend([
                    ("• 均線交叉訊號：", "bold_label"),
                    (f"{ws_ma['cross_note']}\n\n", "body"),
                    ("🤖 AI × 華爾街專家均線統整與接下來漲跌幅預估\n", "sec_hdr"),
                    ("• 均線結構定調：", "bold_label"),
                    (f"{align_title}\n", "highlight"),
                    ("• 專家深度判讀：", "bold_label"),
                    (f"{ai_verdict}\n", "body"),
                    ("• 接下來漲跌幅預估：", "bold_label"),
                    (f"{range_msg}\n\n", "down" if above_cnt <= 2 else "up"),
                ])

            segs.extend([
                ("📐 多空強弱參考比例\n", "sec_hdr"),
                ("• 1 個月參考：", "bold_label"),
                (f"偏多 {bull_1m}%", "up"),
                (" / ", "body"),
                (f"偏空 {bear_1m}%\n", "down"),
                ("• 6 個月參考：", "bold_label"),
                (f"偏多 {bull_6m}%", "up"),
                (" / ", "body"),
                (f"偏空 {bear_6m}%\n", "down"),
                ("• 1 年參考：", "bold_label"),
                (f"偏多 {bull_1y}%", "up"),
                (" / ", "body"),
                (f"偏空 {bear_1y}%\n\n", "down"),
            ])

            segs.extend([
                ("📊 區間報酬與均線數據\n", "sec_hdr"),
                ("• 最新收盤／現價：", "bold_label"),
                (f"{now_p:,.2f}（MA20 {ma20:,.2f} / MA60 {ma60:,.2f}）\n", "body"),
                ("• 近 1 個月：", "bold_label"),
                (fmt_pct_str(c_1m), "up" if c_1m >= 0 else "down"),
                ("   ", "body"),
                ("• 近 6 個月：", "bold_label"),
                (fmt_pct_str(c_6m), "up" if c_6m >= 0 else "down"),
                ("   ", "body"),
                ("• 近 1 年：", "bold_label"),
                (fmt_pct_str(c_1y), "up" if c_1y >= 0 else "down"),
                (f"\n• 近 1 年高低區間：{lo_1y:,.2f} ～ {hi_1y:,.2f}（目前約 {pos_1y:.0f}% 位置）\n\n", "body"),
            ])

            segs.extend([
                ("🗞️ 標的說明與相關新聞（中文／英文）\n", "sec_hdr"),
                ("• 標的定位：", "bold_label"),
                (f"{role}\n", "body"),
            ])
            if headlines:
                for h in headlines:
                    segs.append((f"• {h['zh']}\n", "zh_txt"))
                    segs.append((f"   原文：{h['en']}\n", "en_txt"))
            else:
                segs.append(("• 目前無相關新聞標題，可參考價格與均線變化。\n", "sub_note"))

            segs.extend([
                ("\n📚 歷史對照說明\n", "sec_hdr"),
                (f"• {hist_ref}\n", "bold_label"),
                (f"• {hist_out}\n\n", "body"),
                ("※ 以上數據與文字皆為自動化統計整理，僅供參考，不構成投資建議。", "sub_note"),
            ])
            return segs
    except Exception:
        return [("目前暫時無法取得該標的歷史走勢資料，請稍後再試。", "sub_note")]

def rrect(cv, x1, y1, x2, y2, r, **kw):
    r = max(1, min(r, abs(x2 - x1) / 2, abs(y2 - y1) / 2))
    pts = [
        x1+r, y1, x2-r, y1, x2, y1, x2, y1+r,
        x2, y2-r, x2, y2, x2-r, y2, x1+r, y2,
        x1, y2, x1, y2-r, x1, y1+r, x1, y1
    ]
    return cv.create_polygon(pts, smooth=True, **kw)

class MonitorV18:
    def __init__(self):
        ensure_ghost_assets()
        (
            self.theme_name,
            self.font_size,
            self.watchlist,
            self.tab_order,
            self.hidden_tabs,
            self.custom_items,
            self.detail_scale,
        ) = load_cfg()
        self.tab = self.tab_order[0] if self.tab_order else 0
        self.tab_scroll = 0
        self.page = 0
        self.per = 5
        self.cache = {}
        self.coin_tk_imgs = {}
        self.coin_img_refs = []
        self.coin_fetching = set()
        self.crypto_top100 = list(CP_FALLBACK)
        self.crypto_diff = ([], [], "")
        self.us_sorted = list(STK)
        self.tw_list = [TW_INDEX] + list(TW_ETFS) + list(TW_STOCKS)
        self.econ_news = []
        self.news_loading = False
        self.online_search_results = []
        self.online_searching = False
        self.last_online_query = ""
        self.search_timer = None
        self.cat_mgr_win = None
        self.rf = True
        self.is_open = False
        self.pop = None
        self.pop_txt = None
        self.press_info = None
        self.chart_collapsed = False

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-alpha", 0.97)
        if os.path.exists(GHOST_ICO):
            try:
                self.root.iconbitmap(GHOST_ICO)
            except Exception:
                pass

        self.full_w, self.full_h = 448, 736
        wl, wt, wr, wb = get_work_area(self.root)
        self.px = max(wl + 12, wr - self.full_w - 18)
        self.py = max(wt + 12, wb - self.full_h - 14)
        self.root.geometry(f"{self.full_w}x{self.full_h}+{self.px}+{self.py}")

        dock_sz = 128
        dx = max(wl + 8, wr - dock_sz - 12)
        dy = max(wt + 8, wb - dock_sz - 2)
        self.dock = tk.Toplevel(self.root)
        self.dock.overrideredirect(True)
        trans_key = "#010203"
        self.dock.configure(bg=trans_key)
        try:
            self.dock.wm_attributes("-transparentcolor", trans_key)
        except Exception:
            pass
        self.dock.geometry(f"{dock_sz}x{dock_sz}+{dx}+{dy}")

        self.dock_cv = tk.Canvas(self.dock, width=dock_sz, height=dock_sz, bg=trans_key, highlightthickness=0, bd=0, cursor="hand2")
        self.dock_cv.pack(fill="both", expand=True)
        self.dock_cv.bind("<Button-1>", lambda e: self.toggle_window())

        self.ghost_photo = None
        if os.path.exists(GHOST_PNG):
            try:
                self.ghost_photo = tk.PhotoImage(file=GHOST_PNG)
            except Exception:
                self.ghost_photo = None

        self.build_ui()
        self.apply_theme()

        self.root.withdraw()
        self.keep_dock_at_bottom()
        self.register_hotkey_watcher()

        threading.Thread(target=self.init_async_feeds, daemon=True).start()
        threading.Thread(target=self.loop, daemon=True).start()
        threading.Thread(target=self.outside_click_watcher, daemon=True).start()

    @property
    def t(self):
        return THEMES[self.theme_name]

    def persist_all_cfg(self):
        save_cfg(
            self.theme_name,
            self.font_size,
            self.watchlist,
            self.tab_order,
            self.hidden_tabs,
            self.custom_items,
            self.detail_scale,
        )

    def _find_item_meta(self, sym):
        if sym in self.custom_items:
            return dict(self.custom_items[sym])
        for it in self.get_all_pool():
            if it["symbol"] == sym:
                return dict(it)
        for it in self.online_search_results:
            if it["symbol"] == sym:
                return dict(it)
        _, meta = _infer_target_tab_and_meta(sym, sym)
        return meta

    def toggle_star(self, sym):
        if not sym or sym in ("__BOARD_SUMMARY__", "__TODAY_HIGHLIGHTS__"):
            return
        if sym in self.watchlist:
            self.watchlist.remove(sym)
        else:
            self.watchlist.insert(0, sym)
            if sym not in {x["symbol"] for x in self.get_all_pool()}:
                meta = self._find_item_meta(sym)
                meta["in_cat"] = False
                self.custom_items[sym] = meta
        self.persist_all_cfg()
        self.draw_cards()
        self.draw_pager()

    def toggle_category_item(self, item_obj):
        sym = item_obj.get("symbol")
        if not sym or sym in ("__BOARD_SUMMARY__", "__TODAY_HIGHLIGHTS__"):
            return
        builtin_syms = {
            x["symbol"] for x in (MACRO_LIST + self.crypto_top100 + IDX + STK + [TW_INDEX] + TW_ETFS + TW_STOCKS)
        }
        if sym in builtin_syms:
            if sym not in self.watchlist:
                self.watchlist.insert(0, sym)
                self.persist_all_cfg()
            return

        existing = self.custom_items.get(sym)
        if existing and existing.get("in_cat", True):
            if sym in self.watchlist:
                existing["in_cat"] = False
                self.custom_items[sym] = existing
            else:
                self.custom_items.pop(sym, None)
        else:
            meta = dict(item_obj)
            if "target_tab" not in meta:
                _, inferred = _infer_target_tab_and_meta(sym, meta.get("label", sym))
                meta.update(inferred)
            meta["in_cat"] = True
            self.custom_items[sym] = meta
        self.persist_all_cfg()
        self.draw_cards()
        self.draw_pager()

    def register_hotkey_watcher(self):
        def _hk():
            try:
                user32 = ctypes.windll.user32
                while self.rf:
                    ctrl = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
                    shift = bool(user32.GetAsyncKeyState(0x10) & 0x8000)
                    m_key = bool(user32.GetAsyncKeyState(0x4D) & 0x8000)
                    if ctrl and shift and m_key:
                        self.root.after(0, self.toggle_window)
                        time.sleep(0.35)
                    time.sleep(0.06)
            except Exception:
                pass
        threading.Thread(target=_hk, daemon=True).start()

    def draw_dock_badge(self):
        cv = self.dock_cv
        cv.delete("all")
        if self.ghost_photo:
            cv.create_image(64, 64, image=self.ghost_photo)
        else:
            cv.create_oval(10, 10, 118, 118, fill="#FFFFFF", outline="#1E2229", width=3)

    def keep_dock_at_bottom(self):
        if not self.rf:
            return
        try:
            if not self.is_open:
                self.dock.lower()
        except Exception:
            pass
        self.root.after(1200, self.keep_dock_at_bottom)

    def toggle_window(self):
        if self.is_open:
            self.collapse_to_bottom()
        else:
            self.expand_topmost()

    def expand_topmost(self):
        self.is_open = True
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()
        if self.pop and self.pop.winfo_exists():
            self.pop.attributes("-topmost", True)
            self.pop.lift()
        self.draw_tabs()
        self.draw_cards()
        self.draw_pager()

    def collapse_to_bottom(self):
        if not self.is_open:
            return
        self.is_open = False
        if self.pop and self.pop.winfo_exists():
            self.pop.destroy()
        self.root.attributes("-topmost", False)
        self.root.withdraw()
        try:
            self.dock.lower()
        except Exception:
            pass

    def quit_app(self):
        self.rf = False
        try:
            if self.pop and self.pop.winfo_exists():
                self.pop.destroy()
        except Exception:
            pass
        try:
            if self.cat_mgr_win and self.cat_mgr_win.winfo_exists():
                self.cat_mgr_win.destroy()
        except Exception:
            pass
        try:
            self.dock.destroy()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def outside_click_watcher(self):
        try:
            user32 = ctypes.windll.user32
        except Exception:
            return
        prev_down = False
        while self.rf:
            try:
                down = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
                if down and not prev_down and self.is_open:
                    mx, my = self.root.winfo_pointerx(), self.root.winfo_pointery()
                    in_main = (self.px <= mx <= self.px + self.full_w) and (self.py <= my <= self.py + self.full_h)
                    in_pop = False
                    if self.pop and self.pop.winfo_exists():
                        px1, py1 = self.pop.winfo_x(), self.pop.winfo_y()
                        px2, py2 = px1 + self.pop.winfo_width(), py1 + self.pop.winfo_height()
                        in_pop = (px1 <= mx <= px2) and (py1 <= my <= py2)
                    in_mgr = False
                    if self.cat_mgr_win and self.cat_mgr_win.winfo_exists():
                        mx1, my1 = self.cat_mgr_win.winfo_x(), self.cat_mgr_win.winfo_y()
                        mx2, my2 = mx1 + self.cat_mgr_win.winfo_width(), my1 + self.cat_mgr_win.winfo_height()
                        in_mgr = (mx1 <= mx <= mx2) and (my1 <= my <= my2)
                    if not in_main and not in_pop and not in_mgr:
                        self.root.after(0, self.collapse_to_bottom)
                prev_down = down
            except Exception:
                pass
            time.sleep(0.05)

    def init_async_feeds(self):
        items, added, removed, p_date = fetch_crypto_top100_daily()
        self.crypto_top100 = items
        self.crypto_diff = (added, removed, p_date)
        for it in items:
            if it.get("init_price", 0) > 0 and it["symbol"] not in self.cache:
                self.cache[it["symbol"]] = {
                    "ok": True,
                    "price": it["init_price"],
                    "pct": it["init_pct"],
                    "cur": "USD",
                    "sc": it["init_sc"]
                }

        for it in items[:25]:
            self.ensure_coin_photo(it)

        self.root.after(0, self.draw_cards)
        self.root.after(0, self.draw_pager)

        self.news_loading = True
        self.econ_news = fetch_top50_economic_headlines()
        self.news_loading = False
        if self.tab == 6:
            self.root.after(0, self.draw_cards)
            self.root.after(0, self.draw_pager)

    def ensure_coin_photo(self, it):
        tkr = (it.get("ticker") or it.get("symbol", "").replace("-USD", "")).upper()
        if tkr in self.coin_tk_imgs:
            return self.coin_tk_imgs[tkr]

        img_url = it.get("image", "")
        safe_name = "".join(ch for ch in tkr.lower() if ch.isalnum()) or "coin"
        png_path = os.path.join(ICON_DIR, f"{safe_name}.png")

        if os.path.exists(png_path) and os.path.getsize(png_path) > 120:
            try:
                with open(png_path, "rb") as f:
                    b64 = base64.b64encode(f.read())
                img = tk.PhotoImage(data=b64)
                if img.width() > 42:
                    factor = max(2, round(img.width() / 32))
                    img = img.subsample(factor, factor)
                self.coin_tk_imgs[tkr] = img
                self.coin_img_refs.append(img)
                return img
            except Exception:
                pass

        if img_url and tkr not in self.coin_fetching:
            self.coin_fetching.add(tkr)

            def _bg_dl():
                try:
                    raw = download_real_coin_png(tkr, img_url)
                    if raw:
                        def _apply_img():
                            try:
                                b64 = base64.b64encode(raw)
                                im = tk.PhotoImage(data=b64)
                                if im.width() > 42:
                                    fac = max(2, round(im.width() / 32))
                                    im = im.subsample(fac, fac)
                                self.coin_tk_imgs[tkr] = im
                                self.coin_img_refs.append(im)
                                if self.tab in (0, 2) and self.is_open:
                                    self.draw_cards()
                            except Exception:
                                pass
                        self.root.after(0, _apply_img)
                finally:
                    self.coin_fetching.discard(tkr)

            threading.Thread(target=_bg_dl, daemon=True).start()

        return None


    def refresh_autostart_btn(self):
        if not hasattr(self, "autostart_btn") or not self.autostart_btn.winfo_exists():
            return
        th = self.t
        enabled = is_autostart_enabled()
        if enabled:
            self.autostart_btn.config(
                text="自啟:開",
                bg=th["summary_card"],
                fg=th["green"],
                activebackground=th["border"]
            )
        else:
            self.autostart_btn.config(
                text="自啟:關",
                bg=th["pill"],
                fg=th["sub"],
                activebackground=th["border"]
            )

    def toggle_autostart(self):
        next_state = not is_autostart_enabled()
        ok, msg = set_autostart_enabled(next_state)
        self.refresh_autostart_btn()
        if hasattr(self, "st") and self.st.winfo_exists():
            self.st.config(text=f"{msg} · 點擊「自啟」按鈕可隨時切換")
    def switch_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.persist_all_cfg()
        if self.pop and self.pop.winfo_exists():
            self.pop.destroy()
        self.apply_theme()

    def open_today_highlights(self):
        news_pool = list(self.econ_news) if isinstance(self.econ_news, list) and self.econ_news else []
        if not news_pool:
            for it in self.get_current_items():
                if isinstance(it, dict) and it.get("label") and not it.get("is_summary") and not it.get("is_highlights_card"):
                    news_pool.append({"zh": it["label"], "en": it.get("symbol", "")})
        open_today_highlights_window(self.root, news_pool)

    def build_ui(self):
        self.top_bar = tk.Frame(self.root, padx=16, pady=12)
        self.top_bar.pack(fill="x")

        self.title_lbl = tk.Label(self.top_bar, text="市場即時監控面板", font=("Microsoft JhengHei UI", 16, "bold"))
        self.title_lbl.pack(side="left")

        self.exit_btn = tk.Button(
            self.top_bar, text="✕", font=("Microsoft JhengHei UI", 10, "bold"),
            bd=0, padx=8, pady=4, cursor="hand2", command=self.quit_app
        )
        self.exit_btn.pack(side="right", padx=(6, 0))

        self.close_btn = tk.Button(
            self.top_bar, text="-", font=("Microsoft JhengHei UI", 11, "bold"),
            bd=0, padx=9, pady=4, cursor="hand2", command=self.collapse_to_bottom
        )
        self.close_btn.pack(side="right", padx=(6, 0))


        self.cat_btn = tk.Button(
            self.top_bar, text="☰", font=("Microsoft JhengHei UI", 10, "bold"),
            bd=0, padx=8, pady=4, cursor="hand2", command=self.open_category_manager
        )
        self.cat_btn.pack(side="right", padx=(0, 6))

        self.highlights_btn = tk.Button(
            self.top_bar, text="🔥", font=("Segoe UI Emoji", 10),
            bd=0, padx=8, pady=4, cursor="hand2", command=self.open_today_highlights
        )
        self.highlights_btn.pack(side="right", padx=(0, 6))

        self.autostart_btn = tk.Button(
            self.top_bar, text="自啟", font=("Microsoft JhengHei UI", 8, "bold"),
            bd=0, padx=7, pady=4, cursor="hand2", command=self.toggle_autostart
        )
        self.autostart_btn.pack(side="right", padx=(0, 6))

        self.sb = tk.Frame(self.root, padx=16)
        self.sb.pack(fill="x")
        self.st = tk.Label(self.sb, text="狀態初始化中 · 點擊右下角小精靈開關視窗 · Ctrl+Shift+M 快捷鍵", font=("Microsoft JhengHei UI", 9))
        self.st.pack(side="left")

        self.seg_cv = tk.Canvas(self.root, height=42, highlightthickness=0, bd=0, cursor="hand2")
        self.seg_cv.pack(fill="x", padx=16, pady=(8, 6))
        self.seg_cv.bind("<MouseWheel>", self.on_tab_wheel)

        self.search_wrap = tk.Frame(self.root, padx=10, pady=5)
        self.search_wrap.pack(fill="x", padx=16, pady=(0, 6))

        self.search_icon = tk.Label(self.search_wrap, text="🔍", font=("Segoe UI Emoji", 9))
        self.search_icon.pack(side="left", padx=(0, 6))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self.on_search_change)
        self.search_entry = tk.Entry(
            self.search_wrap, textvariable=self.search_var,
            font=("Microsoft JhengHei UI", 10, "bold"), bd=0, highlightthickness=0
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.clear_btn = tk.Button(
            self.search_wrap, text="清除", font=("Microsoft JhengHei UI", 9, "bold"),
            bd=0, padx=6, pady=1, cursor="hand2", command=self.clear_search
        )
        self.clear_btn.pack(side="right")

        self.hint = tk.Label(self.root, text="", font=("Microsoft JhengHei UI", 9, "bold"), anchor="w", padx=16)
        self.hint.pack(fill="x", pady=(0, 6))

        self.cards_cv = tk.Canvas(self.root, highlightthickness=0, bd=0)
        self.cards_cv.pack(fill="both", expand=True, padx=16)
        self.cards_cv.bind("<ButtonPress-1>", self.on_press)
        self.cards_cv.bind("<ButtonRelease-1>", self.on_release)
        self.cards_cv.bind("<MouseWheel>", self.on_cards_wheel)

        self.pf = tk.Frame(self.root, padx=16, pady=12)
        self.pf.pack(fill="x", side="bottom")

    def on_tab_wheel(self, event):
        step = 36 if event.delta > 0 else -36
        self.tab_scroll -= step
        self.draw_tabs()
        return "break"

    def on_cards_wheel(self, event):
        if event.state & 0x0001:
            return self.on_tab_wheel(event)
        if self.pop and self.pop.winfo_exists():
            px1, py1 = self.pop.winfo_x(), self.pop.winfo_y()
            px2, py2 = px1 + self.pop.winfo_width(), py1 + self.pop.winfo_height()
            if px1 <= event.x_root <= px2 and py1 <= event.y_root <= py2:
                return
        if event.delta < 0:
            self.next_p()
        elif event.delta > 0:
            self.prev_p()
        return "break"

    def clear_search(self):
        self.search_var.set("")
        self.online_search_results = []
        self.online_searching = False
        self.last_online_query = ""

    def on_search_change(self, *args):
        self.page = 0
        q = self.search_var.get().strip()
        if self.search_timer is not None:
            try:
                self.root.after_cancel(self.search_timer)
            except Exception:
                pass
            self.search_timer = None

        if not q or self.tab == 6:
            self.online_search_results = []
            self.online_searching = False
            self.draw_cards()
            self.draw_pager()
            return

        self.online_searching = True
        self.draw_cards()
        self.draw_pager()
        self.search_timer = self.root.after(420, lambda query=q: self._start_online_search(query))

    def _start_online_search(self, query):
        if self.search_var.get().strip() != query:
            return

        def _wk():
            res = search_yahoo_online(query)
            syms = [x["symbol"] for x in res if x["symbol"] not in self.cache]
            if syms:
                self.fetch_group(syms)

            def _apply():
                if self.search_var.get().strip() == query:
                    self.online_search_results = res
                    self.online_searching = False
                    self.last_online_query = query
                    self.draw_cards()
                    self.draw_pager()

            self.root.after(0, _apply)

        threading.Thread(target=_wk, daemon=True).start()

    def apply_theme(self):
        th = self.t
        self.root.configure(bg=th["bg"], highlightbackground=th["border"], highlightthickness=1)
        self.draw_dock_badge()

        self.top_bar.configure(bg=th["bg"])
        self.title_lbl.configure(bg=th["bg"], fg=th["txt"])
        self.exit_btn.configure(bg=th["pill"], fg=th["red"], activebackground=th["border"])
        self.close_btn.configure(bg=th["pill"], fg=th["sub"], activebackground=th["border"])
        self.cat_btn.configure(bg=th["pill"], fg=th["accent"], activebackground=th["border"])
        self.highlights_btn.configure(bg=th["pill"], fg=th["purple"], activebackground=th["border"])
        self.refresh_autostart_btn()

        self.sb.configure(bg=th["bg"])
        self.st.configure(bg=th["bg"], fg=th["sub"])
        self.seg_cv.configure(bg=th["bg"])

        self.search_wrap.configure(bg=th["inp_bg"], highlightbackground=th["border"], highlightthickness=1)
        self.search_icon.configure(bg=th["inp_bg"], fg=th["sub"])
        self.search_entry.configure(bg=th["inp_bg"], fg=th["txt"], insertbackground=th["txt"])
        self.clear_btn.configure(bg=th["pill"], fg=th["sub"])

        self.hint.configure(bg=th["bg"], fg=th["accent"])
        self.cards_cv.configure(bg=th["bg"])
        self.pf.configure(bg=th["bg"])

        self.draw_tabs()
        self.draw_cards()
        self.draw_pager()


    def _fs(self, base_sz):
        try:
            sc = float(getattr(self, "ui_scale", 1.0) or 1.0)
        except Exception:
            sc = 1.0
        return max(7, int(round(base_sz * sc)))

    def draw_tabs(self):
        th = self.t
        cv = self.seg_cv
        cv.delete("all")
        w = self.full_w - 32
        h = 34
        rrect(cv, 0, 0, w, h, 17, fill=th["seg_bg"], outline="")

        cat_map = {c["id"]: c["name"] for c in ALL_CATEGORIES}
        active_ids = [cid for cid in self.tab_order if cid in cat_map]
        if not active_ids:
            active_ids = [0]
            self.tab_order = [0]
        if self.tab not in active_ids:
            self.tab = active_ids[0]

        n_tabs = len(active_ids)
        vis_tabs = min(4, max(1, n_tabs))
        tab_w = (w - 6) / vis_tabs
        total_w = n_tabs * tab_w
        max_scroll = max(0.0, total_w - (w - 6))
        self.tab_scroll = max(0.0, min(max_scroll, float(self.tab_scroll)))

        for pos_idx, cid in enumerate(active_ids):
            name = cat_map[cid]
            x1 = 3 + pos_idx * tab_w - self.tab_scroll
            x2 = x1 + tab_w
            if x2 < 0 or x1 > w:
                continue
            act = (cid == self.tab) and (not self.search_var.get().strip())
            if act:
                rrect(cv, max(3, x1 + 1), 3, min(w - 3, x2 - 1), h - 3, 14, fill=th["seg_act"], outline=th["border"])
            tid = cv.create_text(
                (x1 + x2) / 2, h / 2, text=name,
                font=("Microsoft JhengHei UI", self._fs(9), "bold" if act else "normal"),
                fill=th["accent"] if act else th["sub"]
            )
            hit = cv.create_rectangle(x1, 0, x2, h, fill="", outline="")
            cv.tag_bind(hit, "<Button-1>", lambda e, c_id=cid: self.sw_tab(c_id))
            cv.tag_bind(tid, "<Button-1>", lambda e, c_id=cid: self.sw_tab(c_id))

        bar_y = 38
        cv.create_line(12, bar_y, w - 12, bar_y, fill=th["border"], width=2)
        if max_scroll > 0:
            ratio = (w - 6) / total_w
            thumb_w = max(44.0, (w - 24) * ratio)
            pos_ratio = self.tab_scroll / max_scroll
            tx1 = 12 + pos_ratio * ((w - 24) - thumb_w)
            cv.create_line(tx1, bar_y, tx1 + thumb_w, bar_y, fill=th["accent"], width=3)

    def sw_tab(self, cid):
        self.search_var.set("")
        self.tab = cid
        self.page = 0
        w = self.full_w - 32
        n_tabs = max(1, len(self.tab_order))
        vis_tabs = min(4, n_tabs)
        tab_w = (w - 6) / vis_tabs
        total_w = n_tabs * tab_w
        max_scroll = max(0.0, total_w - (w - 6))
        pos_idx = self.tab_order.index(cid) if cid in self.tab_order else 0
        ideal = max(0.0, min(max_scroll, pos_idx * tab_w - (w - 6) * 0.35))
        self.tab_scroll = ideal

        if self.pop and self.pop.winfo_exists():
            self.pop.destroy()
        if cid == 6 and not self.econ_news and not self.news_loading:
            threading.Thread(target=self.reload_econ_news, daemon=True).start()
        self.draw_tabs()
        self.draw_cards()
        self.draw_pager()

    def open_category_manager(self):
        th = self.t
        if self.cat_mgr_win and self.cat_mgr_win.winfo_exists():
            self.cat_mgr_win.destroy()
            return
        win = tk.Toplevel(self.root)
        self.cat_mgr_win = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.98)
        win.configure(bg=th["pop_bg"], highlightbackground=th["border"], highlightthickness=1)

        mw, mh = 440, 650
        win.geometry(f"440x650+{max(12, self.px - 454)}+{max(12, self.py + 20)}")

        top = tk.Frame(win, bg=th["pop_hdr"], padx=14, pady=10)
        top.pack(fill="x")
        tk.Label(
            top, text="分頁排序與顯示管理",
            font=("Microsoft JhengHei UI", 10, "bold"), bg=th["pop_hdr"], fg=th["txt"], anchor="w"
        ).pack(side="left")
        tk.Button(
            top, text="完成", font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["accent"], fg="white", bd=0, padx=10, pady=3,
            cursor="hand2", command=win.destroy
        ).pack(side="right")

        tk.Label(
            win,
            text="按住左側 ⋮⋮ 可上下拖曳排序，或用 ↑ ↓ 微調；隱藏分頁仍可從下方重新加回。",
            font=("Microsoft JhengHei UI", 8), bg=th["pop_bg"], fg=th["sub"],
            wraplength=366, justify="left", anchor="w", padx=14, pady=8
        ).pack(fill="x")

        ctrl_card = tk.Frame(
            win, bg=th["card"], highlightbackground=th["border"],
            highlightthickness=1, padx=10, pady=8
        )
        ctrl_card.pack(fill="x", padx=14, pady=(8, 2))

        r1 = tk.Frame(ctrl_card, bg=th["card"])
        r1.pack(fill="x", pady=(0, 6))
        mode_txt = "目前：深色模式" if self.theme_name == "dark" else "目前：淺色模式"
        tk.Label(
            r1, text=mode_txt, font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["card"], fg=th["purple"], anchor="w"
        ).pack(side="left")
        tk.Button(
            r1, text="切換深色／淺色", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["summary_card"], fg=th["accent"], bd=0, padx=9, pady=3,
            cursor="hand2", command=lambda: (self.switch_theme(), win.destroy(), self.open_category_manager())
        ).pack(side="right")

        r2 = tk.Frame(ctrl_card, bg=th["card"])
        r2.pack(fill="x")
        cur_w = int(self.full_w)
        cur_h = int(self.full_h)
        tk.Label(
            r2, text=f"面板尺寸：{cur_w}×{cur_h}", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["card"], fg=th["sub"], anchor="w"
        ).pack(side="left")

        def _resize_main_panel(dw, dh, reset=False):
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            if reset:
                nw, nh = 448, 736
                self.ui_scale = 1.0
            else:
                nw = max(380, min(sw - 24, int(self.full_w + dw)))
                nh = max(500, min(sh - 56, int(self.full_h + dh)))
                self.ui_scale = round(max(0.85, min(1.38, nw / 448.0)), 2)
            self.full_w = nw
            self.full_h = nh
            wl, wt, wr, wb = get_work_area(self.root)
            self.px = max(wl + 12, wr - self.full_w - 18)
            self.py = max(wt + 12, wb - self.full_h - 14)
            self.root.geometry(f"{self.full_w}x{self.full_h}+{self.px}+{self.py}")
            if hasattr(self, "title_lbl") and self.title_lbl.winfo_exists():
                self.title_lbl.configure(font=("Microsoft JhengHei UI", self._fs(14), "bold"))
            if hasattr(self, "st") and self.st.winfo_exists():
                self.st.configure(font=("Microsoft JhengHei UI", self._fs(9)))
            if hasattr(self, "sub_hint") and self.sub_hint.winfo_exists():
                self.sub_hint.configure(font=("Microsoft JhengHei UI", self._fs(8)))
            self.root.update_idletasks()
            self.draw_tabs()
            self.draw_cards()
            self.draw_pager()
            if hasattr(self, "canvas") and self.canvas.winfo_exists():
                self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            if win.winfo_exists():
                win.geometry(f"440x650+{max(12, self.px - 454)}+{max(12, self.py + 20)}")
                win.destroy()
                self.open_category_manager()

        tk.Button(
            r2, text="重設", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["pill"], fg=th["sub"], bd=0, padx=7, pady=2,
            cursor="hand2", command=lambda: _resize_main_panel(0, 0, reset=True)
        ).pack(side="right", padx=(4, 0))
        tk.Button(
            r2, text="縮小 -", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["pill"], fg=th["red"], bd=0, padx=7, pady=2,
            cursor="hand2", command=lambda: _resize_main_panel(-45, -60, reset=False)
        ).pack(side="right", padx=(4, 0))
        tk.Button(
            r2, text="放大 +", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["pill"], fg=th["green"], bd=0, padx=7, pady=2,
            cursor="hand2", command=lambda: _resize_main_panel(55, 70, reset=False)
        ).pack(side="right")

        body_frame = tk.Frame(win, bg=th["pop_bg"], padx=14)
        body_frame.pack(fill="both", expand=True)

        cat_info = {c["id"]: c for c in ALL_CATEGORIES}
        drag_state = {"src_idx": None, "drop_idx": None, "row_frames": []}

        def _compute_drop_idx(y_root):
            frames = drag_state["row_frames"]
            if not frames:
                return None
            for i, rf in enumerate(frames):
                try:
                    ry = rf.winfo_rooty()
                    rh = rf.winfo_height()
                    if ry <= y_root <= ry + rh:
                        return i
                except Exception:
                    pass
            try:
                if y_root < frames[0].winfo_rooty():
                    return 0
                if y_root > frames[-1].winfo_rooty() + frames[-1].winfo_height():
                    return len(frames) - 1
            except Exception:
                pass
            return drag_state["src_idx"]

        def _highlight_drop_target(target_i):
            frames = drag_state["row_frames"]
            src_i = drag_state["src_idx"]
            for i, rf in enumerate(frames):
                try:
                    if target_i is not None and i == target_i:
                        rf.configure(bg=th["summary_card"], highlightbackground=th["accent"], highlightthickness=2)
                    elif src_i is not None and i == src_i:
                        rf.configure(bg=th["summary_card"], highlightbackground=th["purple"], highlightthickness=1)
                    else:
                        rf.configure(bg=th["card"], highlightbackground=th["border"], highlightthickness=1)
                except Exception:
                    pass

        def on_drag_start(event, idx):
            drag_state["src_idx"] = idx
            drag_state["drop_idx"] = idx
            _highlight_drop_target(idx)

        def on_drag_motion(event):
            if drag_state["src_idx"] is None:
                return
            t_i = _compute_drop_idx(event.y_root)
            drag_state["drop_idx"] = t_i
            _highlight_drop_target(t_i)

        def on_drag_end(event):
            src_i = drag_state["src_idx"]
            t_i = _compute_drop_idx(event.y_root)
            drag_state["src_idx"] = None
            drag_state["drop_idx"] = None
            if src_i is not None and t_i is not None and 0 <= src_i < len(self.tab_order) and 0 <= t_i < len(self.tab_order) and src_i != t_i:
                item_cid = self.tab_order.pop(src_i)
                self.tab_order.insert(t_i, item_cid)
                self.persist_all_cfg()
                self.draw_tabs()
            render_mgr_list()

        def render_mgr_list():
            for w_child in body_frame.winfo_children():
                w_child.destroy()
            drag_state["row_frames"] = []

            tk.Label(
                body_frame, text=f"目前顯示分頁（共 {len(self.tab_order)} 個 · 靠左對齊 · 可拖曳排序）",
                font=("Microsoft JhengHei UI", 9, "bold"), bg=th["pop_bg"], fg=th["accent"],
                justify="left", anchor="w"
            ).pack(fill="x", pady=(2, 5))

            for idx, cid in enumerate(self.tab_order):
                cobj = cat_info[cid]
                row = tk.Frame(
                    body_frame, bg=th["card"], highlightbackground=th["border"],
                    highlightthickness=1, padx=10, pady=6, cursor="fleur"
                )
                row.pack(fill="x", pady=2)
                drag_state["row_frames"].append(row)

                grip_lbl = tk.Label(
                    row, text=f"⋮⋮  {idx + 1}. {cobj['name']}",
                    font=("Microsoft JhengHei UI", 9, "bold"), bg=th["card"], fg=th["txt"],
                    justify="left", anchor="w", cursor="fleur"
                )
                grip_lbl.pack(side="left", fill="x", expand=True)

                for widget_drag in (row, grip_lbl):
                    widget_drag.bind("<ButtonPress-1>", lambda e, i=idx: on_drag_start(e, i))
                    widget_drag.bind("<B1-Motion>", on_drag_motion)
                    widget_drag.bind("<ButtonRelease-1>", on_drag_end)

                if len(self.tab_order) > 1:
                    tk.Button(
                        row, text="隱藏", font=("Microsoft JhengHei UI", 8, "bold"),
                        bg=th["pill"], fg=th["red"], bd=0, padx=7, pady=2, cursor="hand2",
                        command=lambda c_id=cid: hide_cat(c_id)
                    ).pack(side="right", padx=(5, 0))

                tk.Button(
                    row, text="↓", font=("Microsoft JhengHei UI", 8, "bold"),
                    bg=th["pill"], fg=th["txt"] if idx < len(self.tab_order) - 1 else th["sub"],
                    bd=0, padx=6, pady=2, cursor="hand2",
                    state="normal" if idx < len(self.tab_order) - 1 else "disabled",
                    command=lambda i=idx: move_cat(i, 1)
                ).pack(side="right", padx=(3, 0))

                tk.Button(
                    row, text="↑", font=("Microsoft JhengHei UI", 8, "bold"),
                    bg=th["pill"], fg=th["txt"] if idx > 0 else th["sub"],
                    bd=0, padx=6, pady=2, cursor="hand2",
                    state="normal" if idx > 0 else "disabled",
                    command=lambda i=idx: move_cat(i, -1)
                ).pack(side="right")

            tk.Label(
                body_frame, text="已隱藏分頁（可重新加回）",
                font=("Microsoft JhengHei UI", 9, "bold"), bg=th["pop_bg"], fg=th["purple"],
                justify="left", anchor="w"
            ).pack(fill="x", pady=(10, 4))

            if not self.hidden_tabs:
                tk.Label(
                    body_frame, text="目前沒有隱藏的分頁",
                    font=("Microsoft JhengHei UI", 8), bg=th["pop_bg"], fg=th["sub"],
                    justify="left", anchor="w"
                ).pack(fill="x", pady=2)
            else:
                for cid in self.hidden_tabs:
                    cobj = cat_info[cid]
                    row = tk.Frame(
                        body_frame, bg=th["summary_card"], highlightbackground=th["border"],
                        highlightthickness=1, padx=10, pady=6
                    )
                    row.pack(fill="x", pady=2)
                    tk.Label(
                        row, text=f"{cobj['name']}（{cobj['desc'][:14]}）",
                        font=("Microsoft JhengHei UI", 8, "bold"), bg=th["summary_card"], fg=th["txt"],
                        justify="left", anchor="w"
                    ).pack(side="left", fill="x", expand=True)
                    tk.Button(
                        row, text="+ 加回", font=("Microsoft JhengHei UI", 8, "bold"),
                        bg=th["accent"], fg="white", bd=0, padx=8, pady=2, cursor="hand2",
                        command=lambda c_id=cid: restore_cat(c_id)
                    ).pack(side="right")

        def _reset_everything_to_default():
            self.ui_scale = 1.0
            self.full_w = 448
            self.full_h = 736
            wl, wt, wr, wb = get_work_area(self.root)
            self.px = max(wl + 12, wr - self.full_w - 18)
            self.py = max(wt + 12, wb - self.full_h - 14)
            self.root.geometry(f"{self.full_w}x{self.full_h}+{self.px}+{self.py}")
            if hasattr(self, "title_lbl") and self.title_lbl.winfo_exists():
                self.title_lbl.configure(font=("Microsoft JhengHei UI", 16, "bold"))
            if hasattr(self, "st") and self.st.winfo_exists():
                self.st.configure(font=("Microsoft JhengHei UI", 9))
            if hasattr(self, "hint") and self.hint.winfo_exists():
                self.hint.configure(font=("Microsoft JhengHei UI", 9, "bold"))

            if getattr(self, "theme_name", "light") != "light":
                self.switch_theme()

            self.tab_order = list(DEFAULT_TAB_ORDER)
            self.hidden_tabs = []
            self.persist_all_cfg()

            self.root.update_idletasks()
            self.draw_tabs()
            self.draw_cards()
            self.draw_pager()
            if hasattr(self, "st") and self.st.winfo_exists():
                self.st.config(text="已全部重回預設（尺寸 100% · 淺色模式 · 預設分頁）")
            if win.winfo_exists():
                win.destroy()
                self.open_category_manager()

        tk.Button(
            win, text="↺ 全部重回預設（尺寸 · 字級 · 主題 · 分頁排序）",
            font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["summary_card"], fg=th["accent"],
            activebackground=th["border"], activeforeground=th["accent"],
            bd=0, padx=12, pady=8, cursor="hand2",
            command=_reset_everything_to_default
        ).pack(fill="x", padx=14, pady=(8, 12))

        def move_cat(idx, delta):
            new_idx = idx + delta
            if 0 <= new_idx < len(self.tab_order):
                self.tab_order[idx], self.tab_order[new_idx] = self.tab_order[new_idx], self.tab_order[idx]
                self.persist_all_cfg()
                self.draw_tabs()
                render_mgr_list()

        def hide_cat(cid):
            if cid in self.tab_order and len(self.tab_order) > 1:
                self.tab_order.remove(cid)
                if cid not in self.hidden_tabs:
                    self.hidden_tabs.append(cid)
                if self.tab == cid:
                    self.tab = self.tab_order[0]
                    self.page = 0
                self.persist_all_cfg()
                self.draw_tabs()
                self.draw_cards()
                self.draw_pager()
                render_mgr_list()

        def restore_cat(cid):
            if cid in self.hidden_tabs:
                self.hidden_tabs.remove(cid)
            if cid not in self.tab_order:
                self.tab_order.append(cid)
            self.persist_all_cfg()
            self.draw_tabs()
            render_mgr_list()

        def reset_cats():
            self.tab_order = list(DEFAULT_TAB_ORDER)
            self.hidden_tabs = []
            self.persist_all_cfg()
            self.draw_tabs()
            self.draw_cards()
            self.draw_pager()
            render_mgr_list()

        render_mgr_list()

    def reload_econ_news(self):
        self.news_loading = True
        self.econ_news = fetch_top50_economic_headlines()
        self.news_loading = False
        if self.tab == 6:
            self.root.after(0, self.draw_cards)
            self.root.after(0, self.draw_pager)

    def get_custom_for_tab(self, tab_id):
        out = []
        for _, meta in self.custom_items.items():
            if meta.get("in_cat", True) and int(meta.get("target_tab", 4)) == tab_id:
                out.append(meta)
        return out

    def get_all_pool(self):
        seen = set()
        out = []
        custom_all = list(self.custom_items.values())
        for it in (custom_all + MACRO_LIST + self.crypto_top100 + IDX + self.us_sorted + self.tw_list):
            if it["symbol"] not in seen:
                seen.add(it["symbol"])
                out.append(it)
        return out

    def get_watchlist_items(self):
        pool_map = {it["symbol"]: it for it in self.get_all_pool()}
        out = []
        for sym in self.watchlist:
            if sym in pool_map:
                out.append(pool_map[sym])
            else:
                _, meta = _infer_target_tab_and_meta(sym, sym)
                out.append(meta)
        return out

    def get_current_items(self):
        q = self.search_var.get().strip().lower()
        if q:
            if self.tab == 6:
                return [
                    n for n in self.econ_news
                    if (q in n["en"].lower()) or (q in n["zh"].lower()) or (q in n.get("src", "").lower())
                ]
            pool = self.get_all_pool()
            local_hits = [
                it for it in pool
                if (q in it["symbol"].lower())
                or (q in it["label"].lower())
                or (q in it.get("role", "").lower())
                or (q in it.get("cat", "").lower())
                or (q in it.get("kw", "").lower())
            ]
            seen_syms = {x["symbol"] for x in local_hits}
            merged = list(local_hits)
            for online_it in self.online_search_results:
                if online_it["symbol"] not in seen_syms:
                    seen_syms.add(online_it["symbol"])
                    merged.append(online_it)
            return merged

        if self.tab == 6:
            highlights_card = {"symbol": "__TODAY_HIGHLIGHTS__", "label": "今日焦點", "is_highlights_card": True}
            return [highlights_card] + list(self.econ_news)

        summary_card = {"symbol": "__BOARD_SUMMARY__", "label": "即時市場與總經摘要", "is_summary": True}
        if self.tab == 0:
            return [summary_card] + self.get_watchlist_items()
        elif self.tab == 1:
            return [summary_card] + self.get_custom_for_tab(1) + MACRO_LIST
        elif self.tab == 2:
            return [summary_card] + self.get_custom_for_tab(2) + self.crypto_top100
        elif self.tab == 3:
            return [summary_card] + self.get_custom_for_tab(3) + IDX
        elif self.tab == 4:
            return [summary_card] + self.get_custom_for_tab(4) + self.us_sorted
        return [summary_card] + self.get_custom_for_tab(5) + self.tw_list

    def on_press(self, event):
        row = int(event.y // 96)
        items = self.get_current_items()
        s = self.page * self.per
        if 0 <= row < min(self.per, len(items) - s):
            self.press_info = (s + row, event.x, event.y)

    def on_release(self, event):
        if self.press_info is not None:
            idx, sx, sy = self.press_info
            self.press_info = None
            if abs(event.y - sy) <= 12 and abs(event.x - sx) <= 12:
                items = self.get_current_items()
                if 0 <= idx < len(items):
                    chosen = items[idx]
                    if chosen.get("is_highlights_card"):
                        self.open_today_highlights()
                    elif self.tab == 6:
                        link = chosen.get("link", "")
                        if link:
                            webbrowser.open(link)
                    elif chosen.get("is_summary"):
                        self.show_board_summary()
                    else:
                        cw = self.full_w - 32
                        if event.x >= cw - 32:
                            self.toggle_star(chosen.get("symbol"))
                        elif event.x >= cw - 78:
                            self.toggle_category_item(chosen)
                        else:
                            self.show_d(chosen)

    def configure_text_tags(self, txt_widget):
        th = self.t
        fs = self.font_size
        fam = "Microsoft JhengHei UI"
        txt_widget.tag_configure("sec_hdr", font=(fam, fs + 2, "bold"), foreground=th["accent"], spacing1=4, spacing3=4)
        txt_widget.tag_configure("bold_label", font=(fam, fs, "bold"), foreground=th["txt"])
        txt_widget.tag_configure("highlight", font=(fam, fs, "bold"), foreground=th["purple"])
        txt_widget.tag_configure("body", font=(fam, fs, "normal"), foreground=th["txt"])
        txt_widget.tag_configure("up", font=(fam, fs, "bold"), foreground=th["green"])
        txt_widget.tag_configure("down", font=(fam, fs, "bold"), foreground=th["red"])
        txt_widget.tag_configure("en_txt", font=(fam, max(8, fs - 1), "normal"), foreground=th["sub"])
        txt_widget.tag_configure("zh_txt", font=(fam, max(8, fs), "bold"), foreground=th["teal"])
        txt_widget.tag_configure("sub_note", font=(fam, max(8, fs - 1), "normal"), foreground=th["sub"])
        txt_widget.tag_configure("mono_up", font=("Consolas", max(9, fs), "bold"), foreground=th["green"])
        txt_widget.tag_configure("mono_down", font=("Consolas", max(9, fs), "bold"), foreground=th["red"])
        txt_widget.tag_configure("mono_sub", font=("Consolas", max(9, fs), "normal"), foreground=th["sub"])

    def apply_segments(self, txt_widget, segs):
        if not txt_widget or not txt_widget.winfo_exists():
            return
        txt_widget.config(state="normal")
        txt_widget.delete("1.0", tk.END)
        self.configure_text_tags(txt_widget)
        for text_part, tag_name in segs:
            txt_widget.insert(tk.END, text_part, tag_name)
        txt_widget.config(state="disabled")

    def change_pop_font(self, delta):
        self.font_size = max(8, min(18, self.font_size + delta))
        self.persist_all_cfg()
        if self.pop_txt and self.pop_txt.winfo_exists():
            self.configure_text_tags(self.pop_txt)
        if hasattr(self, "fs_lbl") and self.fs_lbl.winfo_exists():
            self.fs_lbl.config(text=f"{self.font_size}pt")

    def open_analysis_window(self, header_title, init_msg, worker_fn, target_item=None):
        th = self.t
        if self.pop and self.pop.winfo_exists():
            self.pop.destroy()
        win = tk.Toplevel(self.root)
        self.pop = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.98)
        win.configure(bg=th["pop_bg"], highlightbackground=th["border"], highlightthickness=1)

        scale_val = max(0.85, min(1.30, float(getattr(self, "detail_scale", 1.0))))
        # 預設寬度加長至 640px，確保 1天~最久 與 20MA~200MA 按鈕完整顯示不擠爆
        pw = int(640 * scale_val)
        ph = min(int(self.full_h * scale_val), 860)
        main_bottom = self.py + self.full_h
        px_pos = max(12, self.px - pw - 14)
        py_pos = max(12, main_bottom - ph)
        win.geometry(f"{pw}x{ph}+{px_pos}+{py_pos}")

        top = tk.Frame(win, bg=th["pop_hdr"], padx=14, pady=9)
        top.pack(fill="x")
        tk.Label(
            top, text=header_title,
            font=("Microsoft JhengHei UI", max(9, int(10 * scale_val)), "bold"),
            bg=th["pop_hdr"], fg=th["txt"]
        ).pack(side="left")

        tk.Button(
            top, text="關閉", font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["accent"], fg="white", bd=0, padx=10, pady=3,
            cursor="hand2", command=win.destroy
        ).pack(side="right")

        def apply_window_scale(delta_s):
            next_s = max(0.85, min(1.30, round(float(getattr(self, "detail_scale", 1.0)) + delta_s, 2)))
            self.detail_scale = next_s
            # 同步調整分析文字字體大小（基準 11pt 隨比例縮放，範圍 9~15pt）
            self.font_size = max(9, min(15, int(round(11 * next_s))))
            self.persist_all_cfg()
            self.open_analysis_window(header_title, init_msg, worker_fn, target_item=target_item)

        tk.Button(
            top, text="A+", font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["pill"], fg=th["txt"], bd=0, padx=7, pady=2,
            cursor="hand2", command=lambda: apply_window_scale(0.05)
        ).pack(side="right", padx=(0, 4))

        tk.Label(
            top, text=f"{int(round(scale_val * 100))}%",
            font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["pop_hdr"], fg=th["sub"]
        ).pack(side="right", padx=(0, 4))

        tk.Button(
            top, text="A-", font=("Microsoft JhengHei UI", 9, "bold"),
            bg=th["pill"], fg=th["txt"], bd=0, padx=7, pady=2,
            cursor="hand2", command=lambda: apply_window_scale(-0.05)
        ).pack(side="right", padx=(0, 4))

        tk.Label(
            top, text="頁面大小", font=("Microsoft JhengHei UI", 8, "bold"),
            bg=th["pop_hdr"], fg=th["sub"]
        ).pack(side="right", padx=(0, 4))

        chart_state = {
            "pts": [],
            "range_label": "1天",
            "cur": "USD",
            "prev_close": 0.0,
            "active_mas": set(),
            "coords": [],
        }

        if target_item is not None:
            sym = target_item["symbol"]
            q_init = self.cache.get(sym, {})
            p_val = q_init.get("price", 0.0)
            pct_val = q_init.get("pct", 0.0)
            cur_val = q_init.get("cur", "USD")
            chart_state["cur"] = cur_val

            hdr_box = tk.Frame(win, bg=th["pop_bg"], padx=16, pady=6)
            hdr_box.pack(fill="x")

            top_meta_row = tk.Frame(hdr_box, bg=th["pop_bg"])
            top_meta_row.pack(fill="x")

            tk.Label(
                top_meta_row, text=f"標的：{target_item['label']}",
                font=("Microsoft JhengHei UI", max(8, int(9 * scale_val))),
                bg=th["pop_bg"], fg=th["sub"], anchor="w"
            ).pack(side="left")

            chart_body = tk.Frame(hdr_box, bg=th["pop_bg"])
            toggle_btn_ref = {}

            def toggle_chart_area():
                self.chart_collapsed = not self.chart_collapsed
                btn_w = toggle_btn_ref.get("btn")
                if self.chart_collapsed:
                    chart_body.pack_forget()
                    if btn_w and btn_w.winfo_exists():
                        btn_w.config(text="展開走勢圖", fg=th["accent"], bg=th["summary_card"])
                else:
                    chart_body.pack(fill="x")
                    if btn_w and btn_w.winfo_exists():
                        btn_w.config(text="收合走勢圖", fg=th["txt"], bg=th["pill"])

            toggle_btn = tk.Button(
                top_meta_row,
                text="展開走勢圖" if self.chart_collapsed else "收合走勢圖",
                font=("Microsoft JhengHei UI", 8, "bold"),
                bg=th["summary_card"] if self.chart_collapsed else th["pill"],
                fg=th["accent"] if self.chart_collapsed else th["txt"],
                bd=0, padx=8, pady=2, cursor="hand2", command=toggle_chart_area
            )
            toggle_btn.pack(side="right")
            toggle_btn_ref["btn"] = toggle_btn

            if not self.chart_collapsed:
                chart_body.pack(fill="x")

            price_row = tk.Frame(chart_body, bg=th["pop_bg"])
            price_row.pack(fill="x", pady=(2, 0))

            p_str = (f"{p_val:,.2f}" if p_val >= 100 else f"{p_val:,.4f}") if p_val > 0 else "載入中..."
            big_p_lbl = tk.Label(
                price_row, text=p_str,
                font=("Microsoft JhengHei UI", max(15, int(20 * scale_val)), "bold"),
                bg=th["pop_bg"], fg=th["txt"]
            )
            big_p_lbl.pack(side="left")

            cur_lbl = tk.Label(
                price_row, text=f" {cur_val}",
                font=("Microsoft JhengHei UI", max(9, int(10 * scale_val)), "bold"),
                bg=th["pop_bg"], fg=th["sub"]
            )
            cur_lbl.pack(side="left", pady=(7, 0))

            chg_lbl = tk.Label(
                chart_body, text="", font=("Microsoft JhengHei UI", max(8, int(10 * scale_val)), "bold"),
                bg=th["pop_bg"], fg=th["green"] if pct_val >= 0 else th["red"], anchor="w"
            )
            chg_lbl.pack(fill="x", pady=(1, 3))

            ctrl_row = tk.Frame(chart_body, bg=th["pop_bg"])
            ctrl_row.pack(fill="x", pady=(2, 4))

            range_bar = tk.Frame(ctrl_row, bg=th["pop_bg"])
            range_bar.pack(side="left")

            ma_btn_bar = tk.Frame(ctrl_row, bg=th["pop_bg"])
            ma_btn_bar.pack(side="right")

            ma_cfg = [
                (20, "20MA", "#2563EB"),
                (50, "50MA", "#9333EA"),
                (100, "100MA", "#0D9488"),
                (200, "200MA", "#D97706"),
            ]
            ma_btn_refs = {}

            chart_h = max(135, int(168 * scale_val))
            chart_cv = tk.Canvas(
                chart_body, height=chart_h, bg=th["chart_bg"],
                highlightbackground=th["border"], highlightthickness=1
            )
            chart_cv.pack(fill="x")

            def render_chart(pts, r_label, cur_code, prev_close=0.0):
                if not chart_cv.winfo_exists():
                    return
                chart_state["pts"] = pts
                chart_state["range_label"] = r_label
                chart_state["cur"] = cur_code
                chart_state["prev_close"] = prev_close

                chart_cv.delete("all")
                cw = chart_cv.winfo_width()
                if cw < 50:
                    cw = pw - 34
                ch = chart_h
                if len(pts) < 2:
                    chart_cv.create_text(cw / 2, ch / 2, text="載入走勢資料中...", font=("Microsoft JhengHei UI", 9), fill=th["sub"])
                    return

                prices = [x[1] for x in pts]
                last_p = prices[-1]
                base_p = prev_close if (r_label == "1天" and prev_close > 0) else prices[0]
                diff_p = last_p - base_p
                diff_pct = (diff_p / base_p * 100.0) if base_p > 0 else 0.0
                is_up = diff_p >= 0
                line_c = th["green"] if is_up else th["red"]
                arrow = "▲" if is_up else "▼"

                big_p_lbl.config(text=f"{last_p:,.2f}" if last_p >= 100 else f"{last_p:,.4f}")
                cur_lbl.config(text=f" {cur_code}")
                chg_lbl.config(
                    text=f"{'+' if diff_p >= 0 else ''}{diff_p:,.2f} ({fmt_pct_str(diff_pct)}) {arrow}  {r_label}",
                    fg=line_c
                )

                lo_p, hi_p = min(prices), max(prices)
                if hi_p <= lo_p:
                    hi_p = lo_p + 1.0
                pad_v = (hi_p - lo_p) * 0.12
                y_min, y_max = lo_p - pad_v, hi_p + pad_v

                pad_l, pad_r, pad_t, pad_b = 58, 14, 16, 22
                plot_w = max(10, cw - pad_l - pad_r)
                plot_h = max(10, ch - pad_t - pad_b)

                for gi in range(4):
                    gy = pad_t + plot_h * gi / 3.0
                    gv = y_max - (y_max - y_min) * gi / 3.0
                    chart_cv.create_line(pad_l, gy, cw - pad_r, gy, fill=th["grid"], dash=(2, 2))
                    lbl_v = f"{gv:,.0f}" if gv >= 1000 else (f"{gv:,.2f}" if gv >= 10 else f"{gv:,.4f}")
                    chart_cv.create_text(pad_l - 6, gy, text=lbl_v, anchor="e", font=("Microsoft JhengHei UI", 7), fill=th["sub"])

                coords = []
                n_pts = len(pts)
                for idx_p, (ts, pv) in enumerate(pts):
                    px = pad_l + (plot_w * idx_p / max(1, n_pts - 1))
                    py = pad_t + plot_h * (1.0 - (pv - y_min) / (y_max - y_min))
                    coords.append((px, py, ts, pv))

                for t_idx in (0, n_pts // 2, n_pts - 1):
                    px_t, _, ts_t, _ = coords[t_idx]
                    dt = datetime.datetime.fromtimestamp(ts_t)
                    t_fmt = dt.strftime("%H:%M") if r_label == "1天" else (dt.strftime("%m/%d") if r_label in ("5天", "1個月", "6個月", "本年迄今", "1年") else dt.strftime("%Y/%m"))
                    chart_cv.create_text(px_t, ch - 9, text=t_fmt, font=("Microsoft JhengHei UI", 7), fill=th["sub"])

                flat_line = []
                for px, py, _, _ in coords:
                    flat_line.extend([px, py])
                chart_cv.create_line(*flat_line, fill=line_c, width=2.0, smooth=False)
                lx, ly, _, _ = coords[-1]
                chart_cv.create_oval(lx - 3.5, ly - 3.5, lx + 3.5, ly + 3.5, fill=line_c, outline="white", width=1)
                chart_state["coords"] = coords

                active_set = chart_state.get("active_mas") or set()
                leg_x = pad_l + 6
                for win_n, ma_lbl, ma_col in ma_cfg:
                    if win_n in active_set and n_pts >= 2:
                        eff_n = min(win_n, n_pts)
                        ma_pts = []
                        for idx_m in range(n_pts):
                            st_m = max(0, idx_m - eff_n + 1)
                            sub_p = prices[st_m:idx_m + 1]
                            mv = sum(sub_p) / len(sub_p)
                            mx_p = pad_l + (plot_w * idx_m / max(1, n_pts - 1))
                            my_p = pad_t + plot_h * (1.0 - (mv - y_min) / (y_max - y_min))
                            ma_pts.extend([mx_p, my_p])
                        if len(ma_pts) >= 4:
                            chart_cv.create_line(*ma_pts, fill=ma_col, width=1.35)
                            chart_cv.create_text(leg_x, 8, text=f"― {ma_lbl}", anchor="w", font=("Microsoft JhengHei UI", 7, "bold"), fill=ma_col)
                            leg_x += 48

            def toggle_ma_line(n_win):
                aset = chart_state["active_mas"]
                if n_win in aset:
                    aset.remove(n_win)
                else:
                    aset.add(n_win)
                for w_n, btn_w in ma_btn_refs.items():
                    is_on = w_n in aset
                    btn_w.config(
                        bg=th["summary_card"] if is_on else th["pill"],
                        fg=th["accent"] if is_on else th["sub"],
                        font=("Microsoft JhengHei UI", 8, "bold")
                    )
                render_chart(
                    chart_state["pts"],
                    chart_state["range_label"],
                    chart_state["cur"],
                    chart_state["prev_close"]
                )

            for w_n, w_lbl, _ in ma_cfg:
                mb = tk.Button(
                    ma_btn_bar, text=w_lbl, font=("Microsoft JhengHei UI", 8, "bold"),
                    bg=th["pill"], fg=th["sub"], bd=0, padx=7, pady=3,
                    cursor="hand2", command=lambda n_val=w_n: toggle_ma_line(n_val)
                )
                mb.pack(side="left", padx=(2, 0))
                ma_btn_refs[w_n] = mb

            def on_chart_hover(ev):
                coords = chart_state.get("coords")
                if not coords:
                    return
                chart_cv.delete("hover_tag")
                best = min(coords, key=lambda item: abs(item[0] - ev.x))
                bx, by, bts, bpv = best
                chart_cv.create_line(bx, 12, bx, chart_h - 20, fill=th["sub"], dash=(2, 2), tags="hover_tag")
                chart_cv.create_oval(bx - 4, by - 4, bx + 4, by + 4, fill=th["accent"], outline="white", width=1.2, tags="hover_tag")
                dt_s = datetime.datetime.fromtimestamp(bts).strftime("%Y/%m/%d %H:%M")
                p_s2 = f"{bpv:,.2f}" if bpv >= 100 else f"{bpv:,.4f}"
                tip_txt = f"{p_s2}  ({dt_s})"
                tx = min(max(bx, 85), (chart_cv.winfo_width() or 580) - 85)
                rrect(chart_cv, tx - 80, 4, tx + 80, 22, 6, fill=th["card"], outline=th["border"], tags="hover_tag")
                chart_cv.create_text(tx, 13, text=tip_txt, font=("Microsoft JhengHei UI", 7, "bold"), fill=th["txt"], tags="hover_tag")

            chart_cv.bind("<Motion>", on_chart_hover)
            chart_cv.bind("<Leave>", lambda e: chart_cv.delete("hover_tag"))

            def select_range(idx_r):
                r_lbl, r_code, ivl_code = CHART_RANGES[idx_r]
                for b_i, btn in enumerate(range_btns):
                    if b_i == idx_r:
                        btn.config(fg=th["accent"], bg=th["summary_card"], font=("Microsoft JhengHei UI", 8, "bold"))
                    else:
                        btn.config(fg=th["sub"], bg=th["pop_bg"], font=("Microsoft JhengHei UI", 8, "normal"))

                def load_r():
                    res_c = fetch_chart_series(sym, r_code, ivl_code)

                    def apply_r():
                        if win.winfo_exists() and res_c.get("ok"):
                            render_chart(res_c["pts"], r_lbl, res_c["cur"], res_c["prev_close"])

                    self.root.after(0, apply_r)

                threading.Thread(target=load_r, daemon=True).start()

            range_btns = []
            for idx_r, (r_lbl, _, _) in enumerate(CHART_RANGES):
                b = tk.Button(
                    range_bar, text=r_lbl, font=("Microsoft JhengHei UI", 9, "bold"),
                    bg=th["pop_bg"], fg=th["sub"], bd=0, padx=7, pady=3,
                    cursor="hand2", command=lambda i=idx_r: select_range(i)
                )
                b.pack(side="left", padx=(0, 1))
                range_btns.append(b)

            select_range(0)

        eff_fs = max(9, min(15, int(round(11 * scale_val))))
        self.font_size = eff_fs
        txt_wrap = tk.Frame(win, bg=th["pop_bg"])
        txt_wrap.pack(fill="both", expand=True)

        v_scroll = tk.Scrollbar(txt_wrap, orient="vertical")
        v_scroll.pack(side="right", fill="y", padx=(0, 3), pady=6)

        txt = tk.Text(
            txt_wrap, wrap="word", font=("Microsoft JhengHei UI", eff_fs),
            bg=th["pop_bg"], fg=th["txt"], bd=0, padx=16, pady=12,
            spacing1=2, spacing2=5, spacing3=5,
            yscrollcommand=v_scroll.set
        )
        txt.pack(side="left", fill="both", expand=True)
        v_scroll.config(command=txt.yview)
        self.configure_text_tags(txt)
        txt.insert("1.0", init_msg, "sub_note")
        txt.config(state="disabled")
        self.pop_txt = txt

        def bg():
            segs = worker_fn()

            def up():
                if win.winfo_exists():
                    self.apply_segments(txt, segs)

            self.root.after(0, up)

        threading.Thread(target=bg, daemon=True).start()

    def show_board_summary(self):
        cur_tab = self.tab
        raw_items = (
            self.get_watchlist_items() if cur_tab == 0 else (
                MACRO_LIST if cur_tab == 1 else (
                    self.crypto_top100 if cur_tab == 2 else (
                        IDX if cur_tab == 3 else (
                            self.us_sorted if cur_tab == 4 else self.tw_list
                        )
                    )
                )
            )
        )
        self.open_analysis_window(
            "即時市場與總經摘要",
            "正在彙整市場指標、新聞與走勢資料，請稍候...",
            lambda: build_board_segments(cur_tab, raw_items, self.cache, self.crypto_diff),
            target_item=None
        )

    def show_d(self, it):
        self.open_analysis_window(
            f"{it['label']}｜走勢與觀察",
            "正在載入歷史走勢、新聞與技術指標，請稍候...",
            lambda: build_item_segments(it, self.cache),
            target_item=it
        )

    def draw_cards(self):
        th = self.t
        cv = self.cards_cv
        cv.delete("all")

        q_str = self.search_var.get().strip()
        items = self.get_current_items()

        if self.tab == 6:
            if self.news_loading and not self.econ_news:
                self.hint.config(text="正在載入總經與市場新聞...")
            else:
                self.hint.config(text="總經與市場新聞（點擊卡片開啟原文連結）")
        elif q_str:
            status_s = "搜尋中..." if self.online_searching else "已搜尋本地與線上標的"
            self.hint.config(text=f"搜尋「{q_str}」共 {len(items)} 筆（{status_s}）")
        elif self.tab == 0:
            self.hint.config(text=f"自選清單（共 {len(self.watchlist)} 檔）· 點擊卡片查看詳情 · ★ 加入/移除自選")
        elif self.tab == 1:
            self.hint.config(text="總經商品（公債殖利率、外匯、黃金、原油）· 點擊查看詳情")
        elif self.tab == 2:
            added, removed, _ = self.crypto_diff
            self.hint.config(text=f"加密貨幣 Top 100（今日變動：新進 {len(added)} / 退出 {len(removed)}）")
        elif self.tab == 3:
            self.hint.config(text="全球市場指數 · 點擊查看走勢與分析")
        elif self.tab == 4:
            self.hint.config(text="美股科技 / AI 標的 · 點擊查看走勢與分析")
        else:
            self.hint.config(text="台股大盤、ETF 與個股 · 點擊查看走勢與分析")

        if not items:
            msg = "載入資料中，請稍候..." if (self.tab == 6 and self.news_loading) else "目前沒有符合的項目"
            cv.create_text(
                (self.full_w - 32) / 2, 160,
                text=msg, font=("Microsoft JhengHei UI", self._fs(10)), fill=th["sub"], justify="center"
            )
            return

        pgs = max(1, math.ceil(len(items) / self.per))
        if self.page >= pgs:
            self.page = pgs - 1
        s = self.page * self.per
        sub = items[s:s + self.per]
        cw = self.full_w - 32
        ch = 84

        if self.tab == 6:
            news_offset = sum(1 for x in items[:s] if not x.get("is_highlights_card"))
            for li, news_it in enumerate(sub):
                y1 = li * 96 + 2
                y2 = y1 + ch

                if news_it.get("is_highlights_card"):
                    rrect(cv, 0, y1, cw, y2, 18, fill=th["summary_card"], outline=th["accent"], width=1.5)
                    rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=th["accent"], outline="")
                    rrect(cv, 14, y1 + 26, 52, y1 + 58, 10, fill=th["accent"], outline="")
                    cv.create_text(33, y1 + 42, text="焦點", font=("Microsoft JhengHei UI", self._fs(9), "bold"), fill="white")
                    cv.create_text(62, y1 + 27, text="今日焦點", anchor="w", font=("Microsoft JhengHei UI", self._fs(11), "bold"), fill=th["accent"])
                    cv.create_text(62, y1 + 55, text="今日重點新聞摘要 · 點擊開啟今日焦點視窗", anchor="w", font=("Microsoft JhengHei UI", self._fs(9)), fill=th["txt"])
                    continue

                rk = news_offset + 1
                news_offset += 1
                accent_c = th["rose"] if rk <= 5 else (th["amber"] if rk <= 15 else th["accent"])
                rrect(cv, 0, y1, cw, y2, 18, fill=th["card"], outline=th["border"], width=1)
                rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=accent_c, outline="")
                rrect(cv, 14, y1 + 26, 48, y1 + 58, 9, fill=accent_c, outline="")
                cv.create_text(31, y1 + 42, text=f"#{rk}", font=("Microsoft JhengHei UI", self._fs(9), "bold"), fill="white")

                raw_zh = (news_it.get("zh") or "").strip()
                raw_en = (news_it.get("en") or "").strip()
                if not _has_zh(raw_zh) or raw_zh.lower() == raw_en.lower():
                    top_txt = (raw_en[:28] + "...") if len(raw_en) > 28 else raw_en
                    bot_txt = f"{news_it.get('src') or '市場新聞'} · 點擊開啟連結"
                else:
                    top_txt = (raw_zh[:21] + "...") if len(raw_zh) > 21 else raw_zh
                    bot_txt = (raw_en[:36] + "...") if len(raw_en) > 36 else raw_en
                cv.create_text(58, y1 + 27, text=top_txt, anchor="w", font=("Microsoft JhengHei UI", self._fs(11), "bold"), fill=th["txt"])
                cv.create_text(58, y1 + 55, text=bot_txt, anchor="w", font=("Microsoft JhengHei UI", self._fs(9)), fill=th["sub"])
            return

        for li, it in enumerate(sub):
            gi = s + li
            y1 = li * 96 + 2
            y2 = y1 + ch

            if it.get("is_summary"):
                rrect(cv, 0, y1, cw, y2, 18, fill=th["summary_card"], outline=th["accent"], width=1.5)
                rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=th["accent"], outline="")
                rrect(cv, 14, y1 + 24, 52, y1 + 54, 10, fill=th["accent"], outline="")
                cv.create_text(33, y1 + 39, text="摘要", font=("Microsoft JhengHei UI", self._fs(8), "bold"), fill="white")

                sub_line = "市場情緒 · 跨市場指標 · 雙語新聞 · 區間觀察"
                if self.tab == 2:
                    added, removed, _ = self.crypto_diff
                    sub_line = f"加密情緒 · 榜單變動（+{len(added)}/-{len(removed)}）· 點擊查看摘要"

                cv.create_text(62, y1 + 27, text="即時市場與總經摘要", anchor="w", font=("Microsoft JhengHei UI", self._fs(11), "bold"), fill=th["accent"])
                cv.create_text(62, y1 + 55, text=sub_line, anchor="w", font=("Microsoft JhengHei UI", self._fs(9)), fill=th["txt"])
                continue

            rk = gi if not q_str else (gi + 1)
            sym = it["symbol"]
            lbl = it["label"]
            kind = it.get("kind", "")
            cat = it.get("cat", "")
            sub_cat = it.get("sub_cat", "")
            ticker = it.get("ticker", "")
            q = self.cache.get(sym)
            is_starred = sym in self.watchlist

            rrect(cv, 0, y1, cw, y2, 18, fill=th["card"], outline=th["border"], width=1)

            if cat == "加密貨幣":
                tkr = ticker or sym.replace("-USD", "")
                rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=th["amber"], outline="")
                photo = self.ensure_coin_photo(it)
                if photo:
                    cv.create_image(32, y1 + 39, image=photo)
                else:
                    rrect(cv, 15, y1 + 23, 49, y1 + 55, 16, fill=th["pill"], outline=th["border"])
                    cv.create_text(32, y1 + 39, text=tkr[:2], font=("Microsoft JhengHei UI", self._fs(8), "bold"), fill=th["txt"])
                sub_desc = f"{tkr} · 市值排名 #{it.get('rank', rk)}" if (self.tab == 2 and not q_str) else f"{tkr} · 加密貨幣"
            elif cat == "總經商品":
                accent_c = th["teal"] if "外匯" in sub_cat else (th["rose"] if "債" in sub_cat else th["amber"])
                tag_txt = "外匯" if "外匯" in sub_cat else ("總經" if "債" in sub_cat else "商品")
                sub_desc = f"{sym} · {sub_cat or '總經商品'}"
                rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=accent_c, outline="")
                rrect(cv, 14, y1 + 24, 48, y1 + 54, 9, fill=accent_c, outline="")
                cv.create_text(31, y1 + 39, text=tag_txt, font=("Microsoft JhengHei UI", self._fs(8), "bold"), fill="white")
            else:
                if kind == "ETF" or cat == "台股ETF":
                    accent_c = th["teal"]
                    tag_txt = f"E{max(1, rk)}" if (self.tab == 5 and not q_str) else "ETF"
                    sub_desc = f"{sym} · 台股 ETF"
                elif kind == "INDEX" or cat in ("全球指數", "台股大盤"):
                    accent_c = th["accent"]
                    tag_txt = "指數"
                    sub_desc = f"{sym} · 市場指數"
                elif kind == "STOCK" or cat == "台股個股":
                    accent_c = th["purple"]
                    tag_txt = f"#{max(1, rk - len(TW_ETFS))}" if (self.tab == 5 and not q_str) else "台股"
                    sub_desc = f"{sym} · 台股個股"
                else:
                    accent_c = th["purple"]
                    tag_txt = f"#{max(1, rk)}" if (self.tab == 4 and not q_str) else "美股"
                    sub_desc = f"{sym} · 美股科技/AI"

                rrect(cv, 0, y1 + 14, 5, y2 - 14, 3, fill=accent_c, outline="")
                rrect(cv, 14, y1 + 24, 48, y1 + 54, 9, fill=accent_c, outline="")
                cv.create_text(31, y1 + 39, text=tag_txt, font=("Microsoft JhengHei UI", self._fs(8), "bold"), fill="white")

            builtin_syms = {
                x["symbol"] for x in (MACRO_LIST + self.crypto_top100 + IDX + STK + [TW_INDEX] + TW_ETFS + TW_STOCKS)
            }
            in_cat = (sym in builtin_syms) or bool((self.custom_items.get(sym) or {}).get("in_cat", False))
            t_tab_id = int((self.custom_items.get(sym) or {}).get("target_tab", it.get("target_tab", _infer_target_tab_and_meta(sym, lbl)[0])))
            short_cat_names = {1: "總經", 2: "加密", 3: "指數", 4: "美股", 5: "台股"}
            cat_badge_label = f"✓{short_cat_names.get(t_tab_id, '分頁')}" if in_cat else f"+{short_cat_names.get(t_tab_id, '分頁')}"

            disp_lbl = lbl if len(lbl) <= 14 else (lbl[:14] + "...")
            cv.create_text(58, y1 + 27, text=disp_lbl, anchor="w", font=("Microsoft JhengHei UI", self._fs(11), "bold"), fill=th["txt"])
            cv.create_text(58, y1 + 55, text=sub_desc, anchor="w", font=("Microsoft JhengHei UI", self._fs(9)), fill=th["sub"])

            if q and q.get("ok"):
                p, pct, cur = q["price"], q["pct"], q["cur"]
                if sym in ("^TNX", "^FVX", "^TYX", "^IRX"):
                    ps = f"{p:.3f}%"
                elif sym == "TWD=X":
                    ps = f"{p:.3f} 元"
                elif cur == "TWD":
                    ps = f"NT$ {p:,.2f}" if p >= 100 else f"NT$ {p:,.3f}"
                else:
                    ps = f"{p:,.2f} {cur}" if p >= 100 else f"{p:,.4f} {cur}"
                pcs = fmt_pct_str(pct)
                pc = th["green"] if pct >= 0 else th["red"]
            else:
                ps, pcs, pc = "更新中...", "--", th["sub"]

            cv.create_text(cw - 82, y1 + 27, text=ps, anchor="e", font=("Microsoft JhengHei UI", self._fs(10), "bold"), fill=th["txt"])
            cv.create_text(cw - 82, y1 + 55, text=pcs, anchor="e", font=("Microsoft JhengHei UI", self._fs(9), "bold"), fill=pc)

            bx1, by1, bx2, by2 = cw - 75, y1 + 25, cw - 33, y1 + 53
            rrect(
                cv, bx1, by1, bx2, by2, 8,
                fill=th["summary_card"] if in_cat else th["pill"],
                outline=th["accent"] if in_cat else th["border"],
                width=1
            )
            cv.create_text(
                (bx1 + bx2) / 2, (by1 + by2) / 2,
                text=cat_badge_label,
                font=("Microsoft JhengHei UI", self._fs(8), "bold"),
                fill=th["accent"] if in_cat else th["sub"]
            )

            star_char = "★" if is_starred else "☆"
            star_col = th["star_on"] if is_starred else th["star_off"]
            cv.create_text(cw - 16, y1 + 39, text=star_char, font=("Segoe UI Symbol", 13, "bold"), fill=star_col)

    def draw_pager(self):
        th = self.t
        for w in self.pf.winfo_children():
            w.destroy()
        items = self.get_current_items()
        pgs = max(1, math.ceil(len(items) / self.per))
        s = self.page * self.per
        e = min(len(items), s + self.per)

        tk.Button(
            self.pf, text="上一頁", font=("Microsoft JhengHei UI", self._fs(10), "bold"),
            bg=th["pill"], fg=th["txt"] if self.page > 0 else th["sub"],
            bd=0, padx=14, pady=6, cursor="hand2",
            state="normal" if self.page > 0 else "disabled",
            command=self.prev_p
        ).pack(side="left")

        lbl_txt = f"第 {self.page + 1} / {pgs} 頁（{s + 1}～{e} / 共 {len(items)} 筆）" if items else "0 筆資料"
        tk.Label(
            self.pf, text=lbl_txt,
            font=("Microsoft JhengHei UI", self._fs(9), "bold"), bg=th["bg"], fg=th["sub"]
        ).pack(side="left", expand=True)

        tk.Button(
            self.pf, text="下一頁", font=("Microsoft JhengHei UI", self._fs(10), "bold"),
            bg=th["pill"], fg=th["txt"] if self.page < pgs - 1 else th["sub"],
            bd=0, padx=14, pady=6, cursor="hand2",
            state="normal" if self.page < pgs - 1 else "disabled",
            command=self.next_p
        ).pack(side="right")

    def prev_p(self):
        if self.page > 0:
            self.page -= 1
            self.draw_cards()
            self.draw_pager()

    def next_p(self):
        items = self.get_current_items()
        pgs = max(1, math.ceil(len(items) / self.per))
        if self.page < pgs - 1:
            self.page += 1
            self.draw_cards()
            self.draw_pager()

    def fetch_group(self, syms):
        rm = {}
        lk = threading.Lock()

        def wk(s):
            r = fq(s)
            with lk:
                rm[s] = r

        ts = [threading.Thread(target=wk, args=(s,), daemon=True) for s in syms]
        for t in ts:
            t.start()
        for t in ts:
            t.join(timeout=4)
        for s, r in rm.items():
            if r.get("ok"):
                self.cache[s] = r

    def batch(self):
        items = self.get_current_items()
        s = self.page * self.per
        vis_items = [
            it for it in items[s:s + self.per]
            if isinstance(it, dict) and it.get("symbol") and not it.get("is_summary") and not it.get("is_highlights_card")
        ]
        visible_syms = {it["symbol"] for it in vis_items}
        core_syms = (
            set(self.watchlist)
            | set(self.custom_items.keys())
            | {x["symbol"] for x in MACRO_LIST}
            | {TW_INDEX["symbol"]}
            | {x["symbol"] for x in TW_ETFS}
            | {"^VIX", "^TNX", "DX-Y.NYB", "^GSPC", "TWD=X", "GC=F", "CL=F"}
        )
        self.fetch_group(core_syms | visible_syms)

        if self.tab in (0, 2):
            for it in vis_items:
                if it.get("cat") == "加密貨幣":
                    self.ensure_coin_photo(it)

        if not hasattr(self, "_bg_offset"):
            self._bg_offset = 0
        bg_pool = [x["symbol"] for x in STK] + [x["symbol"] for x in TW_STOCKS] + [x["symbol"] for x in IDX]
        if bg_pool:
            chunk = bg_pool[self._bg_offset:self._bg_offset + 20]
            self._bg_offset = (self._bg_offset + 20) % len(bg_pool)
            self.fetch_group(chunk)

        self.us_sorted = sorted(STK, key=lambda x: self.cache.get(x["symbol"], {}).get("sc", 0.0), reverse=True)
        rk_etf = sorted(TW_ETFS, key=lambda x: self.cache.get(x["symbol"], {}).get("sc", 0.0), reverse=True)
        rk_stk = sorted(TW_STOCKS, key=lambda x: self.cache.get(x["symbol"], {}).get("sc", 0.0), reverse=True)
        self.tw_list = [TW_INDEX] + rk_etf + rk_stk

        now = time.strftime("%H:%M:%S")
        self.root.after(0, lambda: self.st.config(text=f"行情更新中 · 最近同步 {now}"))
        if self.tab != 6 and self.is_open:
            self.root.after(0, self.draw_cards)

    def loop(self):
        while self.rf:
            self.batch()
            time.sleep(1.5)

if __name__ == "__main__":
    MonitorV18().root.mainloop()

