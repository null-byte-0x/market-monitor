# 全球市場即時看板 | Global Market Monitor

整合 **台股、美股、加密貨幣與國際財經新聞** 的輕量級桌面監控小工具。免安裝複雜環境、開箱即用，讓投資人在第一時間掌握全球市場脈動！

A lightweight desktop widget that tracks **Taiwan Stocks, US Stocks, Cryptocurrencies, and Global Financial News** in real time. Zero complex setup—just unzip and launch!

---

## ✨ 主要特色 | Key Features

* **即時行情監控 / Real-Time Tracking**
  * 支援台股、ETF（如 0050、台積電）、美股科技巨頭與大盤指數、以及前百大加密貨幣即時報價與漲跌幅。
  * Real-time prices and percentage changes for Taiwan stocks/ETFs, US tech giants/indices, and top 100 cryptocurrencies.
* **多時間區間與視覺化 / Multi-Timeframe Overview**
  * 內建 8 大區間漲跌總覽（含 5 年走勢參考），搭配直覺的 **綠漲紅跌** 配色與淺／深色主題切換。
  * Built-in 8-timeframe performance overview (including 5-year history) with intuitive color coding and Light/Dark theme toggle.
* **國際財經快訊 / Global Financial News**
  * 內建「今日重點」新聞整理視窗，快速掌握影響市場的總經大事。
  * Built-in "Today's Highlights" news window to stay on top of market-moving macro events.
* **乾淨精簡・一鍵啟動 / Clean & One-Click Launch**
  * 所有程式與圖示皆整齊收納於 `app_files/` 資料夾中，外層僅保留啟動檔，不干擾一般使用者。
  * All core scripts and icons are neatly organized inside `app_files/`, leaving only the launcher outside for effortless use.
* **自訂與還原 / Customizable & One-Click Reset**
  * 支援動態字型縮放、分頁管理、拖曳排序與「全部重回預設」功能。
  * Supports dynamic font scaling, category management, drag-and-drop sorting, and a one-click reset button.

---

## 🚀 快速開始（使用教學）| Quick Start

### 方式一：一般使用者（推薦下載壓縮檔）
1. 前往本專案右側的 **[Releases](../../releases)** 頁面，下載最新版本的 `market-monitor-v1.0.zip`。
2. 將壓縮檔**全部解壓縮**到任意資料夾。
3. 雙擊外層的 **`點我啟動監控面板.bat`** 即可啟動！

### For English Users
1. Go to the **[Releases](../../releases)** section on the right and download the latest `market-monitor-v1.0.zip`.
2. **Extract all** files to any folder on your Windows PC.
3. Double-click **`點我啟動監控面板.bat`** to launch the monitor widget!

> **系統需求 / Requirements**：Windows 作業系統並已安裝 Python 3（內建 Tkinter，無需額外複雜安裝）。

---

## 📁 資料夾結構 | Folder Structure

```text
market-monitor/
├── 點我啟動監控面板.bat   # 一鍵啟動主程式（雙擊這裡即可）
├── 使用說明.txt           # 新手操作說明
└── app_files/            # 主程式、圖示與資源檔（一般使用者無需修改）
    ├── monitor.py
    ├── today_highlights_ui.py
    ├── crypto_daily_rank.json
    ├── ghost_icon.ico
    └── coin_icons/
