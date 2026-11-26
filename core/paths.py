# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""跨平台路径与只读资源 / 可写数据目录解析工具。"""
from __future__ import annotations

import os
import shutil
import sys

APP_DATA_DIR_NAME = "XuexitongShuake"
_DEFAULT_DATA_TEMPLATES = (
    "account_info.json",
    "course_name.json",
    "course_process.json",
    "face_url.json",
)


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_windows() -> bool:
    return sys.platform == "win32"


def get_resource_root() -> str:
    """获取只读资源根目录（图片、字体字典、版本与帮助文件等）。"""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return os.path.abspath(meipass)
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if is_macos():
            resources_dir = os.path.abspath(os.path.join(exe_dir, "..", "Resources"))
            if os.path.isdir(resources_dir):
                return resources_dir
        return exe_dir
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_data_root() -> str:
    """获取可写数据根目录（配置、Cookie、刷课记录、日志等）。"""
    env_dir = os.environ.get("XUEXITONG_DATA_DIR", "").strip()
    if env_dir:
        return os.path.abspath(os.path.expanduser(env_dir))
    if is_macos() and is_frozen():
        return os.path.expanduser(f"~/Library/Application Support/{APP_DATA_DIR_NAME}")
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return get_resource_root()


def resource_path(*parts: str) -> str:
    """拼接只读资源路径。"""
    return os.path.join(get_resource_root(), *parts)


def data_path(*parts: str, ensure_parent: bool = False) -> str:
    """拼接可写数据路径；ensure_parent=True 时自动创建父目录。"""
    target = os.path.join(get_data_root(), *parts)
    if ensure_parent:
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
    return target


def ensure_data_initialized() -> None:
    """初始化可写数据目录，并在首次启动时拷贝默认配置模板。"""
    for rel_dir in (
        os.path.join("task", "tool"),
        os.path.join("task", "record"),
        os.path.join("task", "xxt", "data"),
    ):
        os.makedirs(data_path(rel_dir), exist_ok=True)

    res_root = os.path.abspath(get_resource_root())
    dat_root = os.path.abspath(get_data_root())
    if res_root == dat_root:
        return

    for fname in _DEFAULT_DATA_TEMPLATES:
        dst = data_path("task", "tool", fname, ensure_parent=True)
        if os.path.exists(dst):
            continue
        src = resource_path("task", "tool", fname)
        if os.path.isfile(src):
            shutil.copy2(src, dst)
        else:
            with open(dst, "w", encoding="utf-8") as f:
                f.write("{}\n")
