# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""全局强制禁代理模块：确保 App 与自动化浏览器不读取任何系统/环境变量代理。"""
from __future__ import annotations

import os
import urllib.request

import requests

PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "FTP_PROXY",
    "SOCKS_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "ftp_proxy",
    "socks_proxy",
)

_PROXIES_DISABLED = False


def strip_proxy_env(env: dict) -> dict:
    """清理环境变量中的代理配置，并显式设置 NO_PROXY=*。"""
    for key in PROXY_ENV_KEYS:
        env.pop(key, None)
    env["NO_PROXY"] = "*"
    env["no_proxy"] = "*"
    return env


def disable_all_proxies() -> None:
    """全局禁用 urllib、requests 与环境变量代理（幂等）。"""
    global _PROXIES_DISABLED
    strip_proxy_env(os.environ)

    urllib.request.getproxies = lambda: {}
    urllib.request.getproxies_environment = lambda: {}
    if hasattr(urllib.request, "getproxies_macosx_sysconf"):
        urllib.request.getproxies_macosx_sysconf = lambda: {}

    if not getattr(requests.Session.__init__, "_xxt_no_proxy_patched", False):
        orig_init = requests.Session.__init__

        def _direct_session_init(self, *args, **kwargs):
            orig_init(self, *args, **kwargs)
            self.trust_env = False
            self.proxies = {}

        _direct_session_init._xxt_no_proxy_patched = True
        requests.Session.__init__ = _direct_session_init

    _PROXIES_DISABLED = True


def create_direct_httpx_client(timeout: float = 30.0):
    """返回禁用环境变量与系统代理的直连 HTTP 客户端（供 OpenAI SDK 使用）。"""
    try:
        from openai import DefaultHttpxClient

        return DefaultHttpxClient(trust_env=False, timeout=timeout)
    except ImportError:
        import httpx2

        return httpx2.Client(trust_env=False, timeout=timeout)
