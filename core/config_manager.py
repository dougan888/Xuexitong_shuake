# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""配置读写管理器，统一管理 account_info.json 和 course_name.json 的读写"""
import json
import os
import time

from core.paths import data_path, ensure_data_initialized, resource_path


AI_PRESETS = {
    "腾讯云 DeepSeek（知识引擎）": {
        "base_url": "https://api.lkeap.cloud.tencent.com/v1",
        "model": "deepseek-v3",
        "temperature": 0.7,
    },
    "腾讯云 混元 (Hunyuan)": {
        "base_url": "https://api.hunyuan.cloud.tencent.com/v1",
        "model": "hunyuan-turbos-latest",
        "temperature": 0.7,
    },
    "DeepSeek 官方": {
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "temperature": 0.7,
    },
    "自定义 OpenAI 兼容": {
        "base_url": "",
        "model": "",
        "temperature": 0.7,
    },
}

AI_MODE_LABEL = "AI 智能答题"
AI_MODE_VALUES = (AI_MODE_LABEL, "DeepSeek AI")


def is_ai_mode(val: str) -> bool:
    """判断选项是否启用了 AI 答题（向后兼容旧版 'DeepSeek AI' 文案）。"""
    return (val or "").strip() in AI_MODE_VALUES


class ConfigManager:
    def __init__(self):
        ensure_data_initialized()
        self.ACCOUNT_PATH = data_path("task", "tool", "account_info.json", ensure_parent=True)
        self.COURSE_PATH = data_path("task", "tool", "course_name.json", ensure_parent=True)
        self.COURSE_PROCESS_PATH = data_path("task", "tool", "course_process.json", ensure_parent=True)
        self.VERSION_PATH = resource_path("task", "tool", "version_info")
        self.HELP_PATH = resource_path("task", "tool", "Help.txt")
        self._account_info = {}

    # ========== 账户信息 ==========
    def load_account(self) -> dict:
        for attempt in range(4):
            try:
                with open(self.ACCOUNT_PATH, 'r', encoding='utf-8') as f:
                    self._account_info = json.load(f)
                return self._account_info
            except FileNotFoundError:
                self._account_info = {}
                return self._account_info
            except json.JSONDecodeError:
                if attempt < 3:
                    time.sleep(0.08)
        self._account_info = {}
        return self._account_info

    @staticmethod
    def _atomic_write(path, data):
        """先写临时文件再替换，避免其它进程读到半个 JSON"""
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp = f'{path}.{os.getpid()}.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    def save_account(self, account_info: dict) -> bool:
        try:
            self._atomic_write(self.ACCOUNT_PATH, account_info)
            self._account_info = dict(account_info)
            return True
        except (PermissionError, OSError):
            return False

    def get_account(self) -> dict:
        return self._account_info

    # ========== 课程数据 ==========
    def load_courses(self, phone_number: str) -> list:
        try:
            with open(self.COURSE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        return data.get(phone_number, [])

    def save_courses(self, phone_number: str, courses: list):
        try:
            with open(self.COURSE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        existing = data.get(phone_number, [])
        data[phone_number] = list(set(existing + courses))
        self._atomic_write(self.COURSE_PATH, data)

    # ========== 邮箱通知 ==========
    EMAIL_FIELDS = {
        'enabled': 'email_notify',
        'provider': 'email_provider',
        'account': 'email_account',
        'auth_code': 'email_auth_code',
        'receiver': 'email_receiver',
        'host': 'email_smtp_host',
        'port': 'email_smtp_port',
        'use_ssl': 'email_use_ssl',
    }

    def get_email_config(self) -> dict:
        """读取邮箱通知配置（auth_code 为落盘原值，由 mailer 负责解码）"""
        account = self.load_account()

        def _int(key, default=0):
            try:
                return int(account.get(key, default) or 0)
            except (TypeError, ValueError):
                return default

        return {
            'enabled': _int('email_notify', 0),
            'provider': account.get('email_provider') or 'QQ邮箱',
            'account': account.get('email_account') or '',
            'auth_code': account.get('email_auth_code') or '',
            'receiver': account.get('email_receiver') or '',
            'host': account.get('email_smtp_host') or '',
            'port': _int('email_smtp_port', 0),
            'use_ssl': _int('email_use_ssl', 1),
        }

    def save_email_config(self, **kwargs) -> bool:
        """只更新邮箱相关字段，不动其它配置"""
        data = {}
        for attempt in range(3):
            try:
                with open(self.ACCOUNT_PATH, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                break
            except FileNotFoundError:
                data = {}
                break
            except json.JSONDecodeError:
                if attempt < 2:
                    time.sleep(0.08)
        for key, value in kwargs.items():
            field = self.EMAIL_FIELDS.get(key)
            if field:
                data[field] = value
        try:
            self._atomic_write(self.ACCOUNT_PATH, data)
        except (PermissionError, OSError):
            return False
        self._account_info = data
        return True

    # ========== AI 参数配置 ==========
    AI_FIELDS = {
        'provider': 'ai_provider',
        'base_url': 'ai_base_url',
        'model': 'ai_model',
        'api_key': 'API',
        'temperature': 'ai_temperature',
        'timeout': 'ai_timeout',
    }

    def get_ai_config(self) -> dict:
        """读取 AI 接口参数配置（兼容旧版仅存 API Key 的情况）。"""
        account = self.load_account()

        def _float(key, default):
            try:
                val = account.get(key)
                return float(val) if val not in (None, '') else default
            except (TypeError, ValueError):
                return default

        return {
            'provider': account.get('ai_provider') or 'DeepSeek 官方',
            'base_url': (account.get('ai_base_url') or 'https://api.deepseek.com').strip(),
            'model': (account.get('ai_model') or 'deepseek-chat').strip(),
            'api_key': (account.get('API') or '').strip(),
            'temperature': _float('ai_temperature', 0.7),
            'timeout': _float('ai_timeout', 45.0),
        }

    def save_ai_config(self, **kwargs) -> bool:
        """只更新 AI 相关字段，不动其它配置。"""
        data = {}
        for attempt in range(3):
            try:
                with open(self.ACCOUNT_PATH, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                break
            except FileNotFoundError:
                data = {}
                break
            except json.JSONDecodeError:
                if attempt < 2:
                    time.sleep(0.08)
        for key, value in kwargs.items():
            field = self.AI_FIELDS.get(key)
            if field:
                data[field] = value
        try:
            self._atomic_write(self.ACCOUNT_PATH, data)
        except (PermissionError, OSError):
            return False
        self._account_info = data
        return True

    # ========== 便捷方法 ==========
    def get_version(self) -> str:
        try:
            with open(self.VERSION_PATH, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except FileNotFoundError:
            return '0.0.0'

    def get_help_text(self) -> str:
        try:
            with open(self.HELP_PATH, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            return '帮助文档未找到'

    def get_course_process(self) -> dict:
        try:
            with open(self.COURSE_PROCESS_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def count_video_records(self) -> int:
        record_dir = data_path('task', 'record')
        if not os.path.isdir(record_dir):
            return 0
        total = 0
        for fname in os.listdir(record_dir):
            if '刷课记录' in fname and fname.endswith('.txt'):
                try:
                    with open(os.path.join(record_dir, fname), 'r', encoding='utf-8') as f:
                        total += f.read().count('视频')
                except Exception:
                    pass
        return total

    def get_popup_count(self) -> int:
        account = self.load_account()
        return account.get('popup_count', 0)

    def increment_popup_count(self, video_count: int):
        account = self.load_account()
        account['popup_count'] = video_count
        self.save_account(account)
