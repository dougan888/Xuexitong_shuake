# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
"""跨平台防锁屏 / 防休眠控制器。"""
from __future__ import annotations

import os
import shutil
import subprocess

from core.paths import is_macos, is_windows


class KeepAwake:
    """
    在刷课期间阻止系统自动休眠与息屏：
      - macOS: 使用原生 `caffeinate -dimsu -w <pid>`，零权限且进程退出自动释放
      - Windows: 使用 SetThreadExecutionState
    """

    def __init__(self, pid: int | None = None):
        self.pid = pid or os.getpid()
        self._proc: subprocess.Popen | None = None
        self._active = False

    def start(self) -> bool:
        if self._active:
            return True
        if is_macos():
            caffeinate_bin = shutil.which("caffeinate") or "/usr/bin/caffeinate"
            if not os.path.exists(caffeinate_bin):
                return False
            try:
                self._proc = subprocess.Popen(
                    [caffeinate_bin, "-dimsu", "-w", str(self.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                self._active = True
                return True
            except Exception:
                self._proc = None
                return False
        elif is_windows():
            try:
                import ctypes

                ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
                self._active = True
                return True
            except Exception:
                return False
        return False

    def stop(self) -> None:
        if not self._active:
            return
        try:
            if is_macos() and self._proc is not None:
                if self._proc.poll() is None:
                    self._proc.terminate()
                    try:
                        self._proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self._proc.kill()
                        self._proc.wait(timeout=1)
                self._proc = None
            elif is_windows():
                import ctypes

                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        except Exception:
            pass
        finally:
            self._active = False

    def is_running(self) -> bool:
        if not self._active:
            return False
        if is_macos():
            return self._proc is not None and self._proc.poll() is None
        return True

    def __enter__(self) -> "KeepAwake":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()
