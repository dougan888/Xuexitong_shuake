# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.

from __future__ import annotations

import threading
import time
import tkinter as tk
import customtkinter as ctk

from core.platform_utils import set_window_icon
from task.xxt import courses, login as login_mod, monitor, storage

sign_txt = None


def bootstrap(phone: str = None, password: str = None):
    """获取可用会话: 优先用本地保存的信息, 否则使用账号密码登录"""
    client = login_mod.restore_client(sign_text=sign_txt)
    if client is not None:
        storage.log(
            "已使用本地保存的登录信息(%s), 无需重新输入账号密码" % (client.name or client.uid),
            sign_text=sign_txt,
        )
        return client

    if not phone or not password:
        storage.log("未配置学习通账号或密码，请先在设置页保存后重试", sign_text=sign_txt)
        return None

    client, msg = login_mod.do_login(phone, password)
    if client is not None:
        storage.log(msg, sign_text=sign_txt)
        storage.log("登录信息已保存, 下次启动免输入", sign_text=sign_txt)
        return client

    storage.log("登录失败: %s（请检查账号密码后重试）" % msg, sign_text=sign_txt)
    return None


def main(phone: str = None, password: str = None, course: str = None) -> int:
    client = bootstrap(phone=phone, password=password)
    if client is None:
        storage.log("未获得有效登录, 退出", sign_text=sign_txt)
        return 1

    try:
        started = time.time()
        handled = monitor.scan_and_sign_once(client, course, sign_text=sign_txt)
        storage.log("本轮完成 %d 个签到, 耗时 %.1f 秒" % (len(handled), time.time() - started), sign_text=sign_txt)
    except KeyboardInterrupt:
        storage.log("已手动停止", sign_text=sign_txt)
    return 0


def start_sign_monitor(account, course, sign_text=None):
    global sign_txt
    sign_txt = sign_text
    phone = account.get("phone_number", "")
    password = account.get("password", "")
    main(phone=phone, password=password, course=course)


class SignWindow:
    def __init__(self, master, account_info, font, auto_sign_btn, button_color, button_hover_color):
        self.master = master
        self.account_info = account_info
        self.stop_event = threading.Event()
        self.monitor_thread = None
        self.all_courses = []
        self.auto_sign_btn = auto_sign_btn
        self.auto_sign_btn.configure(state=tk.DISABLED)

        self.window = ctk.CTkToplevel(master)
        set_window_icon(self.window)
        self.window.title("自动签到监控")
        self.window.geometry("380x280")
        self.window.resizable(True, True)
        self.window.after(100, self.window.lift)
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)

        self.btn_frame = ctk.CTkFrame(self.window, fg_color='transparent')
        self.btn_frame.pack(fill=tk.X, padx=10, pady=(10, 0))

        self.sign_text = ctk.CTkTextbox(self.window, font=font, border_width=1)
        self.sign_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.hint_label = ctk.CTkLabel(
            self.btn_frame,
            font=ctk.CTkFont(size=11),
            text="提示：暂时只能自动完成常规签到和位置签到，其余的需手动签到",
            fg_color='transparent',
            text_color='gray',
        )
        self.hint_label.pack(side=tk.TOP, anchor=tk.W, pady=(0, 5))

        self.button_row = ctk.CTkFrame(self.btn_frame, fg_color='transparent')
        self.button_row.pack(side=tk.TOP, fill=tk.X)

        self.start_btn = ctk.CTkButton(
            self.button_row,
            text="▶ 启动自动签到",
            font=font,
            fg_color=button_color,
            hover_color=button_hover_color,
            state=tk.DISABLED,
            command=self.start_monitor,
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.stop_btn = ctk.CTkButton(
            self.button_row,
            text="■ 关闭自动签到",
            font=font,
            fg_color="#F87171",
            hover_color="#EF4444",
            state=tk.DISABLED,
            command=self.stop_monitor,
        )
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        self.course_row = ctk.CTkFrame(self.btn_frame, fg_color='transparent')
        self.course_row.pack(side=tk.TOP, fill=tk.X, pady=(5, 5))

        self.course_label = ctk.CTkLabel(self.course_row, font=font, text="签到课程：")
        self.course_label.pack(side=tk.LEFT)

        self.course_entry = ctk.CTkComboBox(
            self.course_row,
            font=font,
            width=210,
            values=["正在加载课程..."],
            state='disabled',
        )
        self.course_entry.pack(side=tk.LEFT, padx=(5, 0))
        self.course_entry.set("正在加载课程...")

        threading.Thread(target=self._load_courses_async, daemon=True).start()

    def _load_courses_async(self):
        global sign_txt
        sign_txt = self.sign_text
        try:
            client = bootstrap(
                phone=self.account_info.get("phone_number", ""),
                password=self.account_info.get("password", ""),
            )
            if client is None:
                self._safe_ui(lambda: self._on_courses_loaded([], "登录失败，请检查账号密码"))
                return
            fetched = courses.get_courses(client)
            self._safe_ui(lambda: self._on_courses_loaded(fetched, None))
        except Exception as exc:
            self._safe_ui(lambda: self._on_courses_loaded([], f"加载课程失败: {exc}"))

    def _safe_ui(self, fn):
        try:
            if self.window.winfo_exists():
                self.window.after(0, fn)
        except Exception:
            pass

    def _on_courses_loaded(self, fetched_courses, error_msg):
        if not self.window.winfo_exists():
            return
        if error_msg:
            self.course_entry.configure(values=[""], state='readonly')
            self.course_entry.set("")
            self.sign_text.insert(tk.END, f"[错误] {error_msg}\n")
            return
        self.all_courses = fetched_courses or []
        names = [c.course_name for c in self.all_courses]
        self.course_entry.configure(values=names, state='readonly')
        self.course_entry.set(names[0] if names else "")
        self.start_btn.configure(state=tk.NORMAL)

    def start_monitor(self):
        self.stop_event.clear()
        self.sign_text.delete('1.0', tk.END)

        selected_name = self.course_entry.get()
        if not selected_name or selected_name == "正在加载课程...":
            self.sign_text.insert(tk.END, "[错误] 请选择要签到的课程\n")
            return

        def run():
            try:
                for course_obj in self.all_courses:
                    if course_obj.course_name == selected_name:
                        start_sign_monitor(self.account_info, course_obj, self.sign_text)
                        break
            except Exception as e:
                self._safe_ui(lambda: self.sign_text.insert(tk.END, f"[错误] 监控启动失败: {e}\n"))
                self._safe_ui(lambda: self.sign_text.see(tk.END))

        self.monitor_thread = threading.Thread(target=run, daemon=True)
        self.monitor_thread.start()
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)

    def stop_monitor(self):
        self.stop_event.set()
        try:
            if self.window.winfo_exists():
                self.sign_text.insert(tk.END, "自动签到已关闭\n")
                self.stop_btn.configure(state=tk.DISABLED)
                self.start_btn.configure(state=tk.NORMAL if self.all_courses else tk.DISABLED)
        except Exception:
            pass

    def on_close(self):
        self.stop_monitor()
        try:
            self.window.destroy()
        except Exception:
            pass
        try:
            self.auto_sign_btn.configure(state=tk.NORMAL)
        except Exception:
            pass
