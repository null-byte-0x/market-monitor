# -*- coding: utf-8 -*-
import tkinter as tk
import datetime
import math
import json
import os

_CFG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highlights_win_cfg.json")
_BASE_W = 720
_BASE_H = 760
_RATIO = _BASE_H / _BASE_W

def _load_win_size():
    try:
        if os.path.exists(_CFG_PATH):
            with open(_CFG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            w = int(data.get("width", _BASE_W))
            w = max(560, min(1280, w))
            h = int(round(w * _RATIO))
            return w, h
    except Exception:
        pass
    return _BASE_W, _BASE_H

def _save_win_size(w, h):
    try:
        with open(_CFG_PATH, "w", encoding="utf-8") as f:
            json.dump({"width": int(w), "height": int(h)}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def _score_importance(it):
    txt = f"{it.get('zh', '')} {it.get('en', '')}".lower()
    keys = [
        "fed", "federal reserve", "rate", "inflation", "cpi", "pce",
        "boj", "yen", "tariff", "tariffs", "treasury", "yield",
        "ai", "nvidia", "semiconductor", "chip", "tsmc", "recession", "gdp",
        "聯準會", "利率", "通膨", "關稅", "公債", "殖利率", "日圓", "半導體", "晶片", "台積電"
    ]
    return sum(2 for k in keys if k in txt)

def _analyze_one(it, rank_num):
    zh = (it.get("zh") or it.get("en") or "市場焦點新聞").strip()
    en = (it.get("en") or zh).strip()
    src = (it.get("src") or "CNBC").strip()
    low = f"{zh} {en}".lower()

    bull_words = ["surge", "rally", "gain", "beat", "growth", "bull", "soar", "cut", "steady", "support", "穩健", "回升", "成長", "支撐", "上漲"]
    bear_words = ["drop", "fall", "slump", "fear", "risk", "recession", "tariff", "hike", "trouble", "疑慮", "衰退", "關稅", "緊縮", "下跌", "麻煩"]

    b_cnt = sum(1 for w in bull_words if w in low)
    s_cnt = sum(1 for w in bear_words if w in low)

    if b_cnt > s_cnt:
        stance = "偏多解讀"
        cred = min(88, 66 + b_cnt * 4)
    elif s_cnt > b_cnt:
        stance = "偏空解讀"
        cred = min(88, 65 + s_cnt * 4)
    else:
        stance = "中性觀望"
        cred = min(78, 55 + _score_importance(it) * 2)

    if any(k in low for k in ["yen", "boj", "日圓", "央行"]):
        cat_tag = "跨市場消息與政策情緒"
        plain_exp = (
            f"白話重點解釋：這則消息主要圍繞「{cat_tag}」，目前判讀傾向為【{stance}】。"
            "用簡單的話來說，就是各國央行或匯市對這件事有新的動作或說法，可能會讓匯率與市場心情跟著起伏；不用急著猜漲跌，先看這是不是只是一時的話題，還是會真的影響資金移動。"
        )
        hist_exp = "對照過往市場報導，政治或央行政策口徑若缺乏具體數據或法案落地，初期多以情緒與預期波動為主，需觀察後續是否有實質政策或資金流向跟進。"
        econ_exp = "經濟層面連動：需觀察這則訊息是否影響匯率波動、套利資金與跨境成本，或僅屬於短線話題。"
        pro_detail = (
            "【進階專業深度拆解 · 跨市場與利率／匯率傳導】\n"
            "• 資金流向與利差邏輯：留意短中長端公債殖利率差與跨幣別利差變化；若實質利差擴大或縮窄伴隨波動率上升，容易觸發槓桿部位或套利部位調整。\n"
            "• 資產敏感度分層：匯率急動通常先影響出口導向與跨境營收敏感族群，其次才傳導至指數權值與風險偏好指標；若缺乏成交量與現貨趨勢配合，單日跳動較易演變為區間震盪。\n"
            "• 後續驗證與情境推演：重點追蹤官方聲明是否轉為具體政策行動，以及下一批經濟數據公布後市場定價是否延續；若消息與後續數據背離，短線情緒回吐機率較高。"
        )
    elif any(k in low for k in ["fed", "rate", "inflation", "cpi", "yield", "treasury", "利率", "通膨", "公債", "殖利率"]):
        cat_tag = "利率、通膨與資金成本"
        plain_exp = (
            f"白話重點解釋：這則消息主要圍繞「{cat_tag}」，目前判讀傾向為【{stance}】。"
            "用簡單的話來說，物價和借錢成本就像市場的呼吸節奏，大家都在猜接下來利息會怎麼走；先看市場情緒是不是太緊張或太樂觀，再決定要不要調整自己的觀察名單。"
        )
        hist_exp = "對照過往投資市場與報導，利率與通膨預期牽動折現率與估值，市場常在數據公布前後提前反應，需留意後續就業與通膨數據是否延續。"
        econ_exp = "經濟層面連動：觀察公債殖利率與美元走勢變化，評估對科技股估值與風險資產的影響。"
        pro_detail = (
            "【進階專業深度拆解 · 利率曲線、折現率與估值敏感度】\n"
            "• 折現率與金融條件：通膨預期與利率路徑變動會直接牽動無風險利率與實質利率水準，進而影響長天期現金流資產（如高估值成長股、科技股）的估值倍數。\n"
            "• 預期差而非單一數字：市場價格往往已包含一定程度的利率與通膨預期，真正引發趨勢波動的常是「公布值與市場共識的落差」以及官員談話對後續路徑的暗示。\n"
            "• 後續驗證與情境推演：建議同步觀察殖利率曲線斜率、美元指數與核心通膨分項；若通膨黏性高於預期且金融條件收緊，高估值板塊波動度通常會放大。"
        )
    elif any(k in low for k in ["ai", "chip", "semiconductor", "nvidia", "tsmc", "晶片", "半導體", "台積電"]):
        cat_tag = "科技與半導體供應鏈"
        plain_exp = (
            f"白話重點解釋：這則消息主要圍繞「{cat_tag}」，目前判讀傾向為【{stance}】。"
            "用簡單的話來說，就是 AI 與晶片產業有沒有新進展或新變數；這類消息熱度高、起伏也快，先看有沒有實際訂單或業績支撐，別只看標題衝動決定。"
        )
        hist_exp = "對照先前產業報導，AI 與晶片題材短線消息多、波動較快，中長線仍須回到實際資本支出、訂單能見度與獲利兌現。"
        econ_exp = "經濟層面連動：留意上下游供應鏈拉貨節奏與美台科技權值股量能是否同步。"
        pro_detail = (
            "【進階專業深度拆解 · 資本支出週期、供應鏈瓶頸與基本面驗證】\n"
            "• 預期先行與基本面兌現：半導體與 AI 供應鏈常受題材與 CapEx（資本支出）展望驅動，但股價續航力最終仍取決於終端需求、良率／產能爬坡與實際營收獲利是否跟上。\n"
            "• 產業鏈上下游對照：觀察上游設備／材料、中游晶圓代工與封測、下游系統與雲端客戶的訊息是否彼此印證，避免單一傳聞造成過度定價。\n"
            "• 後續驗證與情境推演：留意財報季指引、客戶拉貨節奏與指數權值成交比重；若利多兌現後量能萎縮或利空未擴大，需防範短線高檔震盪。"
        )
    else:
        cat_tag = "總經與市場動態"
        plain_exp = (
            f"白話重點解釋：這則消息主要圍繞「{cat_tag}」，目前判讀傾向為【{stance}】。"
            "用簡單的話來說，就是市場今天出現了一條值得留意的消息，先看它會不會影響大家對景氣或投資的信心，再慢慢觀察接下來幾天市場怎麼走。"
        )
        hist_exp = "對照過往市場報導，單一市場消息初期多反映情緒與預期落差，需搭配後續數據與資金流向驗證。"
        econ_exp = "經濟層面連動：需觀察這則訊息是否影響通膨預期、貿易與產業成本，或僅屬於短線話題。"
        pro_detail = (
            "【進階專業深度拆解 · 敘事強度、跨市場共振與風險控管】\n"
            "• 敘事持續性評估：區分「結構性趨勢變化」與「短期事件／情緒催化」；若跨資產價格（股、債、匯、原物料）未出現一致方向確認，多數屬於階段性波動。\n"
            "• 部位與波動度管理：消息面密集時，隱含波動率與日內振幅容易擴大，控制單一部位曝險與預設停損／停利規則比猜測短線高低點更關鍵。\n"
            "• 後續驗證與情境推演：持續追蹤後續同主題報導是否出現量級放大或官方數據確認，作為調整觀察權重與倉位節奏的依據。"
        )

    return {
        "rank": rank_num,
        "zh": zh,
        "en": en,
        "src": src,
        "stance": stance,
        "b_cnt": b_cnt,
        "s_cnt": s_cnt,
        "cred": cred,
        "cat_tag": cat_tag,
        "plain_exp": plain_exp,
        "hist_exp": hist_exp,
        "econ_exp": econ_exp,
        "pro_detail": pro_detail,
    }

def _compute_aligned_pos(root, pw, ph, anchor_x=None, anchor_y=None, panel_w=448):
    rx, ry, rw, rh = anchor_x, anchor_y, panel_w, ph
    try:
        root.update_idletasks()
        if root.winfo_exists():
            grx = root.winfo_rootx()
            gry = root.winfo_rooty()
            grw = root.winfo_width()
            grh = root.winfo_height()
            if grw > 100 and grh > 100:
                rx, ry, rw, rh = grx, gry, grw, grh
    except Exception:
        pass

    if rx is not None and ry is not None:
        wx = max(6, int(rx - pw - 6))
        if rh and rh > 200:
            wy = max(6, int(ry + rh - ph))
        else:
            wy = max(6, int(ry))
    else:
        wx, wy = 60, 40
    return wx, wy

def open_today_highlights_window(root, news_pool, anchor_x=None, anchor_y=None, panel_w=448):
    raw_items = [x for x in (news_pool or []) if isinstance(x, dict) and not x.get("is_highlights_card")]
    ranked_raw = sorted(raw_items, key=_score_importance, reverse=True)[:50]
    analyzed = [_analyze_one(it, idx + 1) for idx, it in enumerate(ranked_raw)]

    init_w, init_h = _load_win_size()
    init_x, init_y = _compute_aligned_pos(root, init_w, init_h, anchor_x, anchor_y, panel_w)

    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.attributes("-alpha", 0.98)
    win.geometry(f"{init_w}x{init_h}+{init_x}+{init_y}")

    bg_c = "#EEF2FF"
    hdr_c = "#DCE4FF"
    card_c = "#FFFFFF"
    sel_c = "#DBEAFE"
    border_c = "#C7D2FE"
    txt_c = "#1E1B4B"
    sub_c = "#475569"
    blue_c = "#2563EB"
    purple_c = "#7C3AED"
    teal_c = "#0D9488"
    rose_c = "#E11D48"
    green_c = "#059669"

    win.configure(bg=bg_c, highlightbackground=border_c, highlightthickness=1)

    state = {
        "fs": max(10, min(18, int(round(10 * (init_w / _BASE_W))))),
        "sel_idx": 0,
        "page": 0,
        "per": 5,
        "w": init_w,
        "h": init_h,
        "x": init_x,
        "y": init_y,
        "mode": "drag",
        "sx": 0,
        "sy": 0,
        "ox": init_x,
        "oy": init_y,
        "ow": init_w,
        "oh": init_h,
    }

    tip = tk.Toplevel(win)
    tip.withdraw()
    tip.overrideredirect(True)
    tip.attributes("-topmost", True)
    tip_lbl = tk.Label(
        tip, text="", font=("Microsoft JhengHei UI", 9, "bold"),
        bg="#1E1B4B", fg="#FFFFFF", padx=10, pady=4
    )
    tip_lbl.pack()

    def show_tip(ev, msg):
        try:
            tip_lbl.config(text=msg)
            x = ev.widget.winfo_rootx()
            y = ev.widget.winfo_rooty() + ev.widget.winfo_height() + 4
            tip.geometry(f"+{x}+{y}")
            tip.deiconify()
            tip.lift()
        except Exception:
            pass

    def hide_tip(ev=None):
        try:
            if tip.winfo_exists():
                tip.withdraw()
        except Exception:
            pass

    def bind_tip(w, msg):
        w.bind("<Enter>", lambda e, m=msg: show_tip(e, m))
        w.bind("<Leave>", hide_tip)

    top = tk.Frame(win, bg=hdr_c, padx=16, pady=10, cursor="fleur")
    top.pack(fill="x")

    title_lbl = tk.Label(
        top, text="🔥 今日重點｜新聞拆解 · 過往對照 · AI 與專家意見",
        font=("Microsoft JhengHei UI", 11, "bold"), bg=hdr_c, fg=txt_c, cursor="fleur"
    )
    title_lbl.pack(side="left")

    b_close = tk.Button(
        top, text="✕", font=("Microsoft JhengHei UI", 9, "bold"),
        bg=rose_c, fg="#FFFFFF", bd=0, padx=9, pady=3, cursor="hand2",
        command=lambda: (hide_tip(), win.destroy())
    )
    b_close.pack(side="right", padx=(5, 0))
    bind_tip(b_close, "關閉視窗")

    b_min = tk.Button(
        top, text="—", font=("Microsoft JhengHei UI", 9, "bold"),
        bg="#CBD5E1", fg=txt_c, bd=0, padx=9, pady=3, cursor="hand2",
        command=lambda: (hide_tip(), win.withdraw())
    )
    b_min.pack(side="right", padx=(5, 0))
    bind_tip(b_min, "收回視窗")

    b_ap = tk.Button(
        top, text="A+", font=("Microsoft JhengHei UI", 9, "bold"),
        bg="#FFFFFF", fg=blue_c, bd=0, padx=8, pady=3, cursor="hand2"
    )
    b_ap.pack(side="right", padx=(5, 0))
    bind_tip(b_ap, "等比放大視窗與字型")

    fs_badge = tk.Label(top, text=f"{state['fs']}pt", font=("Microsoft JhengHei UI", 8, "bold"), bg=hdr_c, fg=purple_c)
    fs_badge.pack(side="right", padx=(4, 0))

    b_am = tk.Button(
        top, text="A-", font=("Microsoft JhengHei UI", 9, "bold"),
        bg="#FFFFFF", fg=blue_c, bd=0, padx=8, pady=3, cursor="hand2"
    )
    b_am.pack(side="right", padx=(5, 0))
    bind_tip(b_am, "等比縮小視窗與字型")

    def apply_proportional_scale(scale_factor, fs_delta):
        new_w = max(560, min(1280, int(round(state["w"] * scale_factor))))
        new_h = max(590, min(1350, int(round(new_w * _RATIO))))
        nx, ny = _compute_aligned_pos(root, new_w, new_h, anchor_x, anchor_y, panel_w)
        state["w"], state["h"], state["x"], state["y"] = new_w, new_h, nx, ny
        state["fs"] = max(8, min(20, state["fs"] + fs_delta))
        fs_badge.config(text=f"{state['fs']}pt")
        win.geometry(f"{new_w}x{new_h}+{nx}+{ny}")
        _save_win_size(new_w, new_h)
        render_analysis(state["sel_idx"])

    b_ap.config(command=lambda: apply_proportional_scale(1.12, 1))
    b_am.config(command=lambda: apply_proportional_scale(0.90, -1))

    def start_drag(e):
        state["mode"] = "drag"
        state["sx"], state["sy"] = e.x_root, e.y_root
        state["ox"], state["oy"] = win.winfo_x(), win.winfo_y()

    def do_drag(e):
        if state["mode"] != "drag":
            return
        nx = state["ox"] + (e.x_root - state["sx"])
        ny = state["oy"] + (e.y_root - state["sy"])
        state["x"], state["y"] = nx, ny
        win.geometry(f"{state['w']}x{state['h']}+{nx}+{ny}")

    for dw in (top, title_lbl):
        dw.bind("<ButtonPress-1>", start_drag)
        dw.bind("<B1-Motion>", do_drag)

    edge_grip = tk.Frame(win, bg=hdr_c, height=8, cursor="sb_v_double_arrow")
    edge_grip.pack(side="bottom", fill="x")
    bind_tip(edge_grip, "拖曳底部邊緣調整高度")

    def _begin_resize(ev, r_mode):
        state["mode"] = r_mode
        state["sx"], state["sy"] = ev.x_root, ev.y_root
        state["ox"], state["oy"] = win.winfo_x(), win.winfo_y()
        state["ow"], state["oh"] = win.winfo_width(), win.winfo_height()

    def _move_resize(ev):
        m = state["mode"]
        if not m.startswith("resize_"):
            return
        dx = ev.x_root - state["sx"]
        dy = ev.y_root - state["sy"]
        nw, nh, nx, ny = state["ow"], state["oh"], state["ox"], state["oy"]
        if "e" in m:
            nw = max(560, min(1280, state["ow"] + dx))
        if "w" in m:
            cand_w = max(560, min(1280, state["ow"] - dx))
            nx = state["ox"] + (state["ow"] - cand_w)
            nw = cand_w
        if "s" in m:
            nh = max(520, min(1350, state["oh"] + dy))
        state["w"], state["h"], state["x"], state["y"] = nw, nh, nx, ny
        win.geometry(f"{nw}x{nh}+{nx}+{ny}")

    def _end_resize(ev=None):
        if state["mode"].startswith("resize_"):
            _save_win_size(state["w"], state["h"])
        state["mode"] = "drag"

    edge_grip.bind("<ButtonPress-1>", lambda e: _begin_resize(e, "resize_s"))
    edge_grip.bind("<B1-Motion>", _move_resize)
    edge_grip.bind("<ButtonRelease-1>", _end_resize)

    def _win_motion(ev):
        try:
            w = win.winfo_width()
            h = win.winfo_height()
            x, y = ev.x, ev.y
            margin = 8
            if x >= w - margin and y >= h - margin:
                win.config(cursor="size_nw_se")
            elif x <= margin and y >= h - margin:
                win.config(cursor="size_ne_sw")
            elif x >= w - margin or x <= margin:
                win.config(cursor="sb_h_double_arrow")
            elif y >= h - margin:
                win.config(cursor="sb_v_double_arrow")
            else:
                win.config(cursor="")
        except Exception:
            pass

    def _win_press(ev):
        try:
            w = win.winfo_width()
            h = win.winfo_height()
            x, y = ev.x, ev.y
            margin = 8
            if x >= w - margin and y >= h - margin:
                _begin_resize(ev, "resize_se")
            elif x <= margin and y >= h - margin:
                _begin_resize(ev, "resize_sw")
            elif x >= w - margin:
                _begin_resize(ev, "resize_e")
            elif x <= margin:
                _begin_resize(ev, "resize_w")
            elif y >= h - margin:
                _begin_resize(ev, "resize_s")
        except Exception:
            pass

    win.bind("<Motion>", _win_motion)
    win.bind("<ButtonPress-1>", _win_press)
    win.bind("<B1-Motion>", _move_resize)
    win.bind("<ButtonRelease-1>", _end_resize)

    now_s = datetime.datetime.now().strftime("%Y/%m/%d %H:%M")
    tk.Label(
        win,
        text=f"更新時間：{now_s} · 今日精選 {len(analyzed)} 則重要新聞（上限 50 則，不硬湊）· 點擊任一則查看完整分析，最底層附 AI 與專家意見",
        font=("Microsoft JhengHei UI", 8), bg=bg_c, fg=sub_c, anchor="w", padx=16, pady=6
    ).pack(fill="x")

    list_lf = tk.LabelFrame(
        win, text=" 1. 今日主要新聞（點一下即可分析 · 支援分頁與滑鼠滾輪翻頁） ",
        font=("Microsoft JhengHei UI", 9, "bold"), bg=bg_c, fg=blue_c, padx=10, pady=6
    )
    list_lf.pack(fill="x", padx=16, pady=(0, 6))

    rows_holder = tk.Frame(list_lf, bg=bg_c)
    rows_holder.pack(fill="x")

    pager_row = tk.Frame(list_lf, bg=bg_c)
    pager_row.pack(fill="x", pady=(6, 0))

    btn_prev = tk.Button(
        pager_row, text="上一頁", font=("Microsoft JhengHei UI", 8, "bold"),
        bg=hdr_c, fg=txt_c, bd=0, padx=10, pady=3, cursor="hand2"
    )
    btn_prev.pack(side="left")

    page_lbl = tk.Label(
        pager_row, text="", font=("Microsoft JhengHei UI", 8, "bold"),
        bg=bg_c, fg=sub_c
    )
    page_lbl.pack(side="left", expand=True)

    btn_next = tk.Button(
        pager_row, text="下一頁", font=("Microsoft JhengHei UI", 8, "bold"),
        bg=hdr_c, fg=txt_c, bd=0, padx=10, pady=3, cursor="hand2"
    )
    btn_next.pack(side="right")

    body_lf = tk.LabelFrame(
        win, text=" 新聞深度分析與 AI 專家總結（白話解釋 ＋ 進階專業拆解） ",
        font=("Microsoft JhengHei UI", 9, "bold"), bg=bg_c, fg=purple_c, padx=10, pady=6
    )
    body_lf.pack(fill="both", expand=True, padx=16, pady=(0, 10))

    body_txt = tk.Text(
        body_lf, wrap="word", font=("Microsoft JhengHei UI", state["fs"]),
        bg=card_c, fg=txt_c, bd=1, relief="solid", padx=14, pady=12, state="disabled"
    )
    body_sb = tk.Scrollbar(body_lf, orient="vertical", command=body_txt.yview)
    body_txt.configure(yscrollcommand=body_sb.set)
    body_sb.pack(side="right", fill="y")
    body_txt.pack(side="left", fill="both", expand=True)

    def _body_wheel(ev):
        body_txt.yview_scroll(-2 if ev.delta > 0 else 2, "units")
        return "break"

    for bw in (body_lf, body_txt):
        bw.bind("<MouseWheel>", _body_wheel)

    def _list_wheel(ev):
        total_pgs = max(1, math.ceil(len(analyzed) / state["per"]))
        if ev.delta < 0 and state["page"] < total_pgs - 1:
            state["page"] += 1
            render_page()
        elif ev.delta > 0 and state["page"] > 0:
            state["page"] -= 1
            render_page()
        return "break"

    list_lf.bind("<MouseWheel>", _list_wheel)
    rows_holder.bind("<MouseWheel>", _list_wheel)
    pager_row.bind("<MouseWheel>", _list_wheel)

    def configure_body_tags():
        fs = state["fs"]
        body_txt.tag_configure("sec_h", font=("Microsoft JhengHei UI", fs + 1, "bold"), foreground=blue_c, spacing1=4, spacing3=4)
        body_txt.tag_configure("lbl", font=("Microsoft JhengHei UI", fs, "bold"), foreground=purple_c)
        body_txt.tag_configure("body", font=("Microsoft JhengHei UI", fs), foreground=txt_c)
        body_txt.tag_configure("plain_h", font=("Microsoft JhengHei UI", fs + 1, "bold"), foreground=teal_c, spacing1=4, spacing3=3)
        body_txt.tag_configure("plain_b", font=("Microsoft JhengHei UI", fs), foreground=txt_c)
        body_txt.tag_configure("teal_b", font=("Microsoft JhengHei UI", fs, "bold"), foreground=teal_c)
        body_txt.tag_configure("green_b", font=("Microsoft JhengHei UI", fs, "bold"), foreground=green_c)
        body_txt.tag_configure("rose_b", font=("Microsoft JhengHei UI", fs, "bold"), foreground=rose_c)
        body_txt.tag_configure("pro_h", font=("Microsoft JhengHei UI", fs + 1, "bold"), foreground=blue_c, spacing1=6, spacing3=4)
        body_txt.tag_configure("ai_h", font=("Microsoft JhengHei UI", fs + 1, "bold"), foreground=rose_c, spacing1=6, spacing3=4)

    def render_analysis(idx):
        state["sel_idx"] = idx
        body_txt.config(state="normal")
        body_txt.delete("1.0", tk.END)
        configure_body_tags()

        if not analyzed:
            body_txt.insert(tk.END, "目前尚未取得新聞資料，請稍後再試。", "body")
            body_txt.config(state="disabled")
            return

        cur = analyzed[idx]
        stance_tag = "green_b" if "偏多" in cur["stance"] else ("rose_b" if "偏空" in cur["stance"] else "teal_b")

        body_txt.insert(tk.END, "1. 單則新聞深度分析（過往報導／經濟對照／可信度）\n", "sec_h")
        body_txt.insert(tk.END, f"【第 {cur['rank']} 則｜{cur['cat_tag']}】\n", "lbl")
        body_txt.insert(tk.END, "• 中文／顯示標題：", "lbl")
        body_txt.insert(tk.END, f"{cur['zh']}\n", "teal_b")
        body_txt.insert(tk.END, "• 英文原文：", "lbl")
        body_txt.insert(tk.END, f"{cur['en']}\n", "body")
        body_txt.insert(tk.END, "• 報導來源：", "lbl")
        body_txt.insert(tk.END, f"{cur['src']}\n", "body")
        body_txt.insert(tk.END, "• 多空解讀：", "lbl")
        body_txt.insert(tk.END, f"{cur['stance']}（偏多線索 {cur['b_cnt']} 項 ／ 偏空線索 {cur['s_cnt']} 項）\n", stance_tag)
        body_txt.insert(tk.END, "• 新聞可信度估計：", "lbl")
        body_txt.insert(tk.END, f"{cur['cred']}%\n\n", "green_b")

        body_txt.insert(tk.END, "💡 白話重點解釋\n", "plain_h")
        body_txt.insert(tk.END, f"{cur['plain_exp']}\n\n", "plain_b")

        body_txt.insert(tk.END, "• 對照過往報導與歷史經驗：", "lbl")
        body_txt.insert(tk.END, f"{cur['hist_exp']}\n\n", "body")
        body_txt.insert(tk.END, "• 對照經濟與盤面脈絡：", "lbl")
        body_txt.insert(tk.END, f"{cur['econ_exp']}\n\n", "body")

        body_txt.insert(tk.END, "🔬 進階專業深度拆解（資金傳導 · 資產敏感度 · 事件驗證）\n", "pro_h")
        body_txt.insert(tk.END, f"{cur['pro_detail']}\n\n", "body")

        top5 = analyzed[:5]
        bull_n = sum(1 for x in top5 if "偏多" in x["stance"])
        bear_n = sum(1 for x in top5 if "偏空" in x["stance"])
        neu_n = len(top5) - bull_n - bear_n
        avg_cred = int(round(sum(x["cred"] for x in top5) / len(top5))) if top5 else 0

        body_txt.insert(tk.END, "2. 最底層總結：AI 與專家意見看今日重點\n", "ai_h")
        body_txt.insert(tk.END, "🤖 AI 與專家意見看今日重點\n", "lbl")
        body_txt.insert(
            tk.END,
            f"• 今日前 {len(top5)} 則焦點統計：偏多 {bull_n} 則 ／ 偏空 {bear_n} 則 ／ 中性 {neu_n} 則 ｜ 今日焦點平均可信度：{avg_cred}%\n",
            "teal_b"
        )
        body_txt.insert(
            tk.END,
            f"• 目前點閱第 {cur['rank']} 則（{cur['cat_tag']}，可信度 {cur['cred']}%）：傾向【{cur['stance']}】。\n",
            stance_tag
        )
        body_txt.insert(
            tk.END,
            "• AI 綜合研判：把今天頭條放回過往通膨、利率與市場報導脈絡來看，單日新聞標題情緒容易放大短線波動，建議搭配後續官方數據與盤面量能一起驗證。\n",
            "body"
        )
        body_txt.insert(
            tk.END,
            "• 專家實務視角：專家看今日重點時，通常先分清「是確定公布的經濟數據，還是官員談話／市場預期／本國說法」，對照過往類似事件，消息剛出來時容易出現情緒追高殺低，控制倉位與停利停損比猜測單日漲跌更重要。\n",
            "body"
        )

        body_txt.config(state="disabled")

    def render_page():
        for w_child in rows_holder.winfo_children():
            w_child.destroy()

        total = len(analyzed)
        per = state["per"]
        pgs = max(1, math.ceil(total / per))
        state["page"] = max(0, min(pgs - 1, state["page"]))
        s = state["page"] * per
        e = min(total, s + per)
        sub = analyzed[s:e]

        row_accents = [blue_c, teal_c, purple_c, "#D97706", rose_c]

        for i, item in enumerate(sub):
            g_idx = s + i
            is_sel = (g_idx == state["sel_idx"])
            ac = row_accents[i % len(row_accents)]
            rf = tk.Frame(
                rows_holder,
                bg=sel_c if is_sel else card_c,
                highlightbackground=ac if is_sel else border_c,
                highlightthickness=2 if is_sel else 1,
                padx=10, pady=6, cursor="hand2"
            )
            rf.pack(fill="x", pady=2)

            tag_lbl = tk.Label(
                rf, text=f"#{item['rank']}", font=("Microsoft JhengHei UI", 8, "bold"),
                bg=ac, fg="#FFFFFF", padx=6, pady=2, cursor="hand2"
            )
            tag_lbl.pack(side="left", padx=(0, 8))

            st_color = green_c if "偏多" in item["stance"] else (rose_c if "偏空" in item["stance"] else sub_c)
            meta_lbl = tk.Label(
                rf, text=f"[{item['stance']}｜可信度 {item['cred']}%]",
                font=("Microsoft JhengHei UI", 8, "bold"),
                bg=sel_c if is_sel else card_c, fg=st_color, cursor="hand2"
            )
            meta_lbl.pack(side="right", padx=(6, 0))

            title_t = tk.Label(
                rf, text=item["zh"],
                font=("Microsoft JhengHei UI", 9, "bold" if is_sel else "normal"),
                bg=sel_c if is_sel else card_c, fg=txt_c, anchor="w", cursor="hand2"
            )
            title_t.pack(side="left", fill="x", expand=True)

            def _pick(ev, idx_c=g_idx):
                render_analysis(idx_c)
                render_page()

            for sub_w in (rf, tag_lbl, meta_lbl, title_t):
                sub_w.bind("<Button-1>", _pick)
                sub_w.bind("<MouseWheel>", _list_wheel)

        if total > 0:
            page_lbl.config(text=f"第 {state['page'] + 1} / {pgs} 頁（{s + 1} ～ {e} / 共 {total} 筆）")
        else:
            page_lbl.config(text="目前尚無新聞資料")

        btn_prev.config(state="normal" if state["page"] > 0 else "disabled")
        btn_next.config(state="normal" if state["page"] < pgs - 1 else "disabled")

    def go_prev():
        if state["page"] > 0:
            state["page"] -= 1
            render_page()

    def go_next():
        pgs = max(1, math.ceil(len(analyzed) / state["per"]))
        if state["page"] < pgs - 1:
            state["page"] += 1
            render_page()

    btn_prev.config(command=go_prev)
    btn_next.config(command=go_next)

    b_ap.config(command=lambda: apply_proportional_scale(1.12, 1))
    b_am.config(command=lambda: apply_proportional_scale(0.90, -1))

    render_page()
    render_analysis(0)
    win.bind("<Destroy>", lambda e: hide_tip())
