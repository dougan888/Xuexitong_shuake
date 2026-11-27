# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""自定义 AI 接口参数配置弹窗（支持腾讯云 DeepSeek/混元、DeepSeek 官方及任意 OpenAI 兼容 API）"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from core.config_manager import AI_PRESETS
from core.platform_utils import position_window_safely, set_window_icon, ui_font


class AIConfigDialog:
    """AI 接口参数配置弹窗"""

    def __init__(self, parent, config_manager, font, colors, on_saved=None):
        self.parent = parent
        self.config = config_manager
        self._font = font
        self._colors = colors
        self._on_saved = on_saved
        self._saved = False
        self.win = None

    def show(self) -> bool:
        c = self._colors
        f = self._font
        cfg = self.config.get_ai_config()

        self.win = ctk.CTkToplevel(self.parent)
        self.win.title("AI 接口参数配置")
        self.win.geometry("460x410")
        self.win.resizable(False, False)
        set_window_icon(self.win)
        position_window_safely(self.win, 460, 410)
        self.win.transient(self.parent)
        self.win.grab_set()

        body = ctk.CTkFrame(self.win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=14)

        ctk.CTkLabel(
            body,
            text="支持腾讯云 DeepSeek / 混元、DeepSeek 官方及任意 OpenAI 兼容接口",
            font=ui_font(12),
            text_color="#475569",
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        # 预设平台
        ctk.CTkLabel(body, text="接口预设:", font=f).grid(row=1, column=0, sticky="w", pady=6)
        preset_names = list(AI_PRESETS.keys())
        self.provider_combo = ctk.CTkComboBox(
            body,
            values=preset_names,
            state="readonly",
            width=290,
            font=f,
            corner_radius=6,
            button_color=c[0],
            button_hover_color=c[2],
            command=self._on_preset_changed,
        )
        current_provider = cfg.get("provider", "DeepSeek 官方")
        if current_provider not in preset_names:
            current_provider = "自定义 OpenAI 兼容"
        self.provider_combo.set(current_provider)
        self.provider_combo.grid(row=1, column=1, columnspan=2, sticky="w", pady=6, padx=(8, 0))

        # Base URL
        ctk.CTkLabel(body, text="Base URL:", font=f).grid(row=2, column=0, sticky="w", pady=6)
        self.base_url_entry = ctk.CTkEntry(
            body, width=290, corner_radius=6,
            placeholder_text="例如 https://api.lkeap.cloud.tencent.com/v1",
        )
        self.base_url_entry.insert(0, cfg.get("base_url", ""))
        self.base_url_entry.grid(row=2, column=1, columnspan=2, sticky="w", pady=6, padx=(8, 0))

        # Model
        ctk.CTkLabel(body, text="Model 模型:", font=f).grid(row=3, column=0, sticky="w", pady=6)
        self.model_entry = ctk.CTkEntry(
            body, width=290, corner_radius=6,
            placeholder_text="例如 deepseek-v3 / hunyuan-turbos-latest",
        )
        self.model_entry.insert(0, cfg.get("model", ""))
        self.model_entry.grid(row=3, column=1, columnspan=2, sticky="w", pady=6, padx=(8, 0))

        # API Key
        ctk.CTkLabel(body, text="API Key:", font=f).grid(row=4, column=0, sticky="w", pady=6)
        self.api_key_entry = ctk.CTkEntry(
            body, width=254, show="*", corner_radius=6,
            placeholder_text="粘贴你的 API Key（支持 Cmd+V）",
        )
        self.api_key_entry.insert(0, cfg.get("api_key", ""))
        self.api_key_entry.grid(row=4, column=1, sticky="w", pady=6, padx=(8, 0))
        self.toggle_key_btn = ctk.CTkButton(
            body, text="👁", width=30, height=28, corner_radius=6,
            fg_color="#E2E8F0", hover_color="#CBD5E1", text_color="#1E293B",
            command=self._toggle_key_visible,
        )
        self.toggle_key_btn.grid(row=4, column=2, sticky="w", pady=6, padx=(6, 0))

        # Temperature & Timeout
        ctk.CTkLabel(body, text="温度 / 超时:", font=f).grid(row=5, column=0, sticky="w", pady=6)
        param_row = ctk.CTkFrame(body, fg_color="transparent")
        param_row.grid(row=5, column=1, columnspan=2, sticky="w", pady=6, padx=(8, 0))
        self.temp_entry = ctk.CTkEntry(param_row, width=90, corner_radius=6)
        self.temp_entry.insert(0, str(cfg.get("temperature", 0.7)))
        self.temp_entry.pack(side="left")
        ctk.CTkLabel(param_row, text="  超时(秒):", font=f).pack(side="left", padx=(10, 4))
        self.timeout_entry = ctk.CTkEntry(param_row, width=90, corner_radius=6)
        self.timeout_entry.insert(0, str(int(cfg.get("timeout", 45))))
        self.timeout_entry.pack(side="left")

        # 状态提示
        self.status_label = ctk.CTkLabel(
            body, text="", font=ui_font(12), text_color="#475569", wraplength=410, justify="left"
        )
        self.status_label.grid(row=6, column=0, columnspan=3, sticky="w", pady=(10, 6))

        # 按钮区
        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        self.test_btn = ctk.CTkButton(
            btn_row, text="⚡ 测试连接", width=120, height=34, corner_radius=8,
            fg_color="#0EA5E9", hover_color="#0284C7", font=f, command=self._on_test,
        )
        self.test_btn.pack(side="left")
        self.save_btn = ctk.CTkButton(
            btn_row, text="💾 保存配置", width=130, height=34, corner_radius=8,
            fg_color=c[0], hover_color=c[2], font=f, command=self._on_save,
        )
        self.save_btn.pack(side="right")

        self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)
        self.win.wait_window()
        return self._saved

    def _on_preset_changed(self, choice: str):
        preset = AI_PRESETS.get(choice)
        if not preset:
            return
        if preset["base_url"]:
            self.base_url_entry.delete(0, tk.END)
            self.base_url_entry.insert(0, preset["base_url"])
        if preset["model"]:
            self.model_entry.delete(0, tk.END)
            self.model_entry.insert(0, preset["model"])
        self.temp_entry.delete(0, tk.END)
        self.temp_entry.insert(0, str(preset["temperature"]))

    def _toggle_key_visible(self):
        self.api_key_entry.configure(show="" if self.api_key_entry.cget("show") == "*" else "*")

    def _collect_inputs(self):
        provider = self.provider_combo.get().strip()
        base_url = self.base_url_entry.get().strip()
        model = self.model_entry.get().strip()
        api_key = self.api_key_entry.get().strip()
        try:
            temp = float(self.temp_entry.get().strip() or 0.7)
            temp = max(0.0, min(2.0, temp))
        except ValueError:
            raise ValueError("Temperature 必须是 0.0 ~ 2.0 之间的数字")
        try:
            timeout = float(self.timeout_entry.get().strip() or 45.0)
            timeout = max(5.0, min(300.0, timeout))
        except ValueError:
            raise ValueError("超时时间必须是 5 ~ 300 之间的数字")
        return provider, base_url, model, api_key, temp, timeout

    def _on_test(self):
        try:
            _provider, base_url, model, api_key, _temp, timeout = self._collect_inputs()
        except ValueError as exc:
            self.status_label.configure(text=f"参数错误：{exc}", text_color="#DC2626")
            return
        self.test_btn.configure(state="disabled", text="测试中...")
        self.status_label.configure(text="正在直连测试接口连通性，请稍候...", text_color="#0284C7")

        def _worker():
            from task.tool.DeepSeekAsk import test_ai_connection

            ok, msg = test_ai_connection(api_key, base_url, model, timeout=min(timeout, 20.0))

            def _ui():
                if not self.win or not self.win.winfo_exists():
                    return
                self.test_btn.configure(state="normal", text="⚡ 测试连接")
                self.status_label.configure(
                    text=msg, text_color="#16A34A" if ok else "#DC2626"
                )

            try:
                self.win.after(0, _ui)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_save(self):
        try:
            provider, base_url, model, api_key, temp, timeout = self._collect_inputs()
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc), parent=self.win)
            return
        if not base_url or not model:
            messagebox.showerror("提示", "请填写完整的 Base URL 和 Model 模型名称", parent=self.win)
            return
        ok = self.config.save_ai_config(
            provider=provider,
            base_url=base_url,
            model=model,
            api_key=api_key,
            temperature=temp,
            timeout=timeout,
        )
        if not ok:
            messagebox.showerror("保存失败", "无法写入配置文件，请检查目录权限", parent=self.win)
            return
        self._saved = True
        if callable(self._on_saved):
            try:
                self._on_saved(api_key)
            except Exception:
                pass
        messagebox.showinfo("保存成功", f"AI 参数已保存！\n平台：{provider}\n模型：{model}", parent=self.win)
        self.win.destroy()
