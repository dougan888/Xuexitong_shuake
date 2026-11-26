# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""跨平台低风控浏览器引擎：自动探测、Selenium Manager 驱动管理与 CDP 脚本注入。"""
from __future__ import annotations

import os
from typing import Optional

from selenium import webdriver

from core.paths import is_macos, is_windows
from core.platform_utils import ensure_executable

AUTO_BROWSER_VALUES = ("", "自动选择（推荐）", "不指定浏览器", "auto")
AUTO_DRIVER_VALUES = ("", "无需填写", "自动管理", "自动管理（推荐）", "自动管理（无需填写）")

CDP_STEALTH_AND_PLAYBACK_JS = r"""
(function () {
    'use strict';
    if (window.__xxtCdpInstalled) return;
    window.__xxtCdpInstalled = true;

    // 1. 清理常见自动化指纹
    try {
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
            configurable: true
        });
        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en'],
            configurable: true
        });
        if (!window.chrome) {
            window.chrome = { runtime: {} };
        } else if (!window.chrome.runtime) {
            window.chrome.runtime = {};
        }
    } catch (e) {}

    // 2. 模拟页面持续处于前台可见状态，防止切出窗口时暂停
    try {
        Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
        Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
    } catch (e) {}

    var _blockedEvents = ['visibilitychange', 'webkitvisibilitychange', 'blur', 'mouseout'];
    _blockedEvents.forEach(function (evtName) {
        try {
            window.addEventListener(evtName, function (e) {
                e.stopImmediatePropagation();
            }, true);
            document.addEventListener(evtName, function (e) {
                e.stopImmediatePropagation();
            }, true);
        } catch (e) {}
    });

    // 3. 受控倍速控制器（不篡改视频时长，不注入外部扩展）
    window.__xxtTargetSpeed = window.__xxtTargetSpeed || 1;

    window.__xxtApplyVideoSpeed = function (rate) {
        var numeric = parseFloat(rate);
        if (!numeric || isNaN(numeric) || numeric < 0.5) numeric = 1;
        window.__xxtTargetSpeed = numeric;

        function applyInDoc(doc) {
            if (!doc) return;
            try {
                var videos = doc.querySelectorAll('video');
                videos.forEach(function (v) {
                    if (Math.abs((v.playbackRate || 1) - numeric) > 0.01) {
                        v.playbackRate = numeric;
                    }
                    if (!v.__xxtRateHooked) {
                        v.__xxtRateHooked = true;
                        v.addEventListener('ratechange', function () {
                            var target = window.__xxtTargetSpeed || 1;
                            if (Math.abs((v.playbackRate || 1) - target) > 0.01) {
                                v.playbackRate = target;
                            }
                        });
                        v.addEventListener('play', function () {
                            var target = window.__xxtTargetSpeed || 1;
                            if (Math.abs((v.playbackRate || 1) - target) > 0.01) {
                                v.playbackRate = target;
                            }
                        });
                    }
                });
            } catch (e) {}
            try {
                var iframes = doc.querySelectorAll('iframe');
                for (var i = 0; i < iframes.length; i++) {
                    try {
                        var childDoc = iframes[i].contentDocument ||
                            (iframes[i].contentWindow && iframes[i].contentWindow.document);
                        if (childDoc) applyInDoc(childDoc);
                    } catch (err) {}
                }
            } catch (e) {}
        }

        applyInDoc(document);
    };

    // 当倍率大于 1 时轻量维持目标倍速
    function _syncInitialSpeed() {
        var target = window.__xxtTargetSpeed || 1;
        if (target !== 1) {
            window.__xxtApplyVideoSpeed(target);
        }
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', _syncInitialSpeed);
    } else {
        _syncInitialSpeed();
    }
    setInterval(_syncInitialSpeed, 800);
})();
"""


