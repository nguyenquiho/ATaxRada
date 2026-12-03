#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tax & Accounting Law Radar - Manager Edition
High-Performance Local Web Application for Monitoring Draft Laws & Decrees on Taxation & Accounting.
"""

import os
import sys
import json
import re
import time
import difflib
import sqlite3
import threading
import webbrowser
import subprocess
import urllib.parse
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

# Ensure standard output supports UTF-8 on Windows consoles
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

import requests
import urllib3
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, render_template_string

# Disable insecure HTTPS warnings for certain Vietnamese government portals
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Determine working directory: default to D:\TaxRadar when running as standalone EXE
def get_app_directory():
    if getattr(sys, 'frozen', False):
        target = r"D:\TaxRadar"
        try:
            drive = os.path.splitdrive(target)[0]
            if not os.path.exists(drive + "\\") and not os.path.exists(drive):
                target = r"C:\TaxRadar"
            os.makedirs(target, exist_ok=True)
            return target
        except Exception:
            return os.path.dirname(sys.executable)
    else:
        # Development mode: use current workspace
        return os.path.dirname(os.path.abspath(__file__))

def setup_auto_installation(target_dir):
    """When running as EXE outside target_dir, auto-copy to target_dir and create Desktop shortcut"""
    if not getattr(sys, 'frozen', False):
        return

    try:
        current_exe = os.path.abspath(sys.executable)
        exe_filename = os.path.basename(current_exe)
        target_exe = os.path.abspath(os.path.join(target_dir, exe_filename))

        # 1. If currently executed from another directory (Downloads, Desktop, USB), copy to D:\TaxRadar
        if current_exe.lower() != target_exe.lower():
            import shutil
            os.makedirs(target_dir, exist_ok=True)
            try:
                shutil.copy2(current_exe, target_exe)
            except Exception:
                pass

            # Also migrate database and icon if found alongside the original exe
            cur_db = os.path.join(os.path.dirname(current_exe), "tax_radar_data.db")
            tar_db = os.path.join(target_dir, "tax_radar_data.db")
            if os.path.exists(cur_db) and not os.path.exists(tar_db):
                try:
                    shutil.copy2(cur_db, tar_db)
                except Exception:
                    pass

            cur_ico = os.path.join(os.path.dirname(current_exe), "app_icon.ico")
            tar_ico = os.path.join(target_dir, "app_icon.ico")
            if os.path.exists(cur_ico) and not os.path.exists(tar_ico):
                try:
                    shutil.copy2(cur_ico, tar_ico)
                except Exception:
                    pass

        # 2. Automatically create Desktop shortcut for the user (supports OneDrive & custom Desktops)
        ps_cmd = (
            f'$desktop = [Environment]::GetFolderPath("Desktop"); '
            f'$shortcutPath = Join-Path $desktop "ATaxRadar.lnk"; '
            f'if (-not (Test-Path $shortcutPath)) {{ '
            f'  $WshShell = New-Object -ComObject WScript.Shell; '
            f'  $Shortcut = $WshShell.CreateShortcut($shortcutPath); '
            f'  $Shortcut.TargetPath = "{target_exe}"; '
            f'  $Shortcut.WorkingDirectory = "{target_dir}"; '
            f'  $Shortcut.IconLocation = "{target_exe},0"; '
            f'  $Shortcut.Description = "ATaxRadar - Accounting & Tax Law Radar"; '
            f'  $Shortcut.Save(); '
            f'}}'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=5)
    except Exception:
        pass

BASE_DIR = get_app_directory()
DB_PATH = os.path.join(BASE_DIR, 'tax_radar_data.db')
CLOUDFLARED_PATH = os.path.join(BASE_DIR, 'cloudflared.exe')
CLOUDFLARED_DOWNLOAD_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False

# Global state for Network Mode & Cloudflare Tunnel
tunnel_lock = threading.Lock()
tunnel_process = None
tunnel_mode = "localhost" # "localhost" or "cloudflare"
tunnel_url = None
tunnel_status = "stopped" # "stopped", "downloading", "starting", "running", "error"
tunnel_error = None

# Global state for Background Scans
scan_lock = threading.Lock()
is_scanning = False
scan_progress = {"current": 0, "total": 0, "source_name": "", "message": ""}

# Default 8 Official Sources (Optimized high-speed & verified URLs)
DEFAULT_SOURCES = [
    {
        "name": "Chính Phủ - Dự thảo Online",
        "url": "https://chinhphu.vn/du-thao-vbqppl",
        "category": "Cơ quan Nhà nước",
        "keywords": "thuế, kế toán, hóa đơn, tài chính, doanh nghiệp, quản lý thuế, đầu tư"
    },
    {
        "name": "Bộ Tài Chính - Cổng TTĐT & Dự thảo",
        "url": "https://mof.gov.vn/webcenter/portal/btc/r/cd/dtvb",
        "category": "Cơ quan Nhà nước",
        "keywords": "dự thảo, thuế, kế toán, thông tư, nghị định, hóa đơn, phí, lệ phí"
    },
    {
        "name": "Tổng Cục Thuế - Văn bản & Tin mới",
        "url": "https://www.gdt.gov.vn/wps/portal/home/documents",
        "category": "Cơ quan Nhà nước",
        "keywords": "công văn, hướng dẫn, thuế, kê khai, hoàn thuế, thanh tra, quyết toán"
    },
    {
        "name": "VCCI - Dự thảo Pháp luật Doanh nghiệp",
        "url": "https://vibonline.com.vn/du-thao",
        "category": "Hiệp hội / VCCI",
        "keywords": "thuế, tài chính, kế toán, kiểm toán, chi phí hợp lý, khấu trừ"
    },
    {
        "name": "LuatVietnam - Văn bản Thuế & Kế toán",
        "url": "https://luatvietnam.vn/thue-phi-le-phi-15-f1.html",
        "category": "Nền tảng Pháp lý",
        "keywords": "thông tư, nghị định, điểm mới, dự thảo, kế toán, thuế giá trị gia tăng, thuế thu nhập"
    },
    {
        "name": "Thư Viện Pháp Luật - Thuế & Lệ phí mới",
        "url": "https://thuvienphapluat.vn/van-ban-moi/van-ban-thue-phi-le-phi",
        "category": "Nền tảng Pháp lý",
        "keywords": "kế toán, thuế, hóa đơn, báo cáo tài chính, chuẩn mực, chứng từ"
    },
    {
        "name": "Thời báo Tài chính Việt Nam - Thuế",
        "url": "https://thoibaotaichinhvietnam.vn/thue-hai-quan",
        "category": "Báo chí / Phân tích",
        "keywords": "dự thảo, sửa đổi, chính sách thuế, kế toán, hải quan, chống gian lận"
    },
    {
        "name": "KPMG Vietnam - Tax & Business Insights",
        "url": "https://kpmg.com/vn/vi/home/insights.html",
        "category": "Big4 / Quản trị",
        "keywords": "tax, thuế, nghị định, thông tư, alert, cập nhật, chuyển giá, beps, fdi"
    }
]

# --------------------------------------------------------------------------
# DATABASE INITIALIZATION & HELPERS
# --------------------------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                category TEXT NOT NULL,
                keywords TEXT NOT NULL,
                last_scanned TEXT,
                last_status TEXT,
                last_items_count INTEGER DEFAULT 0,
                last_links_json TEXT DEFAULT '[]',
                created_at TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER,
                source_name TEXT,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                matched_keywords TEXT,
                post_date TEXT,
                post_date_iso TEXT,
                is_read INTEGER DEFAULT 0,
                found_at TEXT NOT NULL
            )
        ''')
        try:
            cursor.execute("ALTER TABLE alerts ADD COLUMN post_date TEXT")
        except Exception:
            pass
        try:
            cursor.execute("ALTER TABLE alerts ADD COLUMN post_date_iso TEXT")
        except Exception:
            pass

        # Backfill post_date & post_date_iso cho các bản ghi cũ chưa có cột ISO
        try:
            cursor.execute("SELECT id, title, url, post_date FROM alerts WHERE post_date_iso IS NULL OR post_date_iso = ''")
            rows_to_fix = cursor.fetchall()
            for r in rows_to_fix:
                src_text = f"{r['post_date'] or ''} {r['title'] or ''}"
                parsed = parse_item_date(src_text, href=r['url'] or '')
                if parsed:
                    cursor.execute(
                        "UPDATE alerts SET post_date = ?, post_date_iso = ? WHERE id = ?",
                        (parsed[3], parsed[4], r['id'])
                    )
            if rows_to_fix:
                conn.commit()
        except Exception:
            pass

        # Tự động dọn dẹp các bản ghi trùng lặp nội dung (deduplication) nếu có từ trước
        try:
            cursor.execute('''
                DELETE FROM alerts 
                WHERE id NOT IN (
                    SELECT MIN(id) 
                    FROM alerts 
                    GROUP BY trim(lower(title))
                )
            ''')
            conn.commit()
        except Exception:
            pass
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER,
                source_name TEXT,
                scanned_at TEXT NOT NULL,
                added_count INTEGER DEFAULT 0,
                removed_count INTEGER DEFAULT 0,
                diff_html TEXT,
                added_items_json TEXT DEFAULT '[]',
                removed_items_json TEXT DEFAULT '[]'
            )
        ''')
        conn.commit()

        # Seed initial sources if table is empty
        cursor.execute("SELECT COUNT(*) AS count FROM sources")
        if cursor.fetchone()['count'] == 0:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for s in DEFAULT_SOURCES:
                cursor.execute('''
                    INSERT INTO sources (name, url, category, keywords, created_at, last_status)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (s['name'], s['url'], s['category'], s['keywords'], now_str, 'Chưa quét'))
            conn.commit()

# --------------------------------------------------------------------------
# CLOUDFLARE TUNNEL CONTROLLER
# --------------------------------------------------------------------------
def download_cloudflared_worker():
    global tunnel_status, tunnel_error
    try:
        tunnel_status = "downloading"
        tunnel_error = None
        req = requests.get(CLOUDFLARED_DOWNLOAD_URL, stream=True, timeout=60)
        req.raise_for_status()
        temp_path = CLOUDFLARED_PATH + ".download"
        with open(temp_path, "wb") as f:
            for chunk in req.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
        if os.path.exists(CLOUDFLARED_PATH):
            try:
                os.remove(CLOUDFLARED_PATH)
            except Exception:
                pass
        os.rename(temp_path, CLOUDFLARED_PATH)
        start_cloudflared_process()
    except Exception as e:
        tunnel_status = "error"
        tunnel_error = f"Lỗi tải cloudflared: {str(e)}"

def read_tunnel_output(proc):
    global tunnel_url, tunnel_status, tunnel_error
    url_pattern = re.compile(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com')
    try:
        for line in iter(proc.stderr.readline, ''):
            if not line:
                break
            line_str = line.strip()
            match = url_pattern.search(line_str)
            if match:
                tunnel_url = match.group(0)
                tunnel_status = "running"
                tunnel_error = None
        proc.wait()
    except Exception as e:
        if tunnel_status != "stopped":
            tunnel_error = f"Lỗi luồng output: {str(e)}"
    finally:
        if tunnel_mode != "cloudflare":
            tunnel_status = "stopped"
            tunnel_url = None

def start_cloudflared_process():
    global tunnel_process, tunnel_status, tunnel_url, tunnel_error
    try:
        tunnel_status = "starting"
        tunnel_url = None
        tunnel_error = None

        creationflags = 0
        if sys.platform == 'win32':
            creationflags = subprocess.CREATE_NO_WINDOW

        cmd = [CLOUDFLARED_PATH, "tunnel", "--url", "http://127.0.0.1:5055"]
        tunnel_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            creationflags=creationflags
        )

        t = threading.Thread(target=read_tunnel_output, args=(tunnel_process,), daemon=True)
        t.start()
    except Exception as e:
        tunnel_status = "error"
        tunnel_error = f"Không thể bật tunnel: {str(e)}"

def stop_cloudflared():
    global tunnel_process, tunnel_mode, tunnel_url, tunnel_status, tunnel_error
    tunnel_mode = "localhost"
    tunnel_url = None
    tunnel_status = "stopped"
    tunnel_error = None
    if tunnel_process:
        try:
            tunnel_process.terminate()
            tunnel_process.poll()
        except Exception:
            try:
                tunnel_process.kill()
            except Exception:
                pass
        tunnel_process = None

# --------------------------------------------------------------------------
# SCRAPING & KEYWORD RADAR ENGINE (HIGH PERFORMANCE)
# --------------------------------------------------------------------------
HTTP_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
    'Cache-Control': 'no-cache',
    'Pragma': 'no-cache'
}

def clean_text(s):
    if not s:
        return ""
    return " ".join(s.replace('\xa0', ' ').replace('\r', ' ').replace('\n', ' ').split())

P_DDMMYYYY = re.compile(r'\b(0?[1-9]|[12][0-9]|3[01])[/\.-](0?[1-9]|1[012])[/\.-](20\d\d)\b')
P_YYYYMMDD = re.compile(r'\b(20\d\d)[/\.-](0?[1-9]|1[012])[/\.-](0?[1-9]|[12][0-9]|3[01])\b')
P_VI_DATE = re.compile(r'ngày\s+(0?[1-9]|[12][0-9]|3[01])\s+tháng\s+(0?[1-9]|1[012])\s+năm\s+(20\d\d)', re.IGNORECASE)
P_DAYS_AGO = re.compile(r'\b(\d{1,2})\s*(?:ngày trước|days?\s*ago)\b', re.IGNORECASE)
DATE_CLASS_HINTS = ('date', 'time', 'ngay', 'publish', 'created', 'posted', 'meta', 'clock', 'calendar')

def _format_parsed_date(y, m, d):
    return (y, m, d, f'{d:02d}/{m:02d}/{y}', f'{y:04d}-{m:02d}-{d:02d}')

def _extract_valid_dates_from_text(text, now=None, allow_relative=True):
    """Bóc tách tất cả các mốc ngày hợp lệ (<= hôm nay) từ một đoạn văn bản"""
    if not text:
        return []
    if not now:
        now = datetime.now()
    today_date = now.date()
    candidates = []

    tl = text.lower()
    if allow_relative:
        if any(k in tl for k in ['hôm nay', 'vừa xong', 'vừa đăng', 'mới đăng', 'giờ trước', 'phút trước', 'today', 'hours ago', 'mins ago', 'minutes ago']):
            candidates.append(today_date)
        if any(k in tl for k in ['hôm qua', 'yesterday']):
            candidates.append(today_date - timedelta(days=1))
        for m_ago in P_DAYS_AGO.finditer(tl):
            try:
                days = int(m_ago.group(1))
                if 0 <= days <= 60:
                    candidates.append(today_date - timedelta(days=days))
            except Exception:
                pass

    for m in P_VI_DATE.finditer(text):
        try:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            dt = datetime(y, mo, d).date()
            if dt <= today_date:
                candidates.append(dt)
        except ValueError:
            pass

    for m in P_DDMMYYYY.finditer(text):
        try:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            dt = datetime(y, mo, d).date()
            if dt <= today_date:
                candidates.append(dt)
        except ValueError:
            pass

    for m in P_YYYYMMDD.finditer(text):
        try:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            dt = datetime(y, mo, d).date()
            if dt <= today_date:
                candidates.append(dt)
        except ValueError:
            pass

    return candidates

def parse_item_date(text, href='', now=None):
    """Chọn mốc ngày đăng/ban hành gần nhất (<= hôm nay), tránh nhầm ngày văn bản trích dẫn cũ"""
    if not now:
        now = datetime.now()
    candidates = _extract_valid_dates_from_text(text or '', now=now, allow_relative=True)
    if not candidates and href:
        candidates = _extract_valid_dates_from_text(href, now=now, allow_relative=False)
    if not candidates:
        return None
    best = max(candidates)
    return _format_parsed_date(best.year, best.month, best.day)

def extract_date_for_link(a_tag, final_title, full_url, now=None):
    """
    Bóc tách ngày thông minh theo thứ tự ưu tiên độ tin cậy:
    1. Thẻ ngày chuyên biệt (<time> hoặc class chứa date/time/ngay) nằm trong container hẹp của đúng item.
    2. Tiêu đề bài viết (chọn ngày mới nhất <= hôm nay để tránh ngày văn bản cũ được trích dẫn).
    3. Văn bản của container hẹp (<= 450 ký tự, <= 4 link) để tuyệt đối không dính ngày ở header/sidebar trang web.
    4. Đường dẫn URL.
    """
    if not now:
        now = datetime.now()

    # Tìm container hẹp nhất đại diện cho đúng 1 bài viết
    narrow_parent = None
    for tag_name in ('tr', 'li', 'article', 'div', 'p'):
        cand = a_tag.find_parent(tag_name)
        if cand:
            cand_text = clean_text(cand.get_text())
            if len(cand_text) <= 500 and len(cand.find_all('a')) <= 4:
                narrow_parent = cand
                break

    # Ưu tiên 1: Thẻ <time> hoặc thẻ có class/id chỉ định ngày trong cùng item
    if narrow_parent:
        date_texts = []
        for el in narrow_parent.find_all(['time', 'span', 'div', 'td', 'p', 'small']):
            if el == a_tag or a_tag in el.descendants:
                continue
            tag_is_time = el.name == 'time'
            cls_str = " ".join(el.get('class') or []).lower()
            id_str = (el.get('id') or '').lower()
            if tag_is_time or any(h in cls_str or h in id_str for h in DATE_CLASS_HINTS):
                dt_attr = el.get('datetime', '')
                txt = clean_text(el.get_text())
                if len(txt) <= 80:
                    date_texts.append(f"{dt_attr} {txt}".strip())

        if date_texts:
            parsed = parse_item_date(" ".join(date_texts), href='', now=now)
            if parsed:
                return parsed

    # Ưu tiên 2: Ngày nằm ngay trong tiêu đề văn bản (VD: Công văn số ... ngày 03/12/2026)
    parsed_title = parse_item_date(final_title, href='', now=now)
    if parsed_title:
        return parsed_title

    # Ưu tiên 3: Văn bản trong container hẹp của item
    if narrow_parent:
        parent_text = clean_text(narrow_parent.get_text())
        if len(parent_text) <= 450:
            parsed_parent = parse_item_date(parent_text, href='', now=now)
            if parsed_parent:
                return parsed_parent

    # Ưu tiên 4: Ngày trong URL
    return parse_item_date('', href=full_url, now=now)

def is_published_on_scan_date(parsed_date, scan_date=None):
    if not parsed_date:
        return False
    if not scan_date:
        scan_date = datetime.now()
    y, m, d = parsed_date[0], parsed_date[1], parsed_date[2]
    return (y == scan_date.year and m == scan_date.month and d == scan_date.day)

def match_scan_mode(parsed_date, scan_mode='today', is_newly_appeared=False, last_scanned_same_month=False, scan_date=None):
    """
    Kiểm tra bài viết có thỏa mãn phạm vi thời gian quét hay không:
    - 'today' : Đúng ngày hôm nay HOẶC mới xuất hiện lần đầu hôm nay trên trang web (kèm điều kiện ngày ban hành trong 3 ngày gần nhất & cùng tháng này).
    - '7days' : Trong vòng 7 ngày gần nhất (kể cả hôm nay).
    - 'month' : Trong tháng/năm hiện tại (chặn tuyệt đối các tháng trước).
    - 'all'   : Lấy toàn bộ không giới hạn ngày.
    """
    mode = (scan_mode or 'today').strip().lower()
    if mode == 'all':
        return True
    if not parsed_date:
        return False

    if not scan_date:
        scan_date = datetime.now()
    today_dt = scan_date.date()
    item_dt = datetime(parsed_date[0], parsed_date[1], parsed_date[2]).date()

    if mode == 'today':
        if item_dt == today_dt:
            return True
        if (
            is_newly_appeared
            and last_scanned_same_month
            and item_dt.year == today_dt.year
            and item_dt.month == today_dt.month
            and 0 <= (today_dt - item_dt).days <= 3
        ):
            return True
        return False

    if mode == '7days':
        return (today_dt - timedelta(days=6)) <= item_dt <= today_dt

    if mode == 'month':
        return item_dt.year == today_dt.year and item_dt.month == today_dt.month

    return item_dt == today_dt

SCAN_MODE_LABELS = {
    'today': 'Hôm nay (Thông minh)',
    '7days': '7 ngày gần nhất',
    'month': 'Trong tháng này',
    'all': 'Tất cả'
}

def scrape_single_source(source_id, scan_mode='today', today_only=None):
    """Quét 1 nguồn: bóc tách danh sách văn bản/link, lọc ngày thông minh theo chế độ (today/7days/month/all), khử trùng, lưu cảnh báo và snapshot diff"""
    # Tương thích ngược nếu có chỗ nào gọi tham số today_only
    if today_only is not None:
        scan_mode = 'today' if today_only else 'all'
    if scan_mode not in ('today', '7days', 'month', 'all'):
        scan_mode = 'today'

    now_dt = datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    current_ym_prefix = now_dt.strftime("%Y-%m")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE id = ?", (source_id,))
        source = cursor.fetchone()
        if not source:
            return {"success": False, "error": "Nguồn không tồn tại"}

        source_name = source['name']
        source_url = source['url']
        keywords_raw = source['keywords'] or ""
        keywords = [k.strip().lower() for k in keywords_raw.split(',') if k.strip()]
        last_scanned_str = source['last_scanned'] or ""
        last_scanned_same_month = last_scanned_str.startswith(current_ym_prefix)
        last_titles = []
        try:
            last_titles = json.loads(source['last_links_json'] or '[]')
        except Exception:
            last_titles = []
        last_titles_norm = {" ".join(t.lower().split()) for t in last_titles if isinstance(t, str)}

    try:
        # Fast 6s timeout to prevent slow government servers from hanging
        resp = requests.get(source_url, headers=HTTP_HEADERS, timeout=6, verify=False)
        resp.encoding = resp.apparent_encoding or 'utf-8'
        html_content = resp.text

        soup = BeautifulSoup(html_content, 'html.parser')
        
        extracted_items = []
        seen_urls = set()
        seen_titles = set()

        for a_tag in soup.find_all('a'):
            href = a_tag.get('href', '').strip()
            if not href or href.startswith(('javascript:', '#', 'mailto:', 'tel:')):
                continue

            title_text = clean_text(a_tag.get_text())
            attr_title = clean_text(a_tag.get('title', ''))
            
            final_title = title_text if len(title_text) >= len(attr_title) else attr_title
            if len(final_title) < 20:
                continue

            # Chống trùng lặp tiêu đề bài viết (nhiều trang đặt link trùng tiêu đề ở nhiều vị trí/nút khác nhau)
            norm_title = " ".join(final_title.lower().split())
            if norm_title in seen_titles:
                continue

            full_url = urllib.parse.urljoin(source_url, href)
            full_url = urllib.parse.urldefrag(full_url)[0]
            if full_url in seen_urls:
                continue

            seen_titles.add(norm_title)
            seen_urls.add(full_url)

            item_date = extract_date_for_link(a_tag, final_title, full_url, now=now_dt)
            date_display = item_date[3] if item_date else "Không rõ ngày"
            date_iso = item_date[4] if item_date else ""
            is_newly_appeared = bool(last_titles_norm) and (norm_title not in last_titles_norm)

            extracted_items.append({
                "title": final_title,
                "url": full_url,
                "post_date": date_display,
                "post_date_iso": date_iso,
                "parsed_date": item_date,
                "is_newly_appeared": is_newly_appeared
            })

        current_titles = [item['title'] for item in extracted_items]

        # 1. Matching Alert Keywords + Lọc phạm vi ngày thông minh (today / 7days / month / all)
        new_alerts_count = 0
        skipped_by_date_count = 0
        with get_db() as conn:
            cursor = conn.cursor()
            for item in extracted_items:
                title_lower = item['title'].lower()
                matched = [kw for kw in keywords if kw in title_lower]
                if matched:
                    if not match_scan_mode(
                        item['parsed_date'],
                        scan_mode=scan_mode,
                        is_newly_appeared=item['is_newly_appeared'],
                        last_scanned_same_month=last_scanned_same_month,
                        scan_date=now_dt
                    ):
                        skipped_by_date_count += 1
                        continue

                    # Chống trùng lặp tuyệt đối trong Database: nếu tiêu đề hoặc URL đã có trong alerts thì bỏ qua
                    cursor.execute('''
                        SELECT id FROM alerts 
                        WHERE url = ? OR lower(trim(title)) = ?
                    ''', (item['url'], item['title'].strip().lower()))
                    if cursor.fetchone():
                        continue

                    matched_str = ", ".join(matched)
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO alerts (source_id, source_name, title, url, matched_keywords, post_date, post_date_iso, found_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (source_id, source_name, item['title'], item['url'], matched_str, item['post_date'], item['post_date_iso'], now_str))
                        if cursor.rowcount > 0:
                            new_alerts_count += 1
                    except Exception:
                        pass

            # 2. Snapshot Diff with difflib
            added_titles = []
            removed_titles = []
            diff_html = ""

            if last_titles:
                differ = difflib.Differ()
                diff = list(differ.compare(last_titles, current_titles))
                for line in diff:
                    if line.startswith('+ '):
                        added_titles.append(line[2:].strip())
                    elif line.startswith('- '):
                        removed_titles.append(line[2:].strip())

                if added_titles or removed_titles:
                    diff_parts = []
                    for t in added_titles:
                        diff_parts.append(f'<div class="diff-line diff-add"><span class="badge-add">+ MỚI ĐĂNG</span> {t}</div>')
                    for t in removed_titles:
                        diff_parts.append(f'<div class="diff-line diff-del"><span class="badge-del">- ĐÃ GỠ / CŨ</span> {t}</div>')
                    diff_html = "\n".join(diff_parts)

                    cursor.execute('''
                        INSERT INTO snapshots (source_id, source_name, scanned_at, added_count, removed_count, diff_html, added_items_json, removed_items_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (source_id, source_name, now_str, len(added_titles), len(removed_titles), diff_html, json.dumps(added_titles, ensure_ascii=False), json.dumps(removed_titles, ensure_ascii=False)))

            # 3. Update source info
            cursor.execute('''
                UPDATE sources
                SET last_scanned = ?,
                    last_status = 'Thành công',
                    last_items_count = ?,
                    last_links_json = ?
                WHERE id = ?
            ''', (now_str, len(current_titles), json.dumps(current_titles, ensure_ascii=False), source_id))
            conn.commit()

        return {
            "success": True,
            "source_name": source_name,
            "scan_mode": scan_mode,
            "scan_mode_label": SCAN_MODE_LABELS.get(scan_mode, scan_mode),
            "total_items": len(current_titles),
            "new_alerts": new_alerts_count,
            "skipped_by_date": skipped_by_date_count,
            "added_count": len(added_titles),
            "removed_count": len(removed_titles)
        }

    except Exception as e:
        err_msg = str(e)
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE sources
                SET last_scanned = ?,
                    last_status = ?
                WHERE id = ?
            ''', (now_str, f"Lỗi: {err_msg[:60]}", source_id))
            conn.commit()
        return {"success": False, "error": err_msg, "source_name": source_name}

def scan_all_sources_worker(scan_mode='today'):
    """Quét song song đa luồng toàn bộ nguồn bằng ThreadPoolExecutor (Siêu tốc ~3-5s)"""
    global is_scanning, scan_progress
    mode_label = SCAN_MODE_LABELS.get(scan_mode, scan_mode)
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM sources")
            sources = [dict(r) for r in cursor.fetchall()]

        total = len(sources)
        scan_progress = {"current": 0, "total": total, "source_name": "Đang khởi tạo...", "message": f"Đang quét chế độ: {mode_label}"}

        completed_count = 0
        total_new = 0
        
        # Parallel execution with 6 workers for instant turnaround
        with ThreadPoolExecutor(max_workers=6) as executor:
            future_to_src = {executor.submit(scrape_single_source, s['id'], scan_mode): s for s in sources}
            for future in as_completed(future_to_src):
                completed_count += 1
                s = future_to_src[future]
                scan_progress["current"] = completed_count
                scan_progress["source_name"] = s['name']
                scan_progress["message"] = f"[{mode_label}] Đã quét {completed_count}/{total}: {s['name']}"
                try:
                    res = future.result()
                    if res and res.get("success"):
                        total_new += res.get("new_alerts", 0)
                except Exception:
                    pass

        scan_progress["message"] = f"Hoàn thành quét {total} nguồn ({mode_label}) — {total_new} cảnh báo mới."
    finally:
        is_scanning = False

# --------------------------------------------------------------------------
# MANUAL TEXT DIFF GENERATOR (INLINE & SIDE-BY-SIDE)
# --------------------------------------------------------------------------
def generate_text_diff(old_text, new_text):
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    diff = list(difflib.ndiff(old_lines, new_lines))
    inline_html = []
    
    for line in diff:
        code = line[:2]
        content = line[2:]
        safe_content = content.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        if code == '+ ':
            inline_html.append(f'<div class="diff-line diff-add"><span class="diff-sym">+</span><span class="diff-text"><ins>{safe_content}</ins></span></div>')
        elif code == '- ':
            inline_html.append(f'<div class="diff-line diff-del"><span class="diff-sym">-</span><span class="diff-text"><del>{safe_content}</del></span></div>')
        elif code == '? ':
            continue
        else:
            inline_html.append(f'<div class="diff-line diff-ctx"><span class="diff-sym"> </span><span class="diff-text">{safe_content}</span></div>')

    return {
        "inline_html": "\n".join(inline_html) if inline_html else '<div style="padding: 16px; color: #64748b;">Hai văn bản giống nhau hoàn toàn. Không có sự thay đổi.</div>'
    }

# --------------------------------------------------------------------------
# FLASK API ROUTES
# --------------------------------------------------------------------------
@app.route('/favicon.ico')
def favicon():
    ico_path = os.path.join(BASE_DIR, 'app_icon.ico')
    if not os.path.exists(ico_path):
        cur_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
        ico_path = os.path.join(cur_dir, 'app_icon.ico')
    if os.path.exists(ico_path):
        from flask import send_file
        return send_file(ico_path, mimetype='image/vnd.microsoft.icon')
    return ('', 204)

@app.route('/api/stats', methods=['GET'])
def api_stats():
    now_dt = datetime.now()
    now_date_str = now_dt.strftime("%d/%m/%Y")
    now_iso = now_dt.strftime("%Y-%m-%d")
    month_prefix = now_dt.strftime("%Y-%m")
    month_display = now_dt.strftime("%m/%Y")

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM alerts")
        total_alerts = cursor.fetchone()['total']

        cursor.execute("SELECT COUNT(*) AS unread FROM alerts WHERE is_read = 0")
        unread_alerts = cursor.fetchone()['unread']

        cursor.execute(
            "SELECT COUNT(*) AS today_count FROM alerts WHERE post_date_iso = ? OR post_date = ?",
            (now_iso, now_date_str)
        )
        today_alerts = cursor.fetchone()['today_count']

        cursor.execute(
            "SELECT COUNT(*) AS month_count FROM alerts WHERE post_date_iso LIKE ?",
            (f"{month_prefix}-%",)
        )
        month_alerts = cursor.fetchone()['month_count']

        cursor.execute("SELECT COUNT(*) AS total_sources FROM sources")
        total_sources = cursor.fetchone()['total_sources']

        cursor.execute("SELECT MAX(last_scanned) AS last_scan FROM sources")
        last_scan = cursor.fetchone()['last_scan'] or "Chưa thực hiện"

        cursor.execute("SELECT COUNT(*) AS total_snaps FROM snapshots")
        total_snaps = cursor.fetchone()['total_snaps']

    return jsonify({
        "total_alerts": total_alerts,
        "unread_alerts": unread_alerts,
        "today_alerts": today_alerts,
        "month_alerts": month_alerts,
        "today_date": now_date_str,
        "current_month": month_display,
        "total_sources": total_sources,
        "last_scan": last_scan,
        "total_snaps": total_snaps
    })

@app.route('/api/alerts', methods=['GET'])
def api_alerts():
    search = request.args.get('search', '').strip().lower()
    source_id = request.args.get('source_id', '')
    is_read = request.args.get('is_read', '')
    time_filter = request.args.get('time_filter', '').strip().lower()
    today_only = request.args.get('today_only', '')
    if not time_filter and today_only == '1':
        time_filter = 'today'

    query = "SELECT * FROM alerts WHERE 1=1"
    params = []

    if search:
        query += " AND (LOWER(title) LIKE ? OR LOWER(matched_keywords) LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    if source_id:
        query += " AND source_id = ?"
        params.append(source_id)

    if is_read in ['0', '1']:
        query += " AND is_read = ?"
        params.append(int(is_read))

    now_dt = datetime.now()
    if time_filter == 'today':
        now_iso = now_dt.strftime("%Y-%m-%d")
        now_date_str = now_dt.strftime("%d/%m/%Y")
        query += " AND (post_date_iso = ? OR post_date = ?)"
        params.extend([now_iso, now_date_str])
    elif time_filter == '7days':
        start_iso = (now_dt - timedelta(days=6)).strftime("%Y-%m-%d")
        query += " AND post_date_iso >= ?"
        params.append(start_iso)
    elif time_filter == 'month':
        month_prefix = now_dt.strftime("%Y-%m")
        query += " AND post_date_iso LIKE ?"
        params.append(f"{month_prefix}-%")

    query += " ORDER BY COALESCE(NULLIF(post_date_iso, ''), '0000-00-00') DESC, id DESC LIMIT 200"

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        alerts = [dict(row) for row in cursor.fetchall()]

    return jsonify({"alerts": alerts, "count": len(alerts)})

@app.route('/api/alerts/cleanup_old', methods=['POST'])
def api_cleanup_old_alerts():
    """Xóa các cảnh báo của các tháng trước (trước ngày mùng 1 tháng hiện tại)"""
    first_of_month_iso = datetime.now().strftime("%Y-%m-01")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM alerts WHERE post_date_iso IS NULL OR post_date_iso = '' OR post_date_iso < ?",
            (first_of_month_iso,)
        )
        deleted_count = cursor.rowcount
        conn.commit()
    return jsonify({"success": True, "deleted_count": deleted_count, "cutoff": first_of_month_iso})

@app.route('/api/alerts/<int:alert_id>/toggle_read', methods=['POST'])
def api_toggle_read(alert_id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE alerts SET is_read = CASE WHEN is_read = 1 THEN 0 ELSE 1 END WHERE id = ?", (alert_id,))
        conn.commit()
    return jsonify({"success": True})

@app.route('/api/alerts/mark_all_read', methods=['POST'])
def api_mark_all_read():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE alerts SET is_read = 1 WHERE is_read = 0")
        conn.commit()
    return jsonify({"success": True})

@app.route('/api/alerts/<int:alert_id>', methods=['DELETE'])
def api_delete_alert(alert_id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM alerts WHERE id = ?", (alert_id,))
        conn.commit()
    return jsonify({"success": True})

@app.route('/api/sources', methods=['GET'])
def api_sources():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources ORDER BY id ASC")
        sources = [dict(row) for row in cursor.fetchall()]
    return jsonify({"sources": sources})

@app.route('/api/sources', methods=['POST'])
def api_add_source():
    data = request.json or {}
    name = data.get('name', '').strip()
    url = data.get('url', '').strip()
    category = data.get('category', 'Khác').strip()
    keywords = data.get('keywords', '').strip()

    if not name or not url:
        return jsonify({"success": False, "error": "Vui lòng nhập tên nguồn và URL hợp lệ"}), 400

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO sources (name, url, category, keywords, created_at, last_status)
            VALUES (?, ?, ?, ?, ?, 'Chưa quét')
        ''', (name, url, category, keywords, now_str))
        conn.commit()
        new_id = cursor.lastrowid

    return jsonify({"success": True, "id": new_id})

@app.route('/api/sources/<int:source_id>', methods=['PUT'])
def api_update_source(source_id):
    data = request.json or {}
    keywords = data.get('keywords', '').strip()
    name = data.get('name', '').strip()
    category = data.get('category', '').strip()

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE sources
            SET keywords = COALESCE(NULLIF(?, ''), keywords),
                name = COALESCE(NULLIF(?, ''), name),
                category = COALESCE(NULLIF(?, ''), category)
            WHERE id = ?
        ''', (keywords, name, category, source_id))
        conn.commit()
    return jsonify({"success": True})

@app.route('/api/sources/<int:source_id>', methods=['DELETE'])
def api_delete_source(source_id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sources WHERE id = ?", (source_id,))
        cursor.execute("DELETE FROM alerts WHERE source_id = ?", (source_id,))
        cursor.execute("DELETE FROM snapshots WHERE source_id = ?", (source_id,))
        conn.commit()
    return jsonify({"success": True})

def _resolve_scan_mode_from_request():
    scan_mode = request.args.get('scan_mode', '').strip().lower()
    if scan_mode in ('today', '7days', 'month', 'all'):
        return scan_mode
    today_only_arg = request.args.get('today_only', '')
    if today_only_arg == '0':
        return 'all'
    return 'today'

@app.route('/api/sources/<int:source_id>/scan', methods=['POST'])
def api_scan_single(source_id):
    scan_mode = _resolve_scan_mode_from_request()
    res = scrape_single_source(source_id, scan_mode=scan_mode)
    return jsonify(res)

@app.route('/api/sources/scan_all', methods=['POST'])
def api_scan_all():
    global is_scanning
    scan_mode = _resolve_scan_mode_from_request()
    with scan_lock:
        if is_scanning:
            return jsonify({"success": False, "message": "Hệ thống đang quét, vui lòng chờ..."}), 429
        is_scanning = True

    t = threading.Thread(target=scan_all_sources_worker, args=(scan_mode,), daemon=True)
    t.start()
    return jsonify({
        "success": True,
        "scan_mode": scan_mode,
        "message": f"Đã bắt đầu quét toàn bộ nguồn ({SCAN_MODE_LABELS.get(scan_mode, scan_mode)})"
    })

@app.route('/api/scan_status', methods=['GET'])
def api_scan_status():
    return jsonify({
        "is_scanning": is_scanning,
        "progress": scan_progress
    })

@app.route('/api/snapshots', methods=['GET'])
def api_snapshots():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM snapshots ORDER BY id DESC LIMIT 50")
        snapshots = [dict(row) for row in cursor.fetchall()]
    return jsonify({"snapshots": snapshots})

@app.route('/api/diff/compare', methods=['POST'])
def api_diff_compare():
    data = request.json or {}
    old_text = data.get('old_text', '')
    new_text = data.get('new_text', '')
    res = generate_text_diff(old_text, new_text)
    return jsonify(res)

@app.route('/api/network/status', methods=['GET'])
def api_network_status():
    global tunnel_mode, tunnel_url, tunnel_status, tunnel_error
    return jsonify({
        "mode": tunnel_mode,
        "tunnel_url": tunnel_url,
        "status": tunnel_status,
        "error": tunnel_error,
        "has_binary": os.path.exists(CLOUDFLARED_PATH)
    })

@app.route('/api/network/switch', methods=['POST'])
def api_network_switch():
    global tunnel_mode, tunnel_status, tunnel_url, tunnel_error
    data = request.json or {}
    target_mode = data.get('mode', 'localhost')

    with tunnel_lock:
        if target_mode == 'localhost':
            stop_cloudflared()
            return jsonify({
                "success": True,
                "mode": "localhost",
                "tunnel_url": None,
                "status": "stopped"
            })
        elif target_mode == 'cloudflare':
            tunnel_mode = "cloudflare"
            if not os.path.exists(CLOUDFLARED_PATH):
                t = threading.Thread(target=download_cloudflared_worker, daemon=True)
                t.start()
                return jsonify({
                    "success": True,
                    "mode": "cloudflare",
                    "status": "downloading",
                    "message": "Đang tự động tải cloudflared.exe từ Cloudflare..."
                })
            else:
                start_cloudflared_process()
                return jsonify({
                    "success": True,
                    "mode": "cloudflare",
                    "status": "starting",
                    "message": "Đang khởi tạo đường truyền TryCloudflare..."
                })

    return jsonify({"success": False, "error": "Chế độ không hợp lệ"}), 400

# --------------------------------------------------------------------------
# ZERO-DEPENDENCY CPANEL FRONTEND DASHBOARD (INSTANT LOAD)
# --------------------------------------------------------------------------
HTML_PAGE = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tax & Accounting Law Radar | Manager Edition</title>
    <link rel="icon" type="image/x-icon" href="/favicon.ico">
    <style>
        :root {
            --cpanel-navy: #1d2939;
            --cpanel-navy-dark: #101828;
            --cpanel-sidebar: #293a4a;
            --cpanel-sidebar-hover: #34475c;
            --cpanel-orange: #ff6c2c;
            --cpanel-orange-hover: #e55a1d;
            --cpanel-bg: #f4f6f8;
            --card-border: #e2e8f0;
            --text-dark: #1e293b;
            --text-muted: #64748b;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }

        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--cpanel-bg);
            color: var(--text-dark);
            line-height: 1.5;
        }

        /* Topbar Header */
        .cpanel-header {
            background-color: var(--cpanel-navy);
            border-bottom: 3px solid var(--cpanel-orange);
            color: #ffffff;
            height: 64px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 24px;
            position: sticky;
            top: 0;
            z-index: 1000;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        }

        .brand-title {
            font-size: 1.15rem;
            font-weight: 700;
            color: #ffffff;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .brand-badge {
            background: linear-gradient(135deg, var(--cpanel-orange) 0%, #ff8c53 100%);
            color: #fff;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.5px;
            text-transform: uppercase;
        }

        .network-switcher-box {
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 6px;
            padding: 3px 6px;
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .btn-net-switch {
            font-size: 0.76rem;
            font-weight: 600;
            padding: 5px 12px;
            border-radius: 4px;
            border: none;
            color: #cbd5e1;
            background: transparent;
            cursor: pointer;
            transition: all 0.2s ease;
        }

        .btn-net-switch.active {
            background-color: var(--cpanel-orange);
            color: #ffffff;
            box-shadow: 0 2px 6px rgba(255, 108, 44, 0.4);
        }

        .btn-scan-all {
            background-color: var(--cpanel-orange);
            color: #ffffff;
            border: none;
            padding: 8px 16px;
            border-radius: 6px;
            font-size: 0.85rem;
            font-weight: 700;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 8px;
            box-shadow: 0 2px 8px rgba(255, 108, 44, 0.35);
            transition: background 0.15s ease;
        }
        .btn-scan-all:hover { background-color: var(--cpanel-orange-hover); }
        .btn-scan-all:disabled { opacity: 0.7; cursor: not-allowed; }

        .tunnel-url-pill {
            background: rgba(16, 185, 129, 0.2);
            border: 1px solid #10b981;
            color: #34d399;
            font-family: monospace;
            font-size: 0.76rem;
            padding: 3px 8px;
            border-radius: 4px;
            text-decoration: none;
        }

        /* Layout */
        .app-container {
            display: flex;
            min-height: calc(100vh - 64px);
        }

        .cpanel-sidebar {
            width: 250px;
            background-color: var(--cpanel-sidebar);
            flex-shrink: 0;
            padding: 16px 12px;
            color: #e2e8f0;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }

        .sidebar-nav-title {
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: #94a3b8;
            padding: 8px 10px 6px;
            font-weight: 700;
        }

        .nav-item-cpanel {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 14px;
            border-radius: 6px;
            color: #cbd5e1;
            text-decoration: none;
            font-size: 0.86rem;
            font-weight: 600;
            margin-bottom: 4px;
            cursor: pointer;
            transition: all 0.15s ease;
        }

        .nav-item-cpanel:hover {
            background-color: var(--cpanel-sidebar-hover);
            color: #ffffff;
        }

        .nav-item-cpanel.active {
            background-color: var(--cpanel-orange);
            color: #ffffff;
            box-shadow: 0 2px 6px rgba(255, 108, 44, 0.35);
        }

        .badge-nav-counter {
            background: rgba(255, 255, 255, 0.2);
            color: #fff;
            padding: 1px 7px;
            border-radius: 10px;
            font-size: 0.72rem;
            font-weight: 700;
        }

        /* Main Content */
        .cpanel-content {
            flex-grow: 1;
            padding: 24px 30px;
            max-width: 1600px;
        }

        /* Metrics Row */
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }

        .metric-card {
            background: #ffffff;
            border: 1px solid var(--card-border);
            border-radius: 8px;
            padding: 18px 20px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .metric-label {
            font-size: 0.75rem;
            font-weight: 700;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .metric-val {
            font-size: 1.7rem;
            font-weight: 800;
            color: var(--cpanel-navy);
            line-height: 1.2;
        }

        /* Content Panel */
        .content-panel {
            background: #ffffff;
            border: 1px solid var(--card-border);
            border-radius: 8px;
            box-shadow: 0 1px 4px rgba(0, 0, 0, 0.03);
            overflow: hidden;
            margin-bottom: 24px;
        }

        .panel-header {
            padding: 14px 20px;
            border-bottom: 1px solid var(--card-border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: #fafbfc;
            flex-wrap: wrap;
            gap: 12px;
        }

        .panel-title {
            font-size: 0.96rem;
            font-weight: 700;
            color: var(--cpanel-navy);
        }

        /* Progress Banner */
        #scanProgressBanner {
            display: none;
            background: #1e293b;
            color: #ffffff;
            padding: 12px 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            border-left: 5px solid var(--cpanel-orange);
            align-items: center;
            justify-content: space-between;
        }

        /* Table */
        .table-custom {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.88rem;
        }
        .table-custom thead th {
            background: #f8fafc;
            color: #475569;
            font-weight: 700;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            border-bottom: 1px solid var(--card-border);
            padding: 12px 16px;
            text-align: left;
        }
        .table-custom tbody td {
            padding: 12px 16px;
            vertical-align: middle;
            border-bottom: 1px solid #f1f5f9;
        }

        /* Buttons & Badges */
        .btn-sm {
            padding: 5px 10px;
            font-size: 0.78rem;
            font-weight: 600;
            border-radius: 4px;
            cursor: pointer;
            border: 1px solid transparent;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 4px;
        }
        .btn-outline-primary { color: #0284c7; border-color: #bae6fd; background: #f0f9ff; }
        .btn-outline-primary:hover { background: #0284c7; color: #fff; }
        .btn-outline-secondary { color: #475569; border-color: #cbd5e1; background: #f8fafc; }
        .btn-outline-secondary:hover { background: #e2e8f0; }
        .btn-outline-danger { color: #dc2626; border-color: #fecaca; background: #fef2f2; }
        .btn-outline-danger:hover { background: #dc2626; color: #fff; }

        .kw-badge {
            background-color: #ffedd5;
            color: #9a3412;
            border: 1px solid #fed7aa;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 10px;
            display: inline-block;
            margin-right: 4px;
        }

        .cat-tag {
            font-size: 0.72rem;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 4px;
            background: #e2e8f0;
            color: #334155;
        }

        .radar-pulse {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background-color: #10b981;
            box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7);
            animation: pulse-green 1.8s infinite;
            display: inline-block;
        }

        @keyframes pulse-green {
            0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
            70% { transform: scale(1); box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
            100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
        }

        .spinner {
            display: inline-block;
            width: 16px;
            height: 16px;
            border: 2px solid rgba(255, 255, 255, 0.3);
            border-radius: 50%;
            border-top-color: #ffffff;
            animation: spin 0.8s linear infinite;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        /* Diff styling */
        .diff-line {
            padding: 6px 12px;
            font-family: monospace;
            font-size: 0.85rem;
            border-bottom: 1px solid #edf2f7;
            display: flex;
            align-items: flex-start;
            gap: 10px;
        }
        .diff-add { background-color: #ecfdf5; color: #065f46; }
        .diff-del { background-color: #fef2f2; color: #991b1b; }
        .diff-add ins { text-decoration: none; background-color: #bbf7d0; padding: 1px 4px; border-radius: 3px; }
        .diff-del del { text-decoration: line-through; background-color: #fecaca; padding: 1px 4px; border-radius: 3px; }
        .badge-add { background: #10b981; color: #fff; font-size: 0.7rem; font-weight: 700; padding: 2px 6px; border-radius: 3px; }
        .badge-del { background: #ef4444; color: #fff; font-size: 0.7rem; font-weight: 700; padding: 2px 6px; border-radius: 3px; }

        /* Native Modals */
        .modal-overlay {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0, 0, 0, 0.5);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 2000;
        }
        .modal-card {
            background: #ffffff;
            border-radius: 8px;
            width: 90%;
            max-width: 520px;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.2);
            overflow: hidden;
        }
        .modal-header {
            padding: 14px 20px;
            background: #f8fafc;
            border-bottom: 1px solid var(--card-border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-weight: 700;
        }
        .modal-body { padding: 20px; }
        .modal-footer {
            padding: 12px 20px;
            background: #f8fafc;
            border-top: 1px solid var(--card-border);
            display: flex;
            justify-content: flex-end;
            gap: 10px;
        }
        .form-group { margin-bottom: 14px; }
        .form-group label { display: block; font-size: 0.8rem; font-weight: 700; margin-bottom: 5px; color: #334155; }
        .form-control {
            width: 100%;
            padding: 7px 12px;
            border: 1px solid #cbd5e1;
            border-radius: 5px;
            font-size: 0.88rem;
            outline: none;
        }
        .form-control:focus { border-color: var(--cpanel-orange); }

        .d-none { display: none !important; }
        .d-flex { display: flex !important; }

        .scan-mode-box {
            display: flex;
            align-items: center;
            gap: 8px;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 6px;
            padding: 4px 10px;
        }
        .scan-mode-label {
            font-size: 0.74rem;
            color: #cbd5e1;
            font-weight: 700;
            white-space: nowrap;
        }
        .scan-mode-select {
            background-color: #0f172a;
            color: #ffffff;
            border: 1px solid rgba(255, 108, 44, 0.65);
            border-radius: 5px;
            padding: 4px 8px;
            font-size: 0.8rem;
            font-weight: 700;
            outline: none;
            cursor: pointer;
        }
        .scan-mode-select:focus {
            border-color: var(--cpanel-orange);
        }
        .metric-sub {
            font-size: 0.72rem;
            color: var(--text-muted);
            margin-top: 2px;
            font-weight: 600;
        }
    </style>
</head>
<body>

    <!-- Header Topbar -->
    <header class="cpanel-header">
        <div class="brand-title">
            <span class="radar-pulse"></span>
            <span>ATaxRadar</span>
            <span class="brand-badge">Tax & Accounting Law Radar</span>
        </div>

        <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">
            <div class="scan-mode-box" title="Chọn phạm vi ngày đăng khi quét bài mới — chặn hoàn toàn văn bản từ các tháng trước">
                <span class="scan-mode-label">Phạm vi quét:</span>
                <select id="selectScanMode" class="scan-mode-select" onchange="onScanModeChange()">
                    <option value="today" selected>📅 Hôm nay (Thông minh)</option>
                    <option value="7days">⚡ 7 ngày gần nhất</option>
                    <option value="month">📆 Trong tháng này</option>
                    <option value="all">🌐 Tất cả (Không lọc ngày)</option>
                </select>
            </div>

            <div class="network-switcher-box">
                <span style="font-size: 0.74rem; color: #94a3b8; font-weight: 700; padding: 0 4px;">Mạng:</span>
                <button id="btnLocalhost" class="btn-net-switch active" onclick="switchNetwork('localhost')">Localhost (5055)</button>
                <button id="btnCloudflare" class="btn-net-switch" onclick="switchNetwork('cloudflare')">TryCloudflare</button>
                <div id="tunnelLinkContainer" class="d-none" style="align-items: center; gap: 6px;">
                    <a id="tunnelLinkAnchor" href="#" target="_blank" class="tunnel-url-pill">
                        <span id="tunnelLinkText">Đang lấy link...</span>
                    </a>
                    <button class="btn-sm btn-outline-secondary" style="padding: 2px 6px; font-size: 0.7rem;" onclick="copyTunnelUrl()">Copy</button>
                </div>
            </div>

            <button id="btnScanAll" class="btn-scan-all" onclick="triggerScanAll()">
                <span id="iconScanSpinner" class="d-none spinner"></span>
                <span id="btnScanText">Quét Toàn Bộ Nguồn</span>
            </button>
        </div>
    </header>

    <div class="app-container">
        <!-- Sidebar -->
        <aside class="cpanel-sidebar">
            <div>
                <div class="sidebar-nav-title">Menu Điều Hành</div>
                <nav>
                    <a class="nav-item-cpanel active" onclick="showTab('alertsTab', this)">
                        <span>Cảnh Báo Luật Mới</span>
                        <span class="badge-nav-counter" id="badgeSidebarUnread">0</span>
                    </a>
                    <a class="nav-item-cpanel" onclick="showTab('sourcesTab', this)">
                        <span>Nguồn Dữ Liệu</span>
                        <span class="badge-nav-counter" id="badgeSidebarSources">8</span>
                    </a>
                    <a class="nav-item-cpanel" onclick="showTab('snapshotsTab', this)">
                        <span>Lịch Sử Biến Động</span>
                    </a>
                    <a class="nav-item-cpanel" onclick="showTab('diffTab', this)">
                        <span>So Sánh Văn Bản</span>
                    </a>
                    <a class="nav-item-cpanel" onclick="showTab('networkTab', this)">
                        <span>Trạng Thái Mạng</span>
                    </a>
                </nav>
            </div>

            <div style="font-size: 0.75rem; color: #94a3b8; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 12px;">
                <div>Cổng lắng nghe: <b style="color: #fff;">5055</b></div>
                <div>Động cơ quét: <b style="color: #10b981;">Đa luồng song song</b></div>
            </div>
        </aside>

        <!-- Main Workspace -->
        <main class="cpanel-content">
            <!-- Progress Banner -->
            <div id="scanProgressBanner">
                <div style="display: flex; align-items: center; gap: 12px;">
                    <div class="spinner"></div>
                    <div>
                        <div style="font-weight: 700;" id="scanProgressMsg">Đang quét toàn bộ nguồn...</div>
                        <div style="font-size: 0.78rem; color: #cbd5e1;" id="scanProgressDetail">Quét song song đa luồng siêu tốc</div>
                    </div>
                </div>
                <div style="background: var(--cpanel-orange); color: #fff; padding: 4px 12px; border-radius: 4px; font-weight: 700; font-size: 0.8rem;" id="scanProgressRatio">0%</div>
            </div>

            <!-- KPI Metric Cards -->
            <div class="metrics-grid">
                <div class="metric-card" style="border-left: 4px solid var(--cpanel-orange);">
                    <div>
                        <div class="metric-label">Bài Đăng Hôm Nay</div>
                        <div class="metric-val" style="color: var(--cpanel-orange);" id="statTodayAlerts">0</div>
                        <div class="metric-sub" id="statTodayDate">--/--/----</div>
                    </div>
                    <div style="font-size: 1.8rem; color: var(--cpanel-orange); opacity: 0.85;">📅</div>
                </div>
                <div class="metric-card" style="border-left: 4px solid #0284c7;">
                    <div>
                        <div class="metric-label">Bài Trong Tháng</div>
                        <div class="metric-val" style="color: #0284c7;" id="statMonthAlerts">0</div>
                        <div class="metric-sub" id="statCurrentMonth">Tháng --/----</div>
                    </div>
                    <div style="font-size: 1.8rem; color: #0284c7; opacity: 0.85;">📆</div>
                </div>
                <div class="metric-card" style="border-left: 4px solid #dc2626;">
                    <div>
                        <div class="metric-label">Cảnh báo chưa đọc</div>
                        <div class="metric-val" style="color: #dc2626;" id="statUnreadAlerts">0</div>
                        <div class="metric-sub">Tổng lưu: <span id="statTotalAlerts">0</span></div>
                    </div>
                    <div style="font-size: 1.8rem; color: #dc2626; opacity: 0.85;">🔔</div>
                </div>
                <div class="metric-card" style="border-left: 4px solid #10b981;">
                    <div>
                        <div class="metric-label">Nguồn theo dõi</div>
                        <div class="metric-val" style="color: #10b981;" id="statTotalSources">8</div>
                        <div class="metric-sub">Cơ quan & Pháp lý</div>
                    </div>
                    <div style="font-size: 1.8rem; color: #10b981; opacity: 0.85;">🌐</div>
                </div>
                <div class="metric-card" style="border-left: 4px solid #64748b;">
                    <div>
                        <div class="metric-label">Lần quét gần nhất</div>
                        <div class="metric-val" style="font-size: 0.95rem; margin-top: 4px;" id="statLastScan">Chưa thực hiện</div>
                    </div>
                    <div style="font-size: 1.8rem; color: #64748b; opacity: 0.85;">⏱</div>
                </div>
            </div>

            <!-- TAB 1: ALERTS -->
            <div id="alertsTab" class="tab-pane-content">
                <div class="content-panel">
                    <div class="panel-header">
                        <div class="panel-title">Cảnh Báo Dự Thảo & Văn Bản Mới Khớp Từ Khóa</div>
                        <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                            <select id="filterTimeRange" class="form-control" style="width: 165px; padding: 5px 8px; font-weight: 700; border-color: var(--cpanel-orange);" onchange="loadAlerts()" title="Lọc danh sách cảnh báo theo khoảng ngày đăng">
                                <option value="today">📅 Chỉ hôm nay</option>
                                <option value="7days">⚡ 7 ngày gần nhất</option>
                                <option value="month" selected>📆 Trong tháng này</option>
                                <option value="all">🌐 Tất cả lịch sử</option>
                            </select>

                            <select id="filterReadStatus" class="form-control" style="width: 135px; padding: 5px 8px;" onchange="loadAlerts()">
                                <option value="">Tất cả trạng thái</option>
                                <option value="0" selected>Chưa đọc</option>
                                <option value="1">Đã đọc</option>
                            </select>

                            <select id="filterSourceId" class="form-control" style="width: 165px; padding: 5px 8px;" onchange="loadAlerts()">
                                <option value="">Tất cả nguồn</option>
                            </select>

                            <input type="text" id="alertSearchInput" class="form-control" style="width: 165px; padding: 5px 8px;" placeholder="Tìm tiêu đề..." onkeyup="if(event.key==='Enter') loadAlerts()">

                            <button class="btn-sm btn-outline-primary" onclick="loadAlerts()">Tìm</button>
                            <button class="btn-sm btn-outline-secondary" onclick="markAllAlertsRead()">Đã đọc hết</button>
                            <button class="btn-sm btn-outline-danger" onclick="cleanupOldAlerts()" title="Xóa các bài từ tháng trước trở về trước để danh sách gọn sạch">🧹 Dọn tháng cũ</button>
                        </div>
                    </div>

                    <div style="overflow-x: auto;">
                        <table class="table-custom">
                            <thead>
                                <tr>
                                    <th style="width: 40px;">TT</th>
                                    <th style="width: 180px;">Nguồn Cơ Quan</th>
                                    <th>Tiêu Đề Dự Thảo / Văn Bản</th>
                                    <th style="width: 125px;">Ngày Đăng</th>
                                    <th style="width: 160px;">Từ Khóa Khớp</th>
                                    <th style="width: 140px;">Thời Gian Quét</th>
                                    <th style="width: 120px; text-align: right;">Thao Tác</th>
                                </tr>
                            </thead>
                            <tbody id="alertsTableBody">
                                <tr>
                                    <td colspan="7" style="text-align: center; padding: 40px; color: #64748b;">
                                        Đang tải dữ liệu cảnh báo...
                                    </td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>

            <!-- TAB 2: SOURCES -->
            <div id="sourcesTab" class="tab-pane-content d-none">
                <div class="content-panel">
                    <div class="panel-header">
                        <div class="panel-title">Danh Sách Nguồn Giám Sát Luật & Dự Thảo</div>
                        <button class="btn-sm btn-scan-all" onclick="showModal('addSourceModal')">+ Thêm Nguồn Mới</button>
                    </div>

                    <div style="overflow-x: auto;">
                        <table class="table-custom">
                            <thead>
                                <tr>
                                    <th style="width: 40px;">#</th>
                                    <th style="width: 260px;">Tên Nguồn</th>
                                    <th style="width: 140px;">Phân Nhóm</th>
                                    <th>Bộ Từ Khóa Giám Sát</th>
                                    <th style="width: 140px;">Lần Quét Gần Nhất</th>
                                    <th style="width: 110px;">Trạng Thái</th>
                                    <th style="width: 180px; text-align: right;">Hành Động</th>
                                </tr>
                            </thead>
                            <tbody id="sourcesTableBody"></tbody>
                        </table>
                    </div>
                </div>
            </div>

            <!-- TAB 3: SNAPSHOTS -->
            <div id="snapshotsTab" class="tab-pane-content d-none">
                <div class="content-panel">
                    <div class="panel-header">
                        <div class="panel-title">Lịch Sử Biến Động Giữa Các Lần Quét (Diff Snapshot)</div>
                        <button class="btn-sm btn-outline-secondary" onclick="loadSnapshots()">Làm mới</button>
                    </div>
                    <div style="padding: 16px;" id="snapshotsListContainer"></div>
                </div>
            </div>

            <!-- TAB 4: MANUAL DIFF -->
            <div id="diffTab" class="tab-pane-content d-none">
                <div class="content-panel">
                    <div class="panel-header">
                        <div class="panel-title">Công Cụ So Sánh Dự Thảo & Điều Khoản Cũ / Mới</div>
                    </div>

                    <div style="padding: 20px;">
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px;">
                            <div>
                                <label style="display: block; font-size: 0.8rem; font-weight: 700; margin-bottom: 6px; color: #dc2626;">ĐIỀU KHOẢN CŨ / VĂN BẢN HIỆN HÀNH</label>
                                <textarea id="diffOldText" class="form-control" rows="8" placeholder="Dán nội dung điều khoản cũ vào đây..."></textarea>
                            </div>
                            <div>
                                <label style="display: block; font-size: 0.8rem; font-weight: 700; margin-bottom: 6px; color: #16a34a;">DỰ THẢO MỚI / ĐIỀU KHOẢN SỬA ĐỔI</label>
                                <textarea id="diffNewText" class="form-control" rows="8" placeholder="Dán nội dung dự thảo sửa đổi vào đây..."></textarea>
                            </div>
                        </div>

                        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px;">
                            <div style="font-size: 0.8rem; color: #64748b;">
                                <span style="background: #bbf7d0; color: #065f46; padding: 2px 6px; border-radius: 3px; font-weight: 700;">+ Xanh: Thêm mới</span>
                                <span style="background: #fecaca; color: #991b1b; padding: 2px 6px; border-radius: 3px; font-weight: 700; margin-left: 8px;">- Đỏ gạch ngang: Bãi bỏ</span>
                            </div>
                            <div style="display: flex; gap: 8px;">
                                <button class="btn-sm btn-outline-secondary" onclick="loadDiffSample()">Nạp Mẫu So Sánh Thuế</button>
                                <button class="btn-sm btn-scan-all" onclick="runManualDiff()">So Sánh Ngay</button>
                            </div>
                        </div>

                        <div style="border: 1px solid var(--card-border); border-radius: 6px; padding: 16px; background: #fff;">
                            <div style="font-weight: 700; border-bottom: 1px solid var(--card-border); padding-bottom: 8px; margin-bottom: 12px;">Kết quả đối chiếu văn bản:</div>
                            <div id="diffResultContainer">
                                <div style="text-align: center; padding: 20px; color: #64748b;">Nhập nội dung 2 ô bên trên và bấm "So Sánh Ngay" để hiển thị chi tiết.</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 5: NETWORK -->
            <div id="networkTab" class="tab-pane-content d-none">
                <div class="content-panel">
                    <div class="panel-header">
                        <div class="panel-title">Quản Lý Chế Độ Mạng & Truy Cập Từ Xa</div>
                    </div>
                    <div style="padding: 24px;">
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px;">
                            <div style="border: 1px solid var(--card-border); border-radius: 8px; padding: 16px; background: #fafbfc;">
                                <h4 style="margin-bottom: 8px;">Chế Độ 1: Localhost (127.0.0.1:5055)</h4>
                                <p style="font-size: 0.85rem; color: #64748b; margin-bottom: 12px;">Chạy nội bộ khép kín trên máy tính hiện tại. Tuyệt đối an toàn dữ liệu, không mở kết nối ra Internet.</p>
                                <button class="btn-sm btn-outline-secondary" onclick="switchNetwork('localhost')">Kích hoạt Localhost</button>
                            </div>

                            <div style="border: 1px solid var(--card-border); border-radius: 8px; padding: 16px; background: #fafbfc;">
                                <h4 style="margin-bottom: 8px;">Chế Độ 2: TryCloudflare Public</h4>
                                <p style="font-size: 0.85rem; color: #64748b; margin-bottom: 12px;">Tự động khởi tạo đường truyền HTTPS bảo mật qua Cloudflare Tunnel để Manager xem trên điện thoại hoặc chia sẻ đồng nghiệp.</p>
                                <button class="btn-sm btn-scan-all" onclick="switchNetwork('cloudflare')">Bật TryCloudflare Tunnel</button>
                            </div>
                        </div>

                        <div style="border: 1px solid var(--card-border); border-radius: 8px; padding: 16px; background: #fff;">
                            <div style="font-weight: 700; margin-bottom: 8px;">Trạng thái hiện tại:</div>
                            <div id="netStatusDetail" style="font-size: 0.88rem; color: #475569;">Đang kiểm tra...</div>
                        </div>
                    </div>
                </div>
            </div>
        </main>
    </div>

    <!-- MODAL: ADD SOURCE -->
    <div id="addSourceModal" class="modal-overlay">
        <div class="modal-card">
            <div class="modal-header">
                <span>Thêm Nguồn Giám Sát Mới</span>
                <span style="cursor: pointer; font-size: 1.2rem;" onclick="hideModal('addSourceModal')">&times;</span>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label>Tên Nguồn / Cơ Quan</label>
                    <input type="text" id="newSourceName" class="form-control" placeholder="Ví dụ: Cục Thuế TP.HCM">
                </div>
                <div class="form-group">
                    <label>Đường Dẫn URL</label>
                    <input type="url" id="newSourceUrl" class="form-control" placeholder="https://...">
                </div>
                <div class="form-group">
                    <label>Phân Nhóm</label>
                    <select id="newSourceCat" class="form-control">
                        <option value="Cơ quan Nhà nước">Cơ quan Nhà nước</option>
                        <option value="Hiệp hội / VCCI">Hiệp hội / VCCI</option>
                        <option value="Nền tảng Pháp lý">Nền tảng Pháp lý</option>
                        <option value="Báo chí / Phân tích">Báo chí / Phân tích</option>
                        <option value="Big4 / Quản trị">Big4 / Quản trị</option>
                        <option value="Khác">Khác</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Từ Khóa Cảnh Báo (cách nhau dấu phẩy)</label>
                    <textarea id="newSourceKeywords" class="form-control" rows="3" placeholder="thuế, thông tư, hóa đơn..."></textarea>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn-sm btn-outline-secondary" onclick="hideModal('addSourceModal')">Hủy</button>
                <button class="btn-sm btn-scan-all" onclick="saveNewSource()">Lưu Nguồn</button>
            </div>
        </div>
    </div>

    <!-- MODAL: EDIT KEYWORDS -->
    <div id="editKeywordsModal" class="modal-overlay">
        <div class="modal-card">
            <div class="modal-header">
                <span>Sửa Từ Khóa Giám Sát</span>
                <span style="cursor: pointer; font-size: 1.2rem;" onclick="hideModal('editKeywordsModal')">&times;</span>
            </div>
            <div class="modal-body">
                <input type="hidden" id="editSourceId">
                <div style="font-size: 0.85rem; margin-bottom: 12px; color: #64748b;">
                    Nguồn: <b id="editSourceName" style="color: #1e293b;"></b>
                </div>
                <div class="form-group">
                    <label>Bộ Từ Khóa (cách nhau dấu phẩy):</label>
                    <textarea id="editSourceKeywords" class="form-control" rows="4"></textarea>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn-sm btn-outline-secondary" onclick="hideModal('editKeywordsModal')">Đóng</button>
                <button class="btn-sm btn-scan-all" onclick="saveEditedKeywords()">Cập Nhật</button>
            </div>
        </div>
    </div>

    <!-- PURE JAVASCRIPT CONTROLLER (NO EXTERNAL DEPENDENCIES) -->
    <script>
        let currentSourcesList = [];

        function showModal(id) {
            const m = document.getElementById(id);
            if (m) m.style.display = 'flex';
        }
        function hideModal(id) {
            const m = document.getElementById(id);
            if (m) m.style.display = 'none';
        }

        function showTab(tabId, el) {
            document.querySelectorAll('.tab-pane-content').forEach(p => p.classList.add('d-none'));
            const target = document.getElementById(tabId);
            if (target) target.classList.remove('d-none');

            document.querySelectorAll('.nav-item-cpanel').forEach(item => item.classList.remove('active'));
            if (el) el.classList.add('active');

            if (tabId === 'alertsTab') loadAlerts();
            if (tabId === 'sourcesTab') loadSources();
            if (tabId === 'snapshotsTab') loadSnapshots();
            if (tabId === 'networkTab') updateNetworkStatus();
        }

        function getSelectedScanMode() {
            const sel = document.getElementById('selectScanMode');
            return sel ? sel.value : 'today';
        }

        function onScanModeChange() {
            const mode = getSelectedScanMode();
            const filterSel = document.getElementById('filterTimeRange');
            if (filterSel) {
                filterSel.value = mode;
            }
            loadAlerts();
        }

        async function loadStats() {
            try {
                const res = await fetch('/api/stats');
                const data = await res.json();
                document.getElementById('statTotalAlerts').innerText = data.total_alerts;
                if (document.getElementById('statTodayAlerts')) {
                    document.getElementById('statTodayAlerts').innerText = data.today_alerts || 0;
                }
                if (document.getElementById('statTodayDate') && data.today_date) {
                    document.getElementById('statTodayDate').innerText = data.today_date;
                }
                if (document.getElementById('statMonthAlerts')) {
                    document.getElementById('statMonthAlerts').innerText = data.month_alerts || 0;
                }
                if (document.getElementById('statCurrentMonth') && data.current_month) {
                    document.getElementById('statCurrentMonth').innerText = 'Tháng ' + data.current_month;
                }
                document.getElementById('statUnreadAlerts').innerText = data.unread_alerts;
                document.getElementById('badgeSidebarUnread').innerText = data.unread_alerts;
                document.getElementById('statTotalSources').innerText = data.total_sources;
                document.getElementById('badgeSidebarSources').innerText = data.total_sources;
                document.getElementById('statLastScan').innerText = data.last_scan || 'Chưa thực hiện';
            } catch (e) {
                console.error('Stats error:', e);
            }
        }

        async function loadAlerts() {
            const search = document.getElementById('alertSearchInput').value.trim();
            const sourceId = document.getElementById('filterSourceId').value;
            const isRead = document.getElementById('filterReadStatus').value;
            const timeFilter = document.getElementById('filterTimeRange') ? document.getElementById('filterTimeRange').value : 'month';

            const url = new URL('/api/alerts', window.location.origin);
            if (search) url.searchParams.append('search', search);
            if (sourceId) url.searchParams.append('source_id', sourceId);
            if (isRead !== '') url.searchParams.append('is_read', isRead);
            if (timeFilter && timeFilter !== 'all') url.searchParams.append('time_filter', timeFilter);

            const tbody = document.getElementById('alertsTableBody');
            try {
                const res = await fetch(url);
                const data = await res.json();

                if (!data.alerts || data.alerts.length === 0) {
                    const filterLabelMap = {
                        today: 'Hôm nay',
                        '7days': '7 ngày gần nhất',
                        month: 'Trong tháng này',
                        all: 'Tất cả lịch sử'
                    };
                    const lbl = filterLabelMap[timeFilter] || timeFilter;
                    tbody.innerHTML = `
                        <tr>
                            <td colspan="7" style="text-align: center; padding: 40px; color: #64748b;">
                                <div style="font-size: 1rem; font-weight: 700; margin-bottom: 6px;">Không có cảnh báo nào trong phạm vi "${lbl}".</div>
                                <div style="font-size: 0.85rem;">Bấm <b style="color: var(--cpanel-orange);">"Quét Toàn Bộ Nguồn"</b> ở góc phải trên, hoặc đổi bộ lọc sang <b>"7 ngày gần nhất" / "Trong tháng này"</b> để xem thêm.</div>
                            </td>
                        </tr>
                    `;
                    return;
                }

                let html = '';
                data.alerts.forEach((a, idx) => {
                    const rowBg = a.is_read ? '#ffffff' : '#f8fafc';
                    const readBadge = a.is_read 
                        ? '<span style="font-size: 0.7rem; color: #64748b; background: #f1f5f9; padding: 2px 6px; border-radius: 4px; border: 1px solid #e2e8f0;">Đã đọc</span>'
                        : '<span style="font-size: 0.7rem; color: #fff; background: #dc2626; padding: 2px 6px; border-radius: 4px; font-weight: 700;">MỚI</span>';

                    const kws = (a.matched_keywords || '').split(',').map(k => `<span class="kw-badge">${escapeHtml(k.trim())}</span>`).join('');
                    const postDateBadge = a.post_date && a.post_date !== 'Không rõ ngày'
                        ? `<span style="background: #e0f2fe; color: #0369a1; font-size: 0.75rem; font-weight: 700; padding: 2px 7px; border-radius: 4px; border: 1px solid #bae6fd; white-space: nowrap;">📅 ${escapeHtml(a.post_date)}</span>`
                        : `<span style="background: #f1f5f9; color: #94a3b8; font-size: 0.72rem; padding: 2px 6px; border-radius: 4px; white-space: nowrap;">Không rõ</span>`;

                    html += `
                        <tr style="background: ${rowBg};">
                            <td style="color: #94a3b8; font-size: 0.8rem;">${idx + 1}</td>
                            <td>
                                <span class="cat-tag">${escapeHtml(a.source_name)}</span>
                            </td>
                            <td>
                                <div style="display: flex; align-items: center; gap: 8px;">
                                    ${readBadge}
                                    <a href="${escapeHtml(a.url)}" target="_blank" style="color: #0f172a; text-decoration: none; font-weight: 600;">
                                        ${escapeHtml(a.title)} ↗
                                    </a>
                                </div>
                            </td>
                            <td>${postDateBadge}</td>
                            <td>${kws}</td>
                            <td style="font-size: 0.8rem; color: #64748b;">${escapeHtml(a.found_at)}</td>
                            <td style="text-align: right;">
                                <button class="btn-sm btn-outline-secondary" onclick="toggleAlertRead(${a.id})" title="${a.is_read ? 'Đánh dấu chưa đọc' : 'Đánh dấu đã đọc'}">
                                    ${a.is_read ? 'Chưa đọc' : 'Đã đọc'}
                                </button>
                                <button class="btn-sm btn-outline-danger" onclick="deleteAlert(${a.id})" title="Xóa">Xóa</button>
                            </td>
                        </tr>
                    `;
                });
                tbody.innerHTML = html;
            } catch (e) {
                tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: #dc2626; padding: 20px;">Lỗi tải dữ liệu cảnh báo</td></tr>`;
            }
        }

        async function toggleAlertRead(id) {
            await fetch(`/api/alerts/${id}/toggle_read`, { method: 'POST' });
            loadAlerts();
            loadStats();
        }

        async function markAllAlertsRead() {
            if (!confirm('Đánh dấu tất cả cảnh báo là Đã đọc?')) return;
            await fetch('/api/alerts/mark_all_read', { method: 'POST' });
            loadAlerts();
            loadStats();
        }

        async function cleanupOldAlerts() {
            if (!confirm('Xóa toàn bộ các bài viết cũ thuộc các tháng trước (giữ lại bài trong tháng hiện tại)?')) return;
            try {
                const res = await fetch('/api/alerts/cleanup_old', { method: 'POST' });
                const data = await res.json();
                alert(`Đã dọn sạch ${data.deleted_count || 0} bài viết cũ từ các tháng trước!`);
                loadAlerts();
                loadStats();
            } catch (e) {
                alert('Không thể dọn dữ liệu cũ');
            }
        }

        async function deleteAlert(id) {
            if (!confirm('Xóa thông báo này khỏi danh sách?')) return;
            await fetch(`/api/alerts/${id}`, { method: 'DELETE' });
            loadAlerts();
            loadStats();
        }

        async function loadSources() {
            try {
                const res = await fetch('/api/sources');
                const data = await res.json();
                currentSourcesList = data.sources || [];

                const sel = document.getElementById('filterSourceId');
                const currentVal = sel.value;
                sel.innerHTML = '<option value="">Tất cả nguồn</option>';
                currentSourcesList.forEach(s => {
                    sel.innerHTML += `<option value="${s.id}">${escapeHtml(s.name)}</option>`;
                });
                sel.value = currentVal;

                const tbody = document.getElementById('sourcesTableBody');
                let html = '';
                currentSourcesList.forEach((s, idx) => {
                    const kws = (s.keywords || '').split(',').map(k => `<span class="kw-badge">${escapeHtml(k.trim())}</span>`).join('');
                    const statusBadge = s.last_status === 'Thành công'
                        ? `<span style="background: #ecfdf5; color: #047857; font-size: 0.72rem; padding: 2px 7px; border-radius: 4px; border: 1px solid #a7f3d0; font-weight: 600;">✓ ${s.last_items_count} mục</span>`
                        : `<span style="background: #f1f5f9; color: #64748b; font-size: 0.72rem; padding: 2px 7px; border-radius: 4px;">${escapeHtml(s.last_status || 'Chưa quét')}</span>`;

                    html += `
                        <tr>
                            <td style="color: #94a3b8; font-size: 0.8rem;">${idx + 1}</td>
                            <td>
                                <div style="font-weight: 700;">${escapeHtml(s.name)}</div>
                                <a href="${escapeHtml(s.url)}" target="_blank" style="font-size: 0.75rem; color: #64748b; text-decoration: none;">
                                    ${escapeHtml(s.url)} ↗
                                </a>
                            </td>
                            <td><span class="cat-tag">${escapeHtml(s.category)}</span></td>
                            <td>${kws}</td>
                            <td style="font-size: 0.8rem; color: #64748b;">${escapeHtml(s.last_scanned || 'Chưa quét')}</td>
                            <td>${statusBadge}</td>
                            <td style="text-align: right;">
                                <button class="btn-sm btn-outline-primary" onclick="scanSingleSource(${s.id})" title="Quét riêng nguồn này">Quét</button>
                                <button class="btn-sm btn-outline-secondary" onclick="openEditKeywords(${s.id})" title="Sửa từ khóa">Sửa</button>
                                <button class="btn-sm btn-outline-danger" onclick="deleteSource(${s.id})" title="Xóa nguồn">Xóa</button>
                            </td>
                        </tr>
                    `;
                });
                tbody.innerHTML = html;
            } catch (e) {
                console.error('Sources error:', e);
            }
        }

        async function saveNewSource() {
            const name = document.getElementById('newSourceName').value.trim();
            const url = document.getElementById('newSourceUrl').value.trim();
            const category = document.getElementById('newSourceCat').value;
            const keywords = document.getElementById('newSourceKeywords').value.trim();

            if (!name || !url) {
                alert('Vui lòng nhập tên nguồn và URL hợp lệ!');
                return;
            }

            const res = await fetch('/api/sources', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, url, category, keywords })
            });
            const data = await res.json();
            if (data.success) {
                hideModal('addSourceModal');
                document.getElementById('newSourceName').value = '';
                document.getElementById('newSourceUrl').value = '';
                document.getElementById('newSourceKeywords').value = '';
                loadSources();
                loadStats();
            } else {
                alert(data.error || 'Lỗi thêm nguồn');
            }
        }

        function openEditKeywords(id) {
            const s = currentSourcesList.find(x => x.id === id);
            if (!s) return;
            document.getElementById('editSourceId').value = s.id;
            document.getElementById('editSourceName').innerText = s.name;
            document.getElementById('editSourceKeywords').value = s.keywords || '';
            showModal('editKeywordsModal');
        }

        async function saveEditedKeywords() {
            const id = document.getElementById('editSourceId').value;
            const keywords = document.getElementById('editSourceKeywords').value.trim();
            await fetch(`/api/sources/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ keywords })
            });
            hideModal('editKeywordsModal');
            loadSources();
        }

        async function deleteSource(id) {
            if (!confirm('Xóa nguồn này cùng các cảnh báo liên quan?')) return;
            await fetch(`/api/sources/${id}`, { method: 'DELETE' });
            loadSources();
            loadAlerts();
            loadStats();
        }

        async function scanSingleSource(id) {
            const btn = event.currentTarget;
            const oldText = btn.innerText;
            btn.innerText = 'Đang quét...';
            btn.disabled = true;

            const scanMode = getSelectedScanMode();

            try {
                const res = await fetch(`/api/sources/${id}/scan?scan_mode=${encodeURIComponent(scanMode)}`, { method: 'POST' });
                const data = await res.json();
                if (data.success) {
                    const skippedMsg = data.skipped_by_date > 0 ? `\nĐã lọc bỏ ${data.skipped_by_date} bài cũ ngoài phạm vi "${data.scan_mode_label}".` : '';
                    alert(`Đã quét xong: ${data.source_name}\nChế độ: ${data.scan_mode_label}\nTổng mục đọc được: ${data.total_items}\nCảnh báo mới ghi nhận: ${data.new_alerts}${skippedMsg}`);
                } else {
                    alert(`Lỗi: ${data.error}`);
                }
            } catch (e) {
                alert('Không thể kết nối máy chủ');
            } finally {
                btn.innerText = oldText;
                btn.disabled = false;
                const filterSel = document.getElementById('filterTimeRange');
                if (filterSel) filterSel.value = scanMode;
                loadSources();
                loadAlerts();
                loadStats();
            }
        }

        async function triggerScanAll() {
            const btn = document.getElementById('btnScanAll');
            const spinner = document.getElementById('iconScanSpinner');
            const btnText = document.getElementById('btnScanText');

            btn.disabled = true;
            spinner.classList.remove('d-none');
            btnText.innerText = 'Đang quét song song...';

            const scanMode = getSelectedScanMode();
            const filterSel = document.getElementById('filterTimeRange');
            if (filterSel) filterSel.value = scanMode;

            try {
                const res = await fetch(`/api/sources/scan_all?scan_mode=${encodeURIComponent(scanMode)}`, { method: 'POST' });
                pollScanStatus();
            } catch (e) {
                alert('Không thể khởi chạy quét');
                btn.disabled = false;
                spinner.classList.add('d-none');
                btnText.innerText = 'Quét Toàn Bộ Nguồn';
            }
        }

        async function pollScanStatus() {
            const banner = document.getElementById('scanProgressBanner');
            const msg = document.getElementById('scanProgressMsg');
            const detail = document.getElementById('scanProgressDetail');
            const ratio = document.getElementById('scanProgressRatio');
            const btn = document.getElementById('btnScanAll');
            const spinner = document.getElementById('iconScanSpinner');
            const btnText = document.getElementById('btnScanText');

            try {
                const res = await fetch('/api/scan_status');
                const data = await res.json();

                if (data.is_scanning) {
                    banner.style.display = 'flex';
                    msg.innerText = data.progress.message || 'Đang quét...';
                    detail.innerText = `Đang xử lý: ${data.progress.source_name || ''}`;
                    const percent = data.progress.total > 0 ? Math.round((data.progress.current / data.progress.total) * 100) : 0;
                    ratio.innerText = `${percent}% (${data.progress.current}/${data.progress.total})`;
                    setTimeout(pollScanStatus, 600);
                } else {
                    banner.style.display = 'none';
                    btn.disabled = false;
                    spinner.classList.add('d-none');
                    btnText.innerText = 'Quét Toàn Bộ Nguồn';
                    loadStats();
                    loadAlerts();
                    loadSources();
                }
            } catch (e) {
                banner.style.display = 'none';
                btn.disabled = false;
                spinner.classList.add('d-none');
                btnText.innerText = 'Quét Toàn Bộ Nguồn';
            }
        }

        async function loadSnapshots() {
            const container = document.getElementById('snapshotsListContainer');
            try {
                const res = await fetch('/api/snapshots');
                const data = await res.json();
                if (!data.snapshots || data.snapshots.length === 0) {
                    container.innerHTML = `
                        <div style="text-align: center; padding: 40px; color: #64748b;">
                            <div style="font-weight: 700; margin-bottom: 6px;">Chưa ghi nhận biến động thay đổi nào giữa các lần quét.</div>
                            <div style="font-size: 0.85rem;">Khi trang nguồn đăng thêm hoặc gỡ bỏ văn bản, hệ thống sẽ tự động so sánh difflib và hiển thị tại đây.</div>
                        </div>
                    `;
                    return;
                }

                let html = '';
                data.snapshots.forEach(sn => {
                    html += `
                        <div style="border: 1px solid var(--card-border); border-radius: 6px; margin-bottom: 14px; overflow: hidden; background: #fff;">
                            <div style="padding: 10px 16px; background: #f8fafc; border-bottom: 1px solid var(--card-border); display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <b>${escapeHtml(sn.source_name)}</b>
                                    <span style="background: #10b981; color: #fff; font-size: 0.72rem; padding: 2px 6px; border-radius: 3px; margin-left: 8px;">+ ${sn.added_count} mới</span>
                                    <span style="background: #ef4444; color: #fff; font-size: 0.72rem; padding: 2px 6px; border-radius: 3px; margin-left: 4px;">- ${sn.removed_count} gỡ</span>
                                </div>
                                <span style="font-size: 0.8rem; color: #64748b;">${escapeHtml(sn.scanned_at)}</span>
                            </div>
                            <div>${sn.diff_html || '<div style="padding: 12px; color: #64748b;">Không có chi tiết.</div>'}</div>
                        </div>
                    `;
                });
                container.innerHTML = html;
            } catch (e) {
                container.innerHTML = '<div style="color: #dc2626; padding: 20px; text-align: center;">Lỗi tải lịch sử biến động.</div>';
            }
        }

        async function runManualDiff() {
            const oldText = document.getElementById('diffOldText').value;
            const newText = document.getElementById('diffNewText').value;

            if (!oldText.trim() && !newText.trim()) {
                alert('Vui lòng dán văn bản vào cả 2 ô để so sánh!');
                return;
            }

            const res = await fetch('/api/diff/compare', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ old_text: oldText, new_text: newText })
            });
            const data = await res.json();
            document.getElementById('diffResultContainer').innerHTML = data.inline_html;
        }

        function loadDiffSample() {
            document.getElementById('diffOldText').value = 
`Điều 5. Thuế suất thuế giá trị gia tăng
1. Mức thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu.
2. Mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ sau đây:
a) Nước sạch phục vụ sản xuất và sinh hoạt;
b) Phân bón; quặng để sản xuất phân bón; thuốc phòng trừ sâu bệnh.
3. Mức thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không quy định tại khoản 1 và khoản 2 Điều này.`;

            document.getElementById('diffNewText').value = 
`Điều 5. Thuế suất thuế giá trị gia tăng (Dự thảo sửa đổi)
1. Mức thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu theo quy định chi tiết của Chính phủ.
2. Mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ sau đây:
a) Nước sạch phục vụ sinh hoạt (không bao gồm nước uống đóng chai);
b) Phân bón chuyển sang đối tượng chịu thuế suất 5% thay cho diện không chịu thuế.
3. Mức thuế suất phổ thông 10% áp dụng đối với hàng hóa, dịch vụ không quy định tại khoản 1 và khoản 2 Điều này.
4. Bổ sung cơ chế khấu trừ thuế GTGT đầu vào cho doanh nghiệp xuất khẩu có rủi ro cao.`;
            runManualDiff();
        }

        async function switchNetwork(mode) {
            const btnLocal = document.getElementById('btnLocalhost');
            const btnCloud = document.getElementById('btnCloudflare');

            if (mode === 'localhost') {
                btnLocal.classList.add('active');
                btnCloud.classList.remove('active');
            } else {
                btnCloud.classList.add('active');
                btnLocal.classList.remove('active');
            }

            try {
                await fetch('/api/network/switch', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ mode })
                });
                updateNetworkStatus();
            } catch (e) {
                console.error('Network switch error:', e);
            }
        }

        async function updateNetworkStatus() {
            try {
                const res = await fetch('/api/network/status');
                const data = await res.json();

                const container = document.getElementById('tunnelLinkContainer');
                const anchor = document.getElementById('tunnelLinkAnchor');
                const linkText = document.getElementById('tunnelLinkText');
                const btnLocal = document.getElementById('btnLocalhost');
                const btnCloud = document.getElementById('btnCloudflare');
                const statusDetail = document.getElementById('netStatusDetail');

                if (data.mode === 'localhost' || data.status === 'stopped') {
                    btnLocal.classList.add('active');
                    btnCloud.classList.remove('active');
                    container.classList.add('d-none');
                    container.classList.remove('d-flex');
                    if (statusDetail) {
                        statusDetail.innerHTML = '<span style="color: #10b981; font-weight: 700;">✓ Đang chạy Localhost nội bộ:</span> http://127.0.0.1:5055 (Bảo mật tuyệt đối, không ra ngoài Internet)';
                    }
                } else if (data.mode === 'cloudflare') {
                    btnCloud.classList.add('active');
                    btnLocal.classList.remove('active');
                    container.classList.remove('d-none');
                    container.classList.add('d-flex');

                    if (data.tunnel_url) {
                        anchor.href = data.tunnel_url;
                        linkText.innerText = data.tunnel_url;
                        if (statusDetail) {
                            statusDetail.innerHTML = `
                                <div style="color: #10b981; font-weight: 700; margin-bottom: 6px;">● TryCloudflare Tunnel đang hoạt động:</div>
                                <div style="display: flex; gap: 8px; max-width: 500px; margin-bottom: 8px;">
                                    <input type="text" class="form-control" value="${data.tunnel_url}" readonly>
                                    <button class="btn-sm btn-outline-secondary" onclick="navigator.clipboard.writeText('${data.tunnel_url}'); alert('Đã copy!');">Copy</button>
                                </div>
                                <small style="color: #64748b;">Bạn có thể mở đường dẫn này từ điện thoại hoặc chia sẻ đồng nghiệp.</small>
                            `;
                        }
                    } else {
                        linkText.innerText = data.status === 'downloading' ? 'Đang tải cloudflared.exe...' : 'Đang lấy link...';
                        if (statusDetail) {
                            statusDetail.innerHTML = `${data.status === 'downloading' ? 'Đang tự động tải cloudflared.exe...' : 'Đang thiết lập TryCloudflare tunnel...'}`;
                        }
                        setTimeout(updateNetworkStatus, 2000);
                    }
                }
            } catch (e) {
                console.error('Network status error:', e);
            }
        }

        function copyTunnelUrl() {
            const anchor = document.getElementById('tunnelLinkAnchor');
            if (anchor && anchor.href && anchor.href !== '#') {
                navigator.clipboard.writeText(anchor.href).then(() => {
                    alert('Đã sao chép liên kết Public:\\n' + anchor.href);
                });
            }
        }

        function escapeHtml(str) {
            if (!str) return '';
            return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        }

        // Run immediately when DOM is parsed
        window.addEventListener('DOMContentLoaded', () => {
            loadStats();
            loadSources();
            loadAlerts();
            updateNetworkStatus();

            setInterval(() => {
                loadStats();
                updateNetworkStatus();
            }, 12000);
        });
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

# --------------------------------------------------------------------------
# BROWSER LAUNCHER & ENTRYPOINT
# --------------------------------------------------------------------------
def launch_browser():
    time.sleep(1.5)
    try:
        webbrowser.open("http://127.0.0.1:5055")
    except Exception as e:
        print(f"[!] Không thể tự động bật trình duyệt: {e}")

if __name__ == '__main__':
    # Auto-install to D:\TaxRadar and create Desktop shortcut if running as standalone EXE
    setup_auto_installation(BASE_DIR)

    print("=" * 65)
    print("  TAX & ACCOUNTING LAW RADAR - MANAGER EDITION")
    print(f"  Working Directory: {BASE_DIR}")
    print(f"  Database Path:     {DB_PATH}")
    print("  Server Listening:  http://127.0.0.1:5055")
    print("=" * 65)

    init_db()

    threading.Thread(target=launch_browser, daemon=True).start()

    app.run(host='127.0.0.1', port=5055, debug=False)
