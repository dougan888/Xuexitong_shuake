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


def _target_text_widget(widget):
    """解析并返回底层的 tk.Entry 或 tk.Text 控件（兼容 CustomTkinter 封装）。"""
    import tkinter as tk

    if widget is None:
        return None
    if isinstance(widget, (tk.Entry, tk.Text)):
        return widget
    for attr in ("_entry", "_textbox"):
        inner = getattr(widget, attr, None)
        if isinstance(inner, (tk.Entry, tk.Text)):
            return inner
    return None


def _is_editable(widget) -> bool:
    try:
        state = str(widget.cget("state"))
        return state not in ("disabled", "readonly")
    except Exception:
        return True


def _do_paste(widget):
    import tkinter as tk

    target = _target_text_widget(widget)
    if target is None or not _is_editable(target):
        return None
    try:
        text = target.clipboard_get()
    except tk.TclError:
        return "break"
    if not text:
        return "break"
    if isinstance(target, tk.Entry):
        try:
            if target.selection_present():
                target.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass
        target.insert(tk.INSERT, text)
    elif isinstance(target, tk.Text):
        try:
            target.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass
        target.insert(tk.INSERT, text)
    return "break"


def _do_copy(widget):
    import tkinter as tk

    target = _target_text_widget(widget)
    if target is None:
        return None
    selected = ""
    if isinstance(target, tk.Entry):
        if str(target.cget("show") or ""):
            return "break"
        try:
            if target.selection_present():
                selected = target.selection_get()
        except tk.TclError:
            selected = ""
    elif isinstance(target, tk.Text):
        try:
            selected = target.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            selected = ""
    if selected:
        target.clipboard_clear()
        target.clipboard_append(selected)
    return "break"


def _do_cut(widget):
    import tkinter as tk

    target = _target_text_widget(widget)
    if target is None:
        return None
    _do_copy(target)
    if not _is_editable(target):
        return "break"
    if isinstance(target, tk.Entry):
        try:
            if target.selection_present():
                target.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass
    elif isinstance(target, tk.Text):
        try:
            target.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass
    return "break"


def _do_select_all(widget):
    import tkinter as tk

    target = _target_text_widget(widget)
    if target is None:
        return None
    if isinstance(target, tk.Entry):
        target.select_range(0, tk.END)
        target.icursor(tk.END)
    elif isinstance(target, tk.Text):
        target.tag_add(tk.SEL, "1.0", "end-1c")
        target.mark_set(tk.INSERT, "end-1c")
        target.see(tk.INSERT)
    return "break"


def install_clipboard_shortcuts(root) -> None:
    """为全局 Tk/CTk 输入控件安装剪贴板快捷键、原生编辑菜单及右键菜单（修复 macOS 无法粘贴）。"""
    import tkinter as tk

    if getattr(root, "_clipboard_shortcuts_installed", False):
        return
    root._clipboard_shortcuts_installed = True

    def _focus_target(event=None):
        w = event.widget if event is not None else None
        resolved = _target_text_widget(w)
        if resolved is None:
            try:
                resolved = _target_text_widget(root.focus_get())
            except Exception:
                resolved = None
        return resolved

    def _on_paste(event=None):
        return _do_paste(_focus_target(event))

    def _on_copy(event=None):
        return _do_copy(_focus_target(event))

    def _on_cut(event=None):
        return _do_cut(_focus_target(event))

    def _on_select_all(event=None):
        return _do_select_all(_focus_target(event))

    # 1. 全局快捷键绑定（覆盖主窗口及所有 Toplevel 弹窗）
    mod = "Command" if is_macos() else "Control"
    for seq, handler in (
        (f"<{mod}-v>", _on_paste),
        (f"<{mod}-V>", _on_paste),
        (f"<{mod}-c>", _on_copy),
        (f"<{mod}-C>", _on_copy),
        (f"<{mod}-x>", _on_cut),
        (f"<{mod}-X>", _on_cut),
        (f"<{mod}-a>", _on_select_all),
        (f"<{mod}-A>", _on_select_all),
    ):
        root.bind_all(seq, handler, add=True)

    # 2. macOS 原生菜单栏（确保系统菜单与输入法下 Cmd+V 正常路由）
    if is_macos():
        try:
            menubar = tk.Menu(root)
            edit_menu = tk.Menu(menubar, tearoff=0)
            edit_menu.add_command(label="剪切", accelerator="Command+X", command=_on_cut)
            edit_menu.add_command(label="复制", accelerator="Command+C", command=_on_copy)
            edit_menu.add_command(label="粘贴", accelerator="Command+V", command=_on_paste)
            edit_menu.add_separator()
            edit_menu.add_command(label="全选", accelerator="Command+A", command=_on_select_all)
            menubar.add_cascade(label="编辑", menu=edit_menu)
            root.configure(menu=menubar)
        except Exception:
            pass

    # 3. 输入框右键上下文菜单
    ctx_menu = tk.Menu(root, tearoff=0)
    ctx_target = [None]
    ctx_menu.add_command(label="剪切", command=lambda: _do_cut(ctx_target[0]))
    ctx_menu.add_command(label="复制", command=lambda: _do_copy(ctx_target[0]))
    ctx_menu.add_command(label="粘贴", command=lambda: _do_paste(ctx_target[0]))
    ctx_menu.add_separator()
    ctx_menu.add_command(label="全选", command=lambda: _do_select_all(ctx_target[0]))

    def _show_ctx_menu(event):
        target = _target_text_widget(event.widget)
        if target is None:
            return
        ctx_target[0] = target
        try:
            target.focus_set()
            editable = _is_editable(target)
            ctx_menu.entryconfigure("剪切", state=tk.NORMAL if editable else tk.DISABLED)
            ctx_menu.entryconfigure("粘贴", state=tk.NORMAL if editable else tk.DISABLED)
            ctx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                ctx_menu.grab_release()
            except Exception:
                pass

    for cls in ("Entry", "Text"):
        for btn in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
            root.bind_class(cls, btn, _show_ctx_menu, add=True)
