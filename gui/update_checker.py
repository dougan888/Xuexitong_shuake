# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""更新检查与跨平台更新提示弹窗"""
import logging
import random
import re
import tkinter as tk
import webbrowser
from datetime import datetime

import customtkinter as ctk
import requests

from core.paths import is_macos
from core.platform_utils import emoji_font_family, position_window_safely, set_window_icon, ui_font

logger = logging.getLogger(__name__)


def parse_date(s: str):
    parts = s.split(".")
    if len(parts) != 3:
        raise ValueError("格式应为 年.月.日")

    y, m, d = map(int, parts)
    if y < 100:
        y += 2000 if y < 70 else 1900

    return datetime(y, m, d).date()


class UpdateChecker:
    RELEASE_URL = 'https://api.github.com/repos/Mortal004/Xuexitong_shuake/releases/latest'
    RELEASES_PAGE_URL = 'https://github.com/Mortal004/Xuexitong_shuake/releases'

    def __init__(self, root, get_version, get_colors):
        self.root = root
        self.get_version = get_version
        self.get_colors = get_colors
        self.updata_concent = ""

    def fetch_release_info(self):
        """在后台线程请求最新版本信息，不触碰任何 Tk 控件。"""
        try:
            headers = {"User-Agent": random.choice([
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0.0.0 Safari/537.36",
            ])}
            response = requests.get(self.RELEASE_URL, headers=headers, timeout=8)
            if response.status_code != 200:
                return {'ok': False, 'text': '\n检查更新失败，请检查网络连接！'}

            release_info = response.json()
            body = release_info.get('body', '') or ''
            self.updata_concent = body
            assets = release_info.get('assets', [])
            file_name = assets[0].get('name', '') if assets else release_info.get('tag_name', '')
            version = self.get_version()
            is_latest = bool(version and file_name and version in file_name)
            return {
                'ok': True,
                'is_latest': is_latest,
                'version': version,
                'file_name': file_name,
                'body': body,
                'html_url': release_info.get('html_url') or self.RELEASES_PAGE_URL,
            }
        except Exception as e:
            logger.error(f'检查更新失败：{e}')
            return {'ok': False, 'text': '\n检查更新失败，请检查网络连接！'}

    def apply_release_info(self, info: dict) -> str:
        """在主线程处理检测结果并渲染弹窗/公告文本。"""
        if not info.get('ok'):
            return info.get('text', '\n检查更新失败，请检查网络连接！')

        self.updata_concent = info.get('body', '')
        version = info.get('version', '')
        file_name = info.get('file_name', '')
        html_url = info.get('html_url') or self.RELEASES_PAGE_URL
        announcement, update_content, drive_urls = self._parse_update_content()

        if info.get('is_latest'):
            logger.info(f'版本{version}已是最新')
            text = '\n当前版本为最新版本，无需更新！'
        else:
            logger.info(f'版本{version}检测到上游新版本 {file_name}')
            text = '\n检测到上游有新版本发布'
            self._show_selection(version, file_name, update_content, drive_urls, html_url)

        if announcement:
            text += f'\n{announcement}'
        return text

    def check(self):
        """同步检查更新（兼容旧调用方）。"""
        info = self.fetch_release_info()
        return self.apply_release_info(info)

    def _parse_update_content(self):
        """解析更新内容，分离公告、更新说明和网盘链接"""
        text = self.updata_concent or ''
        urls = {}

        for drive_name in ['迅雷网盘', '夸克网盘', '百度网盘']:
            match = re.search(
                rf'{drive_name}[：:]\s*[`\'"]?(https?://[^\s`\'"，,，]+)',
                text
            )
            if match:
                urls[drive_name] = match.group(1).rstrip('#')

        announcement = ''
        ann_match = re.search(
            r'公告[：:]\s*(.*?)(?=更新内容[：:]|下载链接[：:]|$)',
            text,
            re.DOTALL
        )
        if ann_match:
            announcement = ann_match.group(0).strip()
            announcement = self._wrap_text(announcement, 27)

        update_content = ''
        upd_match = re.search(
            r'更新内容[：:]\s*(.*?)(?=下载链接[：:]|$)',
            text,
            re.DOTALL
        )
        if upd_match:
            update_content = upd_match.group(1).strip()

        announcement = re.sub(r'\n{3,}', '\n\n', announcement).strip()
        update_content = re.sub(r'\n{3,}', '\n\n', update_content).strip()
        return announcement, update_content, urls

    @staticmethod
    def _wrap_text(text, width=22):
        def unit(ch):
            if ch.isdigit() or ('a' <= ch <= 'z') or ('A' <= ch <= 'Z'):
                return 0.5
            return 1

        lines = text.split('\n')
        new_lines = []
        for line in lines:
            if not line:
                new_lines.append(line)
                continue
            cur = ''
            cur_unit = 0.0
            for ch in line:
                u = unit(ch)
                if cur and cur_unit + u > width:
                    new_lines.append(cur)
                    cur = ch
                    cur_unit = u
                else:
                    cur += ch
                    cur_unit += u
            if cur:
                new_lines.append(cur)
        return '\n'.join(new_lines)

    def _show_selection(self, version, file_name, update_content, drive_urls, html_url):
        colors = self.get_colors()
        win = ctk.CTkToplevel(self.root)
        set_window_icon(win)
        win.title("发现新版本")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        win.attributes("-topmost", True)
        position_window_safely(win, 500, 420)

        main_frame = ctk.CTkFrame(win, corner_radius=20)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        title_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        title_frame.pack(pady=(10, 5))
        ctk.CTkLabel(title_frame, text="✨", font=(emoji_font_family(), 28)).pack(side="left", padx=5)
        ctk.CTkLabel(title_frame, text=f"发现新版本 ({file_name or 'latest'})",
                     font=ui_font(18, "bold")).pack(side="left", padx=5)

        update_container = ctk.CTkFrame(main_frame, corner_radius=12, fg_color="#f0f0f0")
        update_container.pack(pady=(5, 10), padx=10, fill="x")
        content_label = ctk.CTkTextbox(update_container, height=130, width=420,
                                       fg_color='transparent', font=ui_font(12))
        content_label.insert(tk.END, update_content or "上游仓库已发布新版本，可前往 GitHub Releases 查看更新详情。")
        content_label.configure(state=tk.DISABLED)
        content_label.pack(fill="x", padx=8, pady=6)

        if is_macos():
            self._build_macos_notice(main_frame, win, colors, html_url)
        else:
            self._build_drive_buttons(main_frame, win, colors, drive_urls)

        ctk.CTkFrame(main_frame, height=2, fg_color="gray70").pack(fill="x", pady=(10, 10), padx=30)
        bottom_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        bottom_frame.pack(pady=(0, 10))
        ctk.CTkButton(bottom_frame, text="稍后再说", font=ui_font(12),
                      fg_color="transparent", hover_color="#E0E0E0", text_color="gray",
                      border_width=2, border_color="gray", corner_radius=8,
                      width=130, height=32, command=win.destroy).pack(side="left", padx=10)
        ctk.CTkLabel(bottom_frame, text="后续可在「主页」中再次检查更新",
                     font=ui_font(10), text_color="gray").pack(side="right", padx=10)

        win.bind('<Escape>', lambda e: win.destroy())

    def _build_macos_notice(self, parent, window, colors, html_url):
        box = ctk.CTkFrame(parent, corner_radius=12, fg_color="#f0f0f0")
        box.pack(pady=(0, 10), padx=10, fill="x")
        ctk.CTkLabel(
            box,
            text="当前为 macOS 适配版，上游网盘包为 Windows 版。\n可点击下方按钮查看上游更新详情或手动同步：",
            font=ui_font(12),
            text_color="#333333",
            justify="left",
        ).pack(anchor="w", padx=12, pady=(10, 8))
        ctk.CTkButton(
            box,
            text="🌐 前往 GitHub Releases 查看更新",
            font=ui_font(13, "bold"),
            fg_color=colors[0],
            hover_color=colors[2],
            text_color="white",
            corner_radius=10,
            height=40,
            command=lambda: self._open_drive(html_url, window),
        ).pack(pady=(0, 12), padx=12, fill="x")

    def _build_drive_buttons(self, parent, window, colors, drive_urls=None):
        if drive_urls is None:
            drive_urls = {}
        drive_container = ctk.CTkFrame(parent, corner_radius=12, fg_color="#f0f0f0")
        drive_container.pack(pady=(0, 10), padx=10, fill="x")
        ctk.CTkLabel(drive_container, text="☁️ 选择下载方式",
                     font=ui_font(13, "bold"), text_color="#333333").pack(anchor="w", padx=12, pady=(8, 5))
        ctk.CTkLabel(drive_container, text="建议使用推荐渠道以获得更快的速度",
                     font=ui_font(11), text_color="#666666").pack(pady=(0, 8), padx=10)

        cloud_drives = [
            ("⚡ 迅雷网盘", "推荐 · 支持迅雷加速下载", "#00A8FF", "#33B9FF",
             drive_urls.get('迅雷网盘', 'https://pan.xunlei.com/s/VP5_9N46J5V-tJUBCXXpVEaLA1?pwd=9egr#')),
            ("☁️ 夸克网盘", "下载速度快", "#FF6B35", "#FF8555",
             drive_urls.get('夸克网盘', 'https://pan.quark.cn/s/8ff80d48d6c1')),
            ("🐻 百度网盘", "提取码: 无", "#4CD964", "#6DE07E",
             drive_urls.get('百度网盘', 'https://pan.baidu.com/s/1sBJDAzHq6dUqwrxLsRqMtA?pwd=1234')),
        ]
        buttons_frame = ctk.CTkFrame(drive_container, fg_color="transparent")
        buttons_frame.pack(pady=(0, 12), padx=10, fill="x")
        for name, desc, clr, hvr, url in cloud_drives:
            btn = ctk.CTkButton(buttons_frame, text=f"{name}\n{desc}",
                                font=ui_font(13, "bold"), fg_color=clr,
                                hover_color=hvr, text_color="white",
                                corner_radius=12, height=62)
            btn.pack(pady=5, fill="x")
            btn.configure(command=lambda u=url: self._open_drive(u, window))

    def _open_drive(self, url, window=None):
        webbrowser.open(url)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
        except Exception:
            pass
        tk.messagebox.showinfo("提示", "已打开浏览器访问链接，地址已复制到剪贴板")
        if window and window.winfo_exists():
            window.destroy()
