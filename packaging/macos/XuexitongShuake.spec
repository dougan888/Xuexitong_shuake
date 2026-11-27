# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all

ROOT_DIR = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

with open(os.path.join(ROOT_DIR, "task", "tool", "version_info"), "r", encoding="utf-8") as f:
    APP_VERSION = f.read().strip() or "1.0.0"

datas = [
    (os.path.join(ROOT_DIR, "task", "img"), os.path.join("task", "img")),
    (os.path.join(ROOT_DIR, "task", "tool", "font_dict.txt"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "version_info"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "Help.txt"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "account_info.json"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "course_name.json"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "course_process.json"), os.path.join("task", "tool")),
    (os.path.join(ROOT_DIR, "task", "tool", "face_url.json"), os.path.join("task", "tool")),
]
binaries = []
hiddenimports = [
    "main",
    "core.browser_engine",
    "core.config_manager",
    "core.keep_awake",
    "core.no_proxy",
    "core.paths",
    "core.platform_utils",
    "gui.ai_config_dialog",
    "gui.email_dialog",
    "gui.setting_panel",
    "gui.sign_window",
    "gui.timer_window",
    "gui.tooltip",
    "gui.update_checker",
    "gui.user_notice",
    "task.do_work",
    "task.finish_dicussion",
    "task.finish_vote",
    "task.play_audio",
    "task.quiz_ai",
    "task.reading",
    "task.watch_live",
    "task.watch_ppt",
    "task.watch_vido",
    "task.tool.DeepSeekAsk",
    "task.tool.Match",
    "task.tool.ai_wen_da",
    "task.tool.color",
    "task.tool.common",
    "task.tool.disable_monitor",
    "task.tool.face",
    "task.tool.file",
    "task.tool.getanswer",
    "task.tool.mailer",
    "task.tool.no_secret",
    "task.tool.send_wx",
    "task.xxt",
    "task.xxt.activity",
    "task.xxt.client",
    "task.xxt.constants",
    "task.xxt.courses",
    "task.xxt.crypto",
    "task.xxt.geocode",
    "task.xxt.login",
    "task.xxt.monitor",
    "task.xxt.sign",
    "task.xxt.storage",
    "Crypto.Cipher.AES",
    "PIL._tkinter_finder",
]

for pkg in ("customtkinter", "selenium", "darkdetect"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(ROOT_DIR, "start.py")],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pyautogui", "pyscreeze", "pytweening", "mouseinfo", "rubicon"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="学习通刷课",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=os.environ.get("APPLE_SIGN_IDENTITY") or None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="学习通刷课",
)

app = BUNDLE(
    coll,
    name="学习通刷课.app",
    icon=os.path.join(ROOT_DIR, "packaging", "macos", "AppIcon.icns"),
    bundle_identifier="com.mortal004.xuexitongshuake",
    info_plist={
        "CFBundleName": "学习通刷课",
        "CFBundleDisplayName": "学习通刷课",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": APP_VERSION,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
    },
)
