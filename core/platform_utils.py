# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""跨平台 UI、字体、图标与权限辅助工具。"""
from __future__ import annotations

import os
import stat
from typing import Optional

from core.paths import is_macos, is_windows, resource_path


def default_font_family() -> str:
    if is_macos():
        return "PingFang SC"
    if is_windows():
        return "Microsoft YaHei"
    return "Helvetica"


def available_font_families() -> list[str]:
    if is_macos():
        return ["PingFang SC", "Hiragino Sans GB", "STHeiti", "Helvetica", "Arial"]
    if is_windows():
        return ["Microsoft YaHei", "微软雅黑", "Helvetica", "宋体", "楷体", "黑体"]
    return ["Helvetica", "Arial", "DejaVu Sans"]


def normalize_font_family(family: Optional[str]) -> str:
    """将 Windows 历史字体名平滑映射到当前平台可用字体。"""
    if not family:
        return default_font_family()
    if is_macos() and family in ("Microsoft YaHei", "微软雅黑", "宋体", "楷体", "黑体", "SimHei", "SimSun"):
        return "PingFang SC"
    return family


def emoji_font_family() -> str:
    if is_macos():
        return "Apple Color Emoji"
    if is_windows():
        return "Segoe UI Emoji"
    return "Helvetica"


def ui_font(size: int = 13, weight: Optional[str] = None, family: Optional[str] = None) -> tuple:
    fam = normalize_font_family(family)
    if weight:
        return (fam, size, weight)
    return (fam, size)


def set_window_icon(win) -> None:
    """安全设置跨平台窗口图标（永不因平台差异抛异常）。"""
    try:
        if is_macos():
            import tkinter as tk

            png_path = resource_path("task", "img", "app_icon.png")
            if os.path.isfile(png_path):
                img = tk.PhotoImage(file=png_path)
                win.iconphoto(True, img)
                win._icon_photo_ref = img
        elif is_windows():
            ico_path = resource_path("task", "img", "xuexitong1 .ico")
            if os.path.isfile(ico_path):
                win.iconbitmap(ico_path)
    except Exception:
        pass


def position_window_safely(win, width: Optional[int] = None, height: Optional[int] = None) -> None:
    """在屏幕可见区域内安全定位窗口，避免硬编码坐标越界。"""
    try:
        win.update_idletasks()
        screen_w = max(800, win.winfo_screenwidth())
        screen_h = max(600, win.winfo_screenheight())
        win_w = width or win.winfo_reqwidth() or 700
        win_h = height or win.winfo_reqheight() or 680
        # 居中偏右布置，同时保证完整落在屏幕工作区内
        x = max(20, min(screen_w - win_w - 20, int((screen_w - win_w) * 0.65)))
        y = max(30, min(screen_h - win_h - 40, int((screen_h - win_h) * 0.25)))
        win.geometry(f"+{x}+{y}")
    except Exception:
        pass


def ensure_executable(path: str) -> None:
    """在 POSIX 系统上为外部二进制（如驱动）补充可执行权限。"""
    if not path or is_windows() or not os.path.exists(path):
        return
    try:
        mode = os.stat(path).st_mode
        target_mode = mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        if target_mode != mode:
            os.chmod(path, target_mode)
    except Exception:
        pass
