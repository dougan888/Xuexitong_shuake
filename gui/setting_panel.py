# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.

"""设置页面 — 配置、账号、功能、高级设置的全部 UI 和交互逻辑"""
import subprocess
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from core.browser_engine import AUTO_DRIVER_VALUES
from core.config_manager import AI_MODE_LABEL, is_ai_mode
from core.no_proxy import strip_proxy_env
from core.paths import is_macos, is_windows, resource_path
from core.platform_utils import available_font_families, default_font_family, ui_font
from gui.tooltip import ToolTip

class SettingsPanel:
    def __init__(self, parent, config_manager, change_font,change_text_box,
                 get_font, get_colors, get_theme, show_money=None, root=None,_timer=None,
                 on_courses_updated=None, detect_cmd_builder=None):
        self.timer_end_time = '03:00:00'
        self.timer_start_time = '04:00:00'
        self.parent = parent
        self.config = config_manager
        self.change_font = change_font
        self.change_text_box=change_text_box
        self._get_font = get_font
        self._get_colors = get_colors
        self._get_theme = get_theme
        self._show_money = show_money
        self.root = root
        self._timer=_timer
        self._on_courses_updated = on_courses_updated
        self._detect_cmd_builder = detect_cmd_builder
        self.is_topmost = True
        self.root.wm_attributes("-topmost", self.is_topmost)
        self.radio_var = tk.IntVar(value=1)
        self.dynamic_rows = []
        self.next_row = 5
        self.all_courses = []
        self.data = []
        self.pady = 7
        self._build_ui()

    @property
    def _font(self): return self._get_font()

    @property
    def _colors(self): return self._get_colors()

    @property
    def _theme_colors(self): return self._get_theme()

    def _build_ui(self):
        c = self._colors
        f = self._font
        bg = self._theme_colors[1]

        cfg = ctk.CTkFrame(self.parent, corner_radius=12, border_width=1,
                           fg_color='transparent', border_color="#CBD5E1")
        cfg.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(cfg, text="⚙ 配置设置", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 4))

        ctk.CTkLabel(cfg, text="浏览器:", font=f).grid(row=1, column=0, padx=6, pady=4, sticky="w")
        self.browser_entry = ctk.CTkComboBox(
            cfg, values=['自动选择（推荐）', 'chrome', 'edge'], state='readonly',
            font=f, corner_radius=6, dropdown_fg_color=bg,
            dropdown_hover_color=c[0], button_color=c[0],
            button_hover_color=c[2], command=self._auto_fill_browser_driver)
        self.browser_entry.grid(row=1, column=1, padx=6, pady=4, sticky="w")

        ctk.CTkLabel(cfg, text="驱动地址:", font=f).grid(row=2, column=0, padx=6, pady=4, sticky="w")
        self.browser_driver_entry = ctk.CTkEntry(
            cfg, corner_radius=6, width=140, placeholder_text="留空则自动管理"
        )
        self.browser_driver_entry.grid(row=2, column=1, padx=6, pady=4, sticky="w")
        self.open_file_button = ctk.CTkButton(
            cfg, text="📁  选择文件", width=140, fg_color=c[0],
            hover_color=c[2], corner_radius=6, command=self._select_file)
        self.open_file_button.grid(row=3, column=1, padx=6, pady=4, sticky="w")

        ui = ctk.CTkFrame(self.parent, corner_radius=12, border_width=1,
                          fg_color='transparent', border_color="#CBD5E1")
        ui.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(ui, text="🖥 界面设置", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=6, pady=(8, 4))

        ctk.CTkLabel(ui, text="字体设置:", font=f).grid(row=1, column=0, padx=6, pady=4, sticky="w")
        self.font_entry = ctk.CTkComboBox(
            ui, values=available_font_families(),
            dropdown_fg_color=bg, dropdown_hover_color=c[0], state='readonly',
            font=f, corner_radius=6, button_color=c[0], button_hover_color=c[2])
        self.font_entry.grid(row=1, column=1, padx=6, pady=4, sticky="w")

        ctk.CTkLabel(ui, text="大小设置:", font=f).grid(row=2, column=0, padx=6, pady=4, sticky="w")
        self.size_entry = ctk.CTkComboBox(
            ui, values=['9','10','11','12','13','14','15','16'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], state='readonly',
            font=f, corner_radius=6, button_color=c[0], button_hover_color=c[2])
        self.size_entry.grid(row=2, column=1, padx=6, pady=4, sticky="w")

        ctk.CTkLabel(ui, text="窗口置顶:", font=f).grid(row=3, column=0, padx=6, pady=4, sticky="w")
        self.topmost_check = ctk.CTkSwitch(ui, text="", command=self._toggle_topmost)
        self.topmost_check.grid(row=3, column=1, padx=6, pady=4, sticky="w")
        self.topmost_check.select()

        self._build_account_section(bg, c, f)
        self._build_function_section(bg, c, f)
        self._build_detail_section(bg, c, f)
        self._build_more_settings_window()

        self.save_button = ctk.CTkButton(
            self.parent, text="💾 保存设置", command=self.save,
            font=ui_font(13, "bold"), height=40,
            corner_radius=20, fg_color=c[0], hover_color=c[2])
        self.save_button.grid(row=3, column=0, columnspan=2, pady=20, padx=12)
        self.parent.rowconfigure(3, weight=1)
        ui.rowconfigure(3, weight=1)

    def _toggle_topmost(self):
        if self.topmost_check.get():
            self.is_topmost = False
            self.root.wm_attributes("-topmost", True)
        else:
            self.is_topmost = True
            self.root.wm_attributes("-topmost", False)

    def _build_account_section(self, bg, c, f):
        msg = ctk.CTkFrame(self.parent, corner_radius=12, border_width=1,
                           fg_color='transparent', border_color="#CBD5E1")
        msg.grid(row=2, column=0, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(msg, text="👤 账号信息", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=6, pady=(8, 4))

        ctk.CTkLabel(msg, text="账号:", font=f).grid(row=1, column=0, padx=6, pady=4, sticky="w")
        self.phone_number_entry = ctk.CTkEntry(msg, corner_radius=6, width=140)
        self.phone_number_entry.grid(row=1, column=1, padx=6, pady=4, sticky="w")

        ctk.CTkLabel(msg, text="密码:", font=f).grid(row=2, column=0, padx=6, pady=4, sticky="w")
        self.password_entry = ctk.CTkEntry(msg, show='*', corner_radius=6, width=140)
        self.password_entry.grid(row=2, column=1, padx=(6, 0), pady=4, sticky="w")
        show_img = ctk.CTkImage(light_image=Image.open(resource_path("task", "img", "show.png")), size=(16, 12))
        self.show_pwd_btn = ctk.CTkButton(msg, text="", fg_color='transparent',
                                          image=show_img, command=self._show_password,
                                          font=f, width=5, height=10)
        self.show_pwd_btn.grid(row=2, column=2, padx=0, pady=4, sticky=tk.W)

        ctk.CTkLabel(msg, text="课程名称:", font=f).grid(row=3, column=0, padx=6, pady=4, sticky="w")
        self.cour_entry = ctk.CTkComboBox(
            msg, values=[], state='normal', dropdown_fg_color=bg,
            dropdown_hover_color=c[0], font=f, corner_radius=6, button_color=c[0])
        self.cour_entry.grid(row=3, column=1, padx=6, pady=4, sticky="w")
        add_img = ctk.CTkImage(light_image=Image.open(resource_path("task", "img", "add.png")), size=(18, 19))
        self.add_course_btn = ctk.CTkButton(
            msg, text="", fg_color='transparent', image=add_img,
            command=lambda: self.add_course(''), width=5, height=5)
        self.add_course_btn.grid(row=3, column=2, padx=1, pady=4, sticky=tk.W)
        ToolTip(self.add_course_btn, "添加课程")

        self.detect_courses_btn = ctk.CTkButton(
            msg, text="🔍 检测课程", width=140, height=28,
            fg_color=c[0], hover_color=c[2], corner_radius=6, font=f,
            command=self.detect_courses)
        self.detect_courses_btn.grid(row=4, column=1, padx=6, pady=(2, 6), sticky="w")
        ToolTip(self.detect_courses_btn, "自动获取当前账号的全部课程列表，无需手动输入")
        self.detect_status_label = ctk.CTkLabel(msg, text="", font=ui_font(11), text_color="#64748B")
        self.detect_status_label.grid(row=4, column=0, padx=6, pady=(2, 6), sticky="w")
        self.message_set_frame = msg

    def _build_function_section(self, bg, c, f):
        func = ctk.CTkFrame(self.parent, corner_radius=12, border_width=1,
                            fg_color='transparent', border_color="#CBD5E1")
        func.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(func, text="🚀 功能设置", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=6, pady=(8, 4))
        self.radio_button_1 = ctk.CTkRadioButton(
            func, text="自动刷课答题", variable=self.radio_var, value=1,
            command=self.function_choice, font=f)
        self.radio_button_2 = ctk.CTkRadioButton(
            func, text="自动完成作业", variable=self.radio_var, value=2,
            command=self.function_choice, font=f)
        self.radio_button_3 = ctk.CTkRadioButton(
            func, text="自动完成考试", variable=self.radio_var, value=3,
            command=self.function_choice, font=f)
        self.radio_button_1.grid(row=1, column=1, columnspan=3, padx=12, pady=6, sticky="w")
        self.radio_button_2.grid(row=2, column=1, columnspan=3, padx=12, pady=6, sticky="w")
        self.radio_button_3.grid(row=3, column=1, columnspan=3, padx=12, pady=6, sticky="w")
        # self.function_set_frame = func

    def _build_detail_section(self, bg, c, f):
        det = ctk.CTkFrame(self.parent, corner_radius=12, border_width=1,
                           fg_color='transparent', border_color="#CBD5E1")
        det.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(det, text="🔧 高级设置", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=6, pady=(8, 4))

        self.question_label = ctk.CTkLabel(det, text="章节测验:", font=f)
        self.question_entry = ctk.CTkComboBox(
            det, values=[AI_MODE_LABEL, '随机答题', "不刷题"],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], font=f,
            corner_radius=6, state='readonly', button_color=c[0],
            command=self.shua_ti_choice)

        self.after_finish_question = ctk.CTkLabel(det, text="答完题后:", font=f)
        self.after_finish_question_entry = ctk.CTkComboBox(
            det, values=["仅自动保存", '强制自动提交', '搜到60%的题自动提交',
                         '搜到70%的题自动提交', '搜到80%的题自动提交',
                         '搜到90%的题自动提交', '搜到100%的题自动提交'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], font=f,
            corner_radius=6, state='readonly', button_color=c[0])

        self.vido_question_label = ctk.CTkLabel(det, text="视频题目:", font=f)
        self.vido_question_entry = ctk.CTkComboBox(
            det, values=[AI_MODE_LABEL, '随机答题'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], font=f,
            corner_radius=6, state='readonly', button_color=c[0],
            command=lambda _: self.shua_ti_choice('视频题目'))

        self.discussion_label = ctk.CTkLabel(det, text="讨论:", font=f)
        self.discussion_entry = ctk.CTkComboBox(
            det, values=[AI_MODE_LABEL, '跳过讨论'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], font=f,
            corner_radius=6, state='readonly', button_color=c[0],
            command=lambda _: self.shua_ti_choice('讨论'))

        self.speed_label = ctk.CTkLabel(det, text="倍速设置:", font=f)
        self.speed_entry = ctk.CTkComboBox(
            det, values=['1','2','3','4','5','6','8','10','16'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], font=f,
            corner_radius=6, state='readonly', command=self._hint, button_color=c[0])

        self.API_label = ctk.CTkLabel(det, text="API Key:", font=f)
        self.API_entry = ctk.CTkEntry(det, show='*', corner_radius=6)
        ToolTip(self.API_entry, "支持腾讯云 DeepSeek / 混元、DeepSeek 官方及任意 OpenAI 兼容接口")
        show_img = ctk.CTkImage(light_image=Image.open(resource_path("task", "img", "show.png")), size=(16, 12))
        self.show_api_btn = ctk.CTkButton(det, text="", fg_color='transparent',
                                          image=show_img, command=self._show_api,
                                          font=f, width=5, height=10)

        self.ai_config_btn = ctk.CTkButton(
            det, text="🤖 AI 参数配置", font=ui_font(12, "bold"),
            fg_color='transparent', text_color=c[0], hover_color=c[1], width=20,
            command=self._open_ai_config_dialog)
        ToolTip(self.ai_config_btn, "自定义 Base URL、Model、Temperature 等 AI 接口参数并测试连通性")

        self.more_settings_btn = ctk.CTkButton(
            det, text="更多设置", font=ui_font(13, "bold"),
            fg_color='transparent',  text_color=c[0],hover_color=c[1],width=20,
            command=self._open_more_settings)
        ToolTip(self.more_settings_btn, "打开更多高级设置窗口")

        self.homework_label = ctk.CTkLabel(det, text="选择作业:", font=f)
        self.homework_entry = ctk.CTkComboBox(
            det, values=['手动选择', '自动选择'],
            dropdown_fg_color=bg, dropdown_hover_color=c[0], state='readonly',
            font=f, corner_radius=6, command=self._prompt, button_color=c[0])

    def _build_more_settings_window(self):
        c = self._colors
        f = self._font
        bg = self._theme_colors[1]
        self.more_win = ctk.CTkToplevel(self.root)
        self.more_win.title("更多设置")
        self.more_win.geometry("390x220")
        self.more_win.withdraw()
        self.more_win.protocol("WM_DELETE_WINDOW", self.more_win.withdraw)
        det = ctk.CTkFrame(self.more_win,  border_width=1,
                           fg_color=c[1], border_color="#CBD5E1")
        det.pack(fill="both", expand=True)
        ctk.CTkLabel(det, text="🔧 更多设置", font=ui_font(13, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 4))

        self.pass_face_label = ctk.CTkLabel(det, text="跳过人脸:", font=f)
        self.pass_face_check = ctk.CTkSwitch(det, text="",)
        ToolTip(self.pass_face_check, "只有当你的课程需要人脸认证时才开启")

        self.multi_device_label = ctk.CTkLabel(det, text="多端学习:", font=f)
        self.multi_device_check = ctk.CTkSwitch(det, text="", width=20, command=self._warn)
        ToolTip(self.multi_device_check, "解除多端学习监控，可同时刷多门课程")

        self.pass_vido_label = ctk.CTkLabel(det, text='秒过视频:', font=f)
        self.pass_vido_check = ctk.CTkSwitch(det, text="", command=self._change_speed)
        ToolTip(self.pass_vido_check, "只有在视频可以拖动进度条的情况下\n才会有效")

        self.lock_screen_label = ctk.CTkLabel(det, text="防锁屏:", font=f)
        self.lock_screen_check = ctk.CTkSwitch(det, text="", width=20)

        self.timer_label = ctk.CTkLabel(det, text='定时刷课:', font=f)
        self.timer_check = ctk.CTkSwitch(det, text="", command=self.open_timer_window)

        self.email_label = ctk.CTkLabel(det, text='邮箱通知:', font=f)
        self.email_box = ctk.CTkFrame(det, fg_color='transparent')
        self.email_check = ctk.CTkSwitch(self.email_box, text="",
                                         command=self._toggle_email_notify, width=20)
        self.email_check.pack(side='left')
        self.email_config_btn = ctk.CTkButton(
            self.email_box, text='⚙', width=20, height=24, corner_radius=6,
            font=ui_font(12), fg_color='transparent', hover_color='#E5E7EB',
            text_color='#374151', command=self._open_email_dialog)
        self.email_config_btn.pack(side='left', padx=(2, 0))
        ToolTip(self.email_check, "开启后：开始刷课、完成一个章节、程序报错时都会发邮件提醒\n"
                                  "点击右侧 ⚙ 可修改邮箱和授权码")
        #复习模式
        self.review_mode_label = ctk.CTkLabel(det, text='复习模式:', font=f)
        self.review_mode_check = ctk.CTkSwitch(det, text="", width=20)
        ToolTip(self.review_mode_check, "开启后：会从头开始学习所有任务点，可用于刷学习次数")

        self.pass_face_label.grid(row=1, column=1, padx=5, pady=5, sticky=tk.W)
        self.pass_face_check.grid(row=1, column=2, padx=0, pady=5, sticky=tk.W)
        self.multi_device_label.grid(row=1, column=3, padx=5, pady=5, sticky=tk.W)
        self.multi_device_check.grid(row=1, column=4, padx=0, pady=5, sticky=tk.W)
        self.pass_vido_label.grid(row=2, column=1, padx=5, pady=5, sticky=tk.W)
        self.pass_vido_check.grid(row=2, column=2, padx=0, pady=5, sticky=tk.W)
        self.lock_screen_label.grid(row=2, column=3, padx=5, pady=5, sticky=tk.E)
        self.lock_screen_check.grid(row=2, column=4, padx=0, pady=5, sticky=tk.W)
        self.timer_label.grid(row=3, column=1, padx=5, pady=5, sticky=tk.W)
        self.timer_check.grid(row=3, column=2, padx=0, pady=5, sticky=tk.W)
        self.email_label.grid(row=3, column=3, padx=5, pady=5, sticky=tk.W)
        self.email_box.grid(row=3, column=4, padx=0, pady=5, sticky=tk.W)
        self.review_mode_label.grid(row=4, column=1, padx=5, pady=5, sticky=tk.W)
        self.review_mode_check.grid(row=4, column=2, padx=0, pady=5, sticky=tk.W)
        self.detail_set_frame = det

    def _open_more_settings(self):
        self.more_win.deiconify()
        self.more_win.lift()

    def open_timer_window(self):
        if self.timer_check.get():
            self._timer.open(self.timer_start_time, self.timer_end_time)
        else:
            self._timer.cancel()

    # ---------- 邮箱通知 ----------
    def _open_email_dialog(self):
        """打开邮箱配置弹窗；返回是否保存成功"""
        try:
            from gui.email_dialog import EmailNotifyDialog
        except Exception as exc:
            messagebox.showerror('错误', f'无法加载邮箱配置窗口：{exc}')
            return False
        dialog = EmailNotifyDialog(self.root, self.config, self._font, self._colors)
        ok = dialog.show()
        if ok:
            self.email_check.select()
            # 配置弹窗直接写了磁盘，这里同步一下内存缓存
            try:
                self.config.load_account()
            except Exception:
                pass
        return ok

    def _toggle_email_notify(self):
        """开关：开启时弹配置窗，取消则回退"""
        if self.email_check.get():
            if not self._open_email_dialog():
                self.email_check.deselect()
                self.config.save_email_config(enabled=0)
        else:
            self.config.save_email_config(enabled=0)

    def _warn(self):
        if self.multi_device_check.get():
            tk.messagebox.showwarning('警告','请谨慎开启，开启后有可能会清空课程进度，甚至直接挂科，'
                                         '如果不是实在刷不完，还请老老实实一科一科的刷,一切后果自负')

    def _change_speed(self):
        if self.pass_vido_check.get():
            self.speed_entry.set('1')
            self.speed_entry.configure(state='disabled')
            messagebox.showinfo('提示', '只有在视频可以拖动进度条的情况下才会有效')
        else:
            self.speed_entry.configure(state='normal')

    def add_course(self, cour_name):
        row = self.next_row
        self.next_row += 1
        if row >= 7:
            messagebox.showwarning('警告', '最多只能添加3门课程')
            self.next_row -= 1
            return
        c, f, bg = self._colors, self._font, self._theme_colors[1]
        entry = ctk.CTkComboBox(
            self.message_set_frame, values=self.data, state='normal',
            dropdown_fg_color=bg, dropdown_hover_color=c[0],
            font=f, corner_radius=6, button_color=c[0])
        entry.set(cour_name)
        entry.grid(row=row, column=1, padx=6, pady=4, sticky="w")
        del_btn = ctk.CTkButton(
            self.message_set_frame, text="✖", width=20,
            fg_color="#F87171", hover_color="#EF4444",
            command=lambda: self._delete_course_row(entry, del_btn, row))
        del_btn.grid(row=row, column=2, padx=2, pady=4, sticky=tk.W)
        tip = ToolTip(del_btn, "删除该课程")
        self.dynamic_rows.append((entry, del_btn, row, tip))
        if row == 6 and len(self.dynamic_rows) >= 2:
            prev_entry, prev_del_btn, prev_row, prev_tip = self.dynamic_rows[-2]
            prev_del_btn.configure(state='disabled')
            prev_tip.set_text("请先删除最后一个课程")

    def _delete_course_row(self, entry, del_btn, row):
        entry.destroy()
        del_btn.destroy()
        for i, (e, d, r, tip) in enumerate(self.dynamic_rows):
            if e == entry:
                self.dynamic_rows.pop(i)
                break
        self.next_row -= 1
        if self.next_row == 6 and len(self.dynamic_rows) >= 1:
            last_entry, last_del_btn, last_row, last_tip = self.dynamic_rows[-1]
            last_del_btn.configure(state='normal')
            last_tip.set_text("删除该课程")

    def function_choice(self):
        if self.radio_var.get() == 1:
            self._show_brush_mode()
        elif self.radio_var.get() == 2:
            self._show_homework_mode()
        else:
            messagebox.showinfo('提示', '该功能还在开发中...,敬请期待')
            self.radio_var.set(1)
            self.function_choice()

    def _show_brush_mode(self):
        self.question_label.configure(text='章节测验:')
        self.question_label.grid(row=4, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.question_entry.grid(row=4, column=2, padx=5, pady=self.pady, sticky=tk.W)
        if is_ai_mode(self.question_entry.get()):
            self.after_finish_question.grid(row=5, column=1, padx=5, pady=self.pady, sticky=tk.W)
            self.after_finish_question_entry.grid(row=5, column=2, padx=5, pady=self.pady, sticky=tk.W)
        else:
            self.after_finish_question.grid_forget()
            self.after_finish_question_entry.grid_forget()
        self.after_finish_question_entry.configure(values=[
            "仅自动保存", '强制自动提交', '搜到60%的题自动提交',
            '搜到70%的题自动提交', '搜到80%的题自动提交',
            '搜到90%的题自动提交', '搜到100%的题自动提交'])
        self.vido_question_label.grid(row=6, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.vido_question_entry.grid(row=6, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.discussion_label.grid(row=7, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.discussion_entry.grid(row=7, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.question_entry.configure(values=[AI_MODE_LABEL, '随机答题', '不刷题'])
        if any(is_ai_mode(e.get()) for e in
               [self.question_entry, self.vido_question_entry, self.discussion_entry]):
            self.API_label.grid(row=8, column=1, padx=5, pady=self.pady, sticky=tk.W)
            self.API_entry.grid(row=8, column=2, padx=5, pady=self.pady, sticky=tk.W)
            self.show_api_btn.grid(row=8, column=3, pady=self.pady, sticky=tk.W)
        else:
            for w in [self.API_label, self.API_entry, self.show_api_btn]:
                w.grid_forget()
        self.speed_label.grid(row=9, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.speed_entry.grid(row=9, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.more_settings_btn.grid(row=10, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.ai_config_btn.grid(row=10, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.homework_label.grid_forget()
        self.homework_entry.grid_forget()

    def _show_homework_mode(self):
        self.question_label.configure(text='作业答题')
        self.question_label.grid(row=4, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.question_entry.grid(row=4, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.question_entry.set(AI_MODE_LABEL)
        self.question_entry.configure(values=[AI_MODE_LABEL])
        self.after_finish_question.grid(row=5, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.after_finish_question_entry.grid(row=5, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.after_finish_question_entry.set('仅自动保存')
        self.after_finish_question_entry.configure(values=['仅自动保存'])
        self.API_label.grid(row=7, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.API_entry.grid(row=7, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.show_api_btn.grid(row=7, column=3, pady=self.pady, sticky=tk.W)
        self.homework_label.grid(row=9, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.homework_entry.grid(row=9, column=2, padx=5, pady=self.pady, sticky=tk.W)
        self.more_settings_btn.grid(row=10, column=1, padx=5, pady=self.pady, sticky=tk.W)
        self.ai_config_btn.grid(row=10, column=2, padx=5, pady=self.pady, sticky=tk.W)
        for w in [self.speed_label, self.speed_entry,
                  self.vido_question_label, self.vido_question_entry,
                  self.discussion_label, self.discussion_entry]:
            w.grid_forget()

    def shua_ti_choice(self, event=None):
        if self.question_entry.get() == '随机答题' and event not in ('视频题目', '讨论'):
            messagebox.showinfo('提示', '请谨慎选择，只有在章节测验不计入总成绩的情况下才能使用...')
        if not is_ai_mode(self.question_entry.get()):
            self.after_finish_question.grid_forget()
            self.after_finish_question_entry.grid_forget()
        else:
            self.after_finish_question.grid(row=5, column=1, padx=5, pady=self.pady, sticky=tk.W)
            self.after_finish_question_entry.grid(row=5, column=2, padx=5, pady=self.pady, sticky=tk.W)
        need_api = any(is_ai_mode(e.get()) for e in
                       [self.question_entry, self.vido_question_entry, self.discussion_entry])
        if need_api:
            if is_ai_mode(self.vido_question_entry.get()) and event == '视频题目':
                messagebox.showinfo('提示', '用于完成视频中弹出的题目...'
                                            '只有在选错答案会回退视频的情况下才建议使用 AI 智能答题，一般情况请使用随机答题,没有任何影响')
            self.API_label.grid(row=8, column=1, padx=5, pady=5, sticky=tk.W)
            self.API_entry.grid(row=8, column=2, padx=5, pady=5, sticky=tk.W)
            self.show_api_btn.grid(row=8, column=3, pady=5, sticky=tk.W)
        else:
            for w in [self.API_label, self.API_entry, self.show_api_btn]:
                w.grid_forget()

    def _open_ai_config_dialog(self):
        from gui.ai_config_dialog import AIConfigDialog

        def _sync_key(new_key):
            self.API_entry.delete(0, tk.END)
            self.API_entry.insert(0, new_key)

        dialog = AIConfigDialog(self.root, self.config, self._font, self._colors, on_saved=_sync_key)
        dialog.show()

    def _auto_fill_browser_driver(self, choice):
        self.browser_driver_entry.configure(state='normal')
        self.browser_driver_entry.delete(0, tk.END)
        if choice in ("自动选择（推荐）", "不指定浏览器"):
            self.browser_driver_entry.insert(0, "自动管理（无需填写）")
            self.browser_driver_entry.configure(state='disabled')
        elif is_windows() and choice == "edge":
            self.browser_driver_entry.insert(0, r"edgedriver_win64\msedgedriver.exe")
        elif is_macos():
            self.browser_driver_entry.insert(0, "自动管理（无需填写）")

    def _select_file(self):
        if is_windows():
            filetypes = [("可执行文件", "*.exe"), ("所有文件", "*.*")]
        else:
            filetypes = [("所有文件", "*")]
        path = filedialog.askopenfilename(title="选择浏览器驱动文件", filetypes=filetypes)
        if path:
            self.browser_driver_entry.configure(state='normal')
            self.browser_driver_entry.delete(0, tk.END)
            self.browser_driver_entry.insert(tk.END, path)

    def _show_password(self):
        self.password_entry.configure(
            show='' if self.password_entry.cget('show') == '*' else '*')

    def _show_api(self):
        self.API_entry.configure(
            show='' if self.API_entry.cget('show') == '*' else '*')

    def _hint(self, speed):
        if int(speed) > 2:
            messagebox.showinfo('提示', '倍数过高，已完成的任务点可能会被清空，请谨慎使用')

    def _prompt(self, choice):
        if choice == '自动选择':
            messagebox.showinfo('提示', '默认会从第一个未完成的作业开始刷...')
        else:
            messagebox.showinfo('提示', '到达作业页面后请手动选择您要刷的作业...')

    def _apply_course_list(self, phone: str, names: list[str], show_popup: bool = True):
        self.data = list(names)
        self.cour_entry.configure(values=tuple(self.data))
        for entry, _, _, _ in self.dynamic_rows:
            entry.configure(values=tuple(self.data))
        if self.data and not self.cour_entry.get().strip():
            self.cour_entry.set(self.data[0])
        if callable(self._on_courses_updated):
            try:
                self._on_courses_updated(self.data)
            except Exception:
                pass
        if show_popup:
            messagebox.showinfo(
                '检测完成',
                f'共检测到 {len(self.data)} 门课程，已自动填入下拉列表！\n'
                '请直接在「课程名称」下拉框选择你要刷的课并点击「保存设置」。',
            )

    def _persist_basic_account_for_detect(self, phone: str, password: str) -> dict:
        account = dict(self.config.get_account() or {})
        account['user_notice'] = 'False'
        browser_choice = self.browser_entry.get() or '自动选择（推荐）'
        account['browser'] = browser_choice
        raw_driver = self.browser_driver_entry.get().strip()
        if browser_choice in ('自动选择（推荐）', '不指定浏览器') or raw_driver in AUTO_DRIVER_VALUES:
            account['driver_path'] = ''
        else:
            account['driver_path'] = raw_driver
        account['phone_number'] = phone
        account['password'] = password
        self.config.save_account(account)
        return account

    def detect_courses(self):
        phone = self.phone_number_entry.get().replace('\n', '').strip()
        password = self.password_entry.get().replace('\n', '').strip()
        if not phone or not password:
            messagebox.showwarning('提示', '请先填写学习通手机号和密码，再点击「检测课程」')
            return

        self.detect_courses_btn.configure(state='disabled', text='检测中...')
        self.detect_status_label.configure(text='正在拉取课程...', text_color='#0284C7')

        def _ui_safe(fn):
            try:
                if self.root and self.root.winfo_exists():
                    self.root.after(0, fn)
            except Exception:
                pass

        def _browser_detect_worker():
            self._persist_basic_account_for_detect(phone, password)
            if callable(self._detect_cmd_builder):
                cmd = self._detect_cmd_builder()
            else:
                import sys
                cmd = [sys.executable, 'main.py', '--detect-courses']
            env = strip_proxy_env(os.environ.copy()) if 'os' in globals() else None
            if env is None:
                import os as _os
                env = strip_proxy_env(_os.environ.copy())
            env['PYTHONUTF8'] = '1'
            env['PYTHONUNBUFFERED'] = '1'
            try:
                proc = subprocess.run(cmd, env=env, timeout=180)
                fetched = self.config.load_courses(phone)
                def _done():
                    self.detect_courses_btn.configure(state='normal', text='🔍 检测课程')
                    if fetched:
                        self.detect_status_label.configure(
                            text=f'已检测 {len(fetched)} 门', text_color='#16A34A')
                        self._apply_course_list(phone, fetched, show_popup=True)
                    else:
                        self.detect_status_label.configure(text='未获取到课程', text_color='#DC2626')
                        messagebox.showwarning('提示', f'浏览器检测完成（退出码 {proc.returncode}），暂未获取到课程。')
                _ui_safe(_done)
            except Exception as exc:
                def _err():
                    self.detect_courses_btn.configure(state='normal', text='🔍 检测课程')
                    self.detect_status_label.configure(text='检测失败', text_color='#DC2626')
                    messagebox.showerror('检测失败', f'浏览器检测异常：{exc}')
                _ui_safe(_err)

        def _fast_worker():
            try:
                from task.xxt import courses as xxt_courses, login as xxt_login
                client, msg = xxt_login.do_login(phone, password)
                if client is not None:
                    fetched_objs = xxt_courses.get_courses(client)
                    names = [c.course_name for c in (fetched_objs or []) if getattr(c, 'course_name', '').strip()]
                    if names:
                        self.config.save_courses(phone, names)
                        merged = self.config.load_courses(phone) or names
                        def _ok():
                            self.detect_courses_btn.configure(state='normal', text='🔍 检测课程')
                            self.detect_status_label.configure(
                                text=f'已检测 {len(merged)} 门', text_color='#16A34A')
                            self._apply_course_list(phone, merged, show_popup=True)
                        _ui_safe(_ok)
                        return
                    fail_reason = '登录成功但未找到在修课程'
                else:
                    fail_reason = msg or '接口登录未通过'
            except Exception as exc:
                fail_reason = str(exc)

            def _ask_browser():
                self.detect_courses_btn.configure(state='normal', text='🔍 检测课程')
                self.detect_status_label.configure(text='需浏览器检测', text_color='#D97706')
                if messagebox.askyesno(
                    '切换浏览器检测',
                    f'免浏览器极速获取未成功（{fail_reason}）。\n\n'
                    '是否打开浏览器自动登录（或扫码）后检测您的课程列表？',
                ):
                    self.detect_courses_btn.configure(state='disabled', text='浏览器检测中...')
                    self.detect_status_label.configure(text='请在浏览器完成登录', text_color='#0284C7')
                    threading.Thread(target=_browser_detect_worker, daemon=True).start()

            _ui_safe(_ask_browser)

        threading.Thread(target=_fast_worker, daemon=True).start()

    def save(self):
        account = dict(self.config.get_account() or {})
        if not self._validate():
            return
        account['user_notice'] = 'False'
        browser_choice = self.browser_entry.get()
        account['browser'] = browser_choice
        raw_driver = self.browser_driver_entry.get().strip()
        if browser_choice in ('自动选择（推荐）', '不指定浏览器') or raw_driver in AUTO_DRIVER_VALUES:
            account['driver_path'] = ''
        else:
            account['driver_path'] = raw_driver
        account['phone_number'] = self.phone_number_entry.get().replace('\n', '').strip()
        account['password'] = self.password_entry.get().replace('\n', '')
        first_course = self.cour_entry.get().replace('\n', '').strip()
        courses = [first_course] if first_course else []
        courses += [e.get().strip() for e, _, _, _ in self.dynamic_rows if e.get().replace('\n', '').strip()]
        self.all_courses = courses if courses else ['']
        account['cour'] = self.all_courses
        account['choice'] = self.question_entry.get()
        account['after_finish_question'] = self.after_finish_question_entry.get()
        account['video_title_choice'] = self.vido_question_entry.get()
        account['discussion_choice'] = self.discussion_entry.get()
        account['API'] = self.API_entry.get().strip()
        account['speed'] = self.speed_entry.get()
        account['homework'] = self.homework_entry.get()
        account['task_type'] = '章节' if self.radio_var.get() == 1 else '作业'
        account['font_type'] = self.font_entry.get()
        account['font_size'] = self.size_entry.get()
        account['pass_face'] = self.pass_face_check.get()
        account['multi_device'] = self.multi_device_check.get()
        account['pass_vido'] = self.pass_vido_check.get()
        account['lock_screen'] = self.lock_screen_check.get()
        account['radio_var'] = self.radio_var.get()
        account['email_notify'] = int(self.email_check.get())
        account['review'] = int(self.review_mode_check.get())

        if self.config.save_account(account):
            if courses:
                self.config.save_courses(account['phone_number'], courses)
            if not courses:
                messagebox.showinfo(
                    '账号已保存',
                    '账号密码已保存！\n请点击「🔍 检测课程」自动获取课程列表，然后从下拉框选择课程。',
                )
            else:
                messagebox.showinfo('', '保存成功')
            self.change_font()
            self.change_text_box(self.all_courses, self.multi_device_check.get())
            self.root.update()
        else:
            messagebox.showerror('警告', '保存失败，请检查配置目录写入权限')

    def _validate(self):
        checks = [
            (self.browser_entry.get(), '请选择浏览器'),
            (self.phone_number_entry.get().strip(), '请填写手机号'),
            (self.password_entry.get(), '请填写密码'),
            (self.question_entry.get(), '请完成章节测验刷题设置'),
        ]
        for val, msg in checks:
            if not val:
                messagebox.showerror('警告', msg)
                return False
        if self.after_finish_question_entry.get() == '' and is_ai_mode(self.question_entry.get()):
            messagebox.showerror('警告', '请完成答完题后的设置')
            return False
        if self.radio_var.get() == 1:
            if not self.vido_question_entry.get():
                messagebox.showerror('警告', '请完成视频题目设置')
                return False
            if not self.discussion_entry.get():
                messagebox.showerror('警告', '请完成讨论设置')
                return False
            if not self.speed_entry.get():
                messagebox.showerror('警告', '请填写倍数')
                return False
        if self.radio_var.get() == 2 and not self.homework_entry.get():
            messagebox.showerror('警告', '请填写作业选择形式')
            return False
        api = self.API_entry.get().strip()
        has_course = bool(self.cour_entry.get().strip())
        if any(is_ai_mode(e.get()) for e in
               [self.question_entry, self.vido_question_entry, self.discussion_entry]):
            if not api and has_course:
                messagebox.showerror('警告', '请填写 API Key（或点击「AI 参数配置」设置，或暂选“不刷题/随机答题”）')
                return False
        return True

    def load_data(self, data):
        self.data = data
        account = self.config.get_account()
        self.cour_entry.configure(values=tuple(data))
        browser_val = account.get('browser', '')
        if browser_val in ('', '不指定浏览器'):
            browser_val = '自动选择（推荐）'
        self.browser_entry.set(browser_val)
        driver_val = account.get('driver_path', '')
        if browser_val == '自动选择（推荐）':
            self.browser_driver_entry.insert(0, '自动管理（无需填写）')
            self.browser_driver_entry.configure(state=tk.DISABLED)
        elif not driver_val or (not is_windows() and driver_val.lower().endswith('.exe')):
            self.browser_driver_entry.insert(0, '自动管理（无需填写）')
        else:
            self.browser_driver_entry.insert(0, driver_val)

        api_val = account.get('API', '') or ''
        self.API_entry.insert(0, api_val)
        self.speed_entry.set(account.get('speed') or '2')
        self.phone_number_entry.insert(0, account.get('phone_number', ''))
        self.password_entry.insert(0, account.get('password', ''))
        self.cour_entry.set(account.get('cour', [''])[0])

        choice_val = account.get('choice', '')
        if choice_val == 'DeepSeek AI':
            choice_val = AI_MODE_LABEL
        elif not choice_val:
            choice_val = AI_MODE_LABEL if api_val else '不刷题'
        self.question_entry.set(choice_val)

        self.after_finish_question_entry.set(account.get('after_finish_question') or '仅自动保存')
        self.timer_start_time = account.get('timer_start', '04:00:00')
        self.timer_end_time = account.get('timer_end', '03:00:00')

        vido_choice = account.get('video_title_choice', '')
        if vido_choice == 'DeepSeek AI':
            vido_choice = AI_MODE_LABEL
        elif not vido_choice:
            vido_choice = '随机答题'
        self.vido_question_entry.set(vido_choice)

        disc_choice = account.get('discussion_choice', '')
        if disc_choice == 'DeepSeek AI':
            disc_choice = AI_MODE_LABEL
        elif not disc_choice:
            disc_choice = '跳过讨论'
        self.discussion_entry.set(disc_choice)

        self.homework_entry.set(account.get('homework') or '手动选择')
        self.radio_var.set(account.get('radio_var', 1))
        for attr, key in [('pass_face_check', 'pass_face'), ('multi_device_check', 'multi_device'),
                          ('pass_vido_check', 'pass_vido'), ('lock_screen_check', 'lock_screen'),
                          ('timer_check', 'timer_active'), ('email_check', 'email_notify'), ('review_mode_check', 'review')]:
            getattr(self, attr).select() if account.get(key, 0) else getattr(self, attr).deselect()
        try:
            self.font_entry.set(account.get('font_type') or default_font_family())
            self.size_entry.set(account.get('font_size') or '12')
            self.change_font()
        except Exception:
            pass
        self.function_choice()
        for name in account.get('cour', [])[1:]:
            if name:
                self.add_course(name)

    @property
    def comboboxes(self):
        return [self.speed_entry, self.question_entry, self.cour_entry,
                self.size_entry, self.homework_entry, self.font_entry,
                self.browser_entry, self.vido_question_entry,
                self.discussion_entry, self.after_finish_question_entry]

    @property
    def switches(self):
        return [self.topmost_check, self.pass_face_check, self.timer_check,self.review_mode_check,
                self.multi_device_check, self.lock_screen_check, self.pass_vido_check,
                self.email_check]

    @property
    def buttons(self):
        return [self.save_button, self.open_file_button]