def detect_installed_browsers() -> list[str]:
    """检测本机已安装的 Chromium 系浏览器，按推荐顺序返回 ['chrome', 'edge']。"""
    found: list[str] = []
    if is_macos():
        candidates = [
            ("chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            ("edge", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        ]
    elif is_windows():
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local_app = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            ("chrome", os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe")),
            ("chrome", os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe")),
            ("chrome", os.path.join(local_app, "Google", "Chrome", "Application", "chrome.exe")),
            ("edge", os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe")),
            ("edge", os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe")),
        ]
    else:
        candidates = [
            ("chrome", "/usr/bin/google-chrome"),
            ("edge", "/usr/bin/microsoft-edge"),
        ]

    for name, bin_path in candidates:
        if bin_path and os.path.exists(bin_path) and name not in found:
            found.append(name)
    return found


def resolve_browser_choice(browser_setting: Optional[str]) -> str:
    """将设置值（含旧版 '不指定浏览器'）解析为具体浏览器 ('chrome' 或 'edge')。"""
    val = (browser_setting or "").strip()
    lower = val.lower()
    if lower in ("chrome", "edge"):
        return lower
    installed = detect_installed_browsers()
    if installed:
        return installed[0]
    return "chrome" if is_macos() else "edge"


def is_auto_driver_path(driver_path: Optional[str]) -> bool:
    """判断是否应使用 Selenium Manager 自动管理驱动。"""
    val = (driver_path or "").strip()
    if val in AUTO_DRIVER_VALUES:
        return True
    # 非 Windows 平台上若读取到历史 Windows .exe 配置，自动降级为 Selenium Manager
    if not is_windows() and val.lower().endswith(".exe"):
        return True
    return False


def _configure_options(options, mute_audio: bool):
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-proxy-server")
    options.add_argument("--proxy-bypass-list=*")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    if mute_audio:
        options.add_argument("--mute-audio")
    return options


def create_driver(
    browser: Optional[str],
    driver_path: Optional[str],
    speed: str = "1",
    mute_audio: bool = True,
):
    """创建并初始化低风控 WebDriver，完成 CDP 脚本注入与初始倍速设置。"""
    target_browser = resolve_browser_choice(browser)
    auto_driver = is_auto_driver_path(driver_path)

    if not auto_driver and driver_path:
        if not os.path.exists(driver_path):
            raise FileNotFoundError(
                f"指定的驱动文件不存在: {driver_path}（可在设置中清空驱动路径改用自动管理）"
            )
        ensure_executable(driver_path)

    if target_browser == "chrome":
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service

        options = _configure_options(Options(), mute_audio=mute_audio)
        service = Service() if auto_driver else Service(executable_path=driver_path)
        driver = webdriver.Chrome(service=service, options=options)
    else:
        from selenium.webdriver.edge.options import Options
        from selenium.webdriver.edge.service import Service

        options = _configure_options(Options(), mute_audio=mute_audio)
        service = Service() if auto_driver else Service(executable_path=driver_path)
        driver = webdriver.Edge(service=service, options=options)

    driver.implicitly_wait(2)

    try:
        numeric_speed = float(speed or 1)
    except (TypeError, ValueError):
        numeric_speed = 1.0
    if numeric_speed < 0.5:
        numeric_speed = 1.0

    cdp_source = (
        f"window.__xxtTargetSpeed = window.__xxtTargetSpeed || {numeric_speed};\n"
        + CDP_STEALTH_AND_PLAYBACK_JS
    )
    try:
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": cdp_source},
        )
    except Exception:
        pass

    if numeric_speed != 1.0:
        apply_playback_speed(driver, numeric_speed)

    return driver


def apply_playback_speed(driver, speed) -> bool:
    """在当前页面及同源子 frame 中平滑设置视频播放倍速。"""
    try:
        numeric = float(speed)
    except (TypeError, ValueError):
        return False
    if numeric < 0.5:
        numeric = 1.0

    js = """
    var rate = arguments[0];
    window.__xxtTargetSpeed = rate;
    if (typeof window.__xxtApplyVideoSpeed === 'function') {
        window.__xxtApplyVideoSpeed(rate);
    } else {
        document.querySelectorAll('video').forEach(function (v) {
            v.playbackRate = rate;
        });
    }
    """
    try:
        driver.execute_script(js, numeric)
        return True
    except Exception:
        return False
