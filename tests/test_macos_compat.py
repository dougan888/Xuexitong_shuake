import http.server
import os
import socketserver
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

import requests

from core import browser_engine, no_proxy, paths, platform_utils
from core.config_manager import ConfigManager
from core.keep_awake import KeepAwake
from task.play_audio import parse_duration_seconds
from task.quiz_ai import _safe_parse_answer_list


class _OkHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"DIRECT_OK")

    def log_message(self, format, *args):
        return


class TestMacOSCompatibility(unittest.TestCase):
    def test_frozen_macos_paths_and_init(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_data = os.path.join(tmpdir, "app_support")
            env_patch = {"XUEXITONG_DATA_DIR": fake_data}
            with mock.patch.dict(os.environ, env_patch, clear=False):
                paths.ensure_data_initialized()
                cfg = ConfigManager()
                self.assertTrue(cfg.ACCOUNT_PATH.startswith(fake_data))
                self.assertTrue(os.path.isdir(paths.data_path("task", "record")))
                self.assertTrue(os.path.isfile(paths.resource_path("task", "tool", "version_info")))
                self.assertTrue(os.path.isfile(paths.resource_path("task", "tool", "font_dict.txt")))
                self.assertTrue(cfg.save_account({"phone_number": "13800138000", "browser": "自动选择（推荐）"}))
                loaded = cfg.load_account()
                self.assertEqual(loaded["phone_number"], "13800138000")

            if sys.platform == "darwin":
                with mock.patch.object(sys, "frozen", True, create=True), \
                     mock.patch.object(sys, "_MEIPASS", tmpdir, create=True):
                    expected_support = os.path.expanduser(f"~/Library/Application Support/{paths.APP_DATA_DIR_NAME}")
                    with mock.patch.dict(os.environ, {}, clear=False):
                        os.environ.pop("XUEXITONG_DATA_DIR", None)
                        self.assertEqual(paths.get_data_root(), expected_support)
                        self.assertEqual(paths.get_resource_root(), os.path.abspath(tmpdir))

    def test_keep_awake_lifecycle(self):
        if sys.platform != "darwin":
            self.skipTest("仅在 macOS 上测试 caffeinate")
        ka = KeepAwake(pid=os.getpid())
        self.assertTrue(ka.start())
        self.assertTrue(ka.is_running())
        ka.stop()
        self.assertFalse(ka.is_running())

    def test_platform_utils_fonts_and_browser_resolution(self):
        self.assertIsInstance(platform_utils.available_font_families(), list)
        self.assertGreater(len(platform_utils.available_font_families()), 0)
        self.assertEqual(
            platform_utils.normalize_font_family("Microsoft YaHei"),
            "PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei",
        )
        self.assertTrue(browser_engine.is_auto_driver_path(""))
        self.assertTrue(browser_engine.is_auto_driver_path("无需填写"))
        self.assertTrue(browser_engine.is_auto_driver_path("自动管理（无需填写）"))
        if sys.platform != "win32":
            self.assertTrue(browser_engine.is_auto_driver_path(r"edgedriver_win64\msedgedriver.exe"))
        resolved = browser_engine.resolve_browser_choice("不指定浏览器")
        self.assertIn(resolved, ("chrome", "edge"))

    def test_disable_all_proxies_bypasses_blackhole_env(self):
        # 注入黑洞代理环境变量后，调用 disable_all_proxies 必须彻底清除并直连成功
        os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"
        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:9"
        os.environ["ALL_PROXY"] = "socks5://127.0.0.1:9"
        no_proxy.disable_all_proxies()

        self.assertEqual(urllib.request.getproxies(), {})
        self.assertNotIn("HTTP_PROXY", os.environ)
        self.assertEqual(os.environ.get("NO_PROXY"), "*")

        sess = requests.Session()
        self.assertFalse(sess.trust_env)
        self.assertEqual(sess.proxies, {})

        # 即便外部再次注入代理环境变量，requests/httpx 仍强制直连
        with mock.patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:9", "ALL_PROXY": "socks5://127.0.0.1:9"}):
            with socketserver.TCPServer(("127.0.0.1", 0), _OkHandler) as srv:
                port = srv.server_address[1]
                t = threading.Thread(target=srv.serve_forever, daemon=True)
                t.start()
                try:
                    resp = requests.get(f"http://127.0.0.1:{port}/", timeout=3)
                    self.assertEqual(resp.status_code, 200)
                    self.assertEqual(resp.text, "DIRECT_OK")

                    with no_proxy.create_direct_httpx_client(3.0) as client:
                        hresp = client.get(f"http://127.0.0.1:{port}/")
                        self.assertEqual(hresp.status_code, 200)
                        self.assertEqual(hresp.text, "DIRECT_OK")
                finally:
                    srv.shutdown()

    def test_safe_parse_answer_list_blocks_code_execution(self):
        self.assertEqual(_safe_parse_answer_list("['A', 'B']"), ["A", "B"])
        payload = "__import__('os').system('echo SHOULD_NOT_RUN')"
        self.assertEqual(_safe_parse_answer_list(payload), [payload])

    def test_parse_duration_seconds(self):
        self.assertEqual(parse_duration_seconds("1:30"), 90)
        self.assertEqual(parse_duration_seconds("-30:05"), 1805)
        self.assertEqual(parse_duration_seconds("1:02:30"), 3750)

    def test_custom_ai_config_and_think_stripping(self):
        import tempfile
        from core.config_manager import ConfigManager, is_ai_mode
        from task.tool.DeepSeekAsk import _strip_think_tags, _resolve_ai_params

        self.assertTrue(is_ai_mode("AI 智能答题"))
        self.assertTrue(is_ai_mode("DeepSeek AI"))
        self.assertFalse(is_ai_mode("随机答题"))

        raw = "<think>\n推理过程\n</think>\n[\"A\"]"
        self.assertEqual(_strip_think_tags(raw), '["A"]')

        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(os.environ, {"XUEXITONG_DATA_DIR": tmpdir}):
                cm = ConfigManager()
                ok = cm.save_ai_config(
                    provider="腾讯云 DeepSeek（知识引擎）",
                    base_url="https://api.lkeap.cloud.tencent.com/v1",
                    model="deepseek-v3",
                    api_key="tencent-custom-token-12345",
                    temperature=0.5,
                    timeout=30.0,
                )
                self.assertTrue(ok)
                cfg = cm.get_ai_config()
                self.assertEqual(cfg["base_url"], "https://api.lkeap.cloud.tencent.com/v1")
                self.assertEqual(cfg["model"], "deepseek-v3")
                self.assertEqual(cfg["api_key"], "tencent-custom-token-12345")
                k, url, model, temp, to = _resolve_ai_params(None, None, None, None, None)
                self.assertEqual(k, "tencent-custom-token-12345")
                self.assertEqual(url, "https://api.lkeap.cloud.tencent.com/v1")
                self.assertEqual(model, "deepseek-v3")
                self.assertAlmostEqual(temp, 0.5)
                self.assertAlmostEqual(to, 30.0)

    def test_clipboard_shortcuts_on_ctk_entry(self):
        import tkinter as tk
        import customtkinter as ctk
        from core.platform_utils import _do_copy, _do_paste, _do_select_all, install_clipboard_shortcuts

        try:
            root = ctk.CTk()
        except tk.TclError:
            self.skipTest("当前无图形显示环境")
            return
        try:
            root.withdraw()
            install_clipboard_shortcuts(root)
            entry = ctk.CTkEntry(root)
            entry.pack()
            root.clipboard_clear()
            root.clipboard_append("tc-test-key-999")
            root.update()
            _do_paste(entry)
            self.assertEqual(entry.get(), "tc-test-key-999")
            _do_select_all(entry)
            root.clipboard_clear()
            _do_copy(entry)
            self.assertEqual(root.clipboard_get(), "tc-test-key-999")
        finally:
            root.destroy()

    def test_settings_empty_course_validate_and_defaults(self):
        import tempfile
        import tkinter as tk
        import customtkinter as ctk
        from core.config_manager import ConfigManager
        from gui.setting_panel import SettingsPanel

        try:
            root = ctk.CTk()
        except tk.TclError:
            self.skipTest("当前无图形显示环境")
            return
        try:
            root.withdraw()
            with tempfile.TemporaryDirectory() as tmpdir:
                with mock.patch.dict(os.environ, {"XUEXITONG_DATA_DIR": tmpdir}):
                    cm = ConfigManager()
                    panel = SettingsPanel(
                        root, cm,
                        change_font=lambda: None,
                        change_text_box=lambda *a: None,
                        get_font=lambda: ("PingFang SC", 12),
                        get_colors=lambda: ["#1E88E5", "#E3F2FD", "#81AED1"],
                        get_theme=lambda: ["#1E88E5", "#FFFFFF"],
                        root=root,
                    )
                    panel.load_data([])
                    self.assertEqual(panel.browser_entry.get(), "自动选择（推荐）")
                    self.assertEqual(panel.speed_entry.get(), "2")
                    self.assertEqual(panel.question_entry.get(), "不刷题")
                    panel.phone_number_entry.insert(0, "13800138000")
                    panel.password_entry.insert(0, "pass123")
                    self.assertTrue(panel._validate())
        finally:
            root.destroy()

    def test_find_cached_driver_matches_major_version(self):
        import tempfile
        from core.browser_engine import _selenium_cache_platform_dir, find_cached_driver

        with tempfile.TemporaryDirectory() as tmpdir:
            plat_dir = os.path.join(tmpdir, "chromedriver", _selenium_cache_platform_dir())
            for ver in ("157.0.8103.78", "158.0.8127.88", "158.0.8127.107"):
                ver_dir = os.path.join(plat_dir, ver)
                os.makedirs(ver_dir, exist_ok=True)
                exe_path = os.path.join(ver_dir, "chromedriver.exe" if os.name == "nt" else "chromedriver")
                with open(exe_path, "w", encoding="utf-8") as f:
                    f.write("#!/bin/sh\n")

            best = find_cached_driver("chrome", major_version=158, cache_root=tmpdir)
            self.assertIsNotNone(best)
            self.assertIn("158.0.8127.107", best)

            missing = find_cached_driver("chrome", major_version=159, cache_root=tmpdir)
            self.assertIsNone(missing)

    def test_click_video_progress_end_handles_restrictions(self):
        import task.watch_vido as watch_vido

        class FakeDriver:
            def __init__(self, script_results):
                self.results = list(script_results)
                self.calls = []

            def execute_script(self, script, *args):
                self.calls.append((script, args))
                if self.results:
                    return self.results.pop(0)
                return None

        # 1. 静态检测到禁止快进 -> 不拖拽直接返回 restricted
        watch_vido.drag_progress_condition = True
        d_static = FakeDriver([[True, "iframe data 标记禁止快进"]])
        self.assertEqual(watch_vido.click_video_progress_end(d_static, True), "restricted")
        self.assertEqual(len(d_static.calls), 1)

        # 2. 小步探测被回弹 -> 放弃秒过并恢复播放，返回 restricted
        watch_vido.drag_progress_condition = True
        d_bounce = FakeDriver([
            [False, ""],         # 静态检测通过
            [0.0, 120.0],        # 元数据就绪
            None,                # 探测写入 probe_t=20
            [1.0, False, False], # 被回弹至 1.0
            None,                # 恢复 play()
        ])
        with mock.patch.object(watch_vido.time, "sleep"):
            self.assertEqual(watch_vido.click_video_progress_end(d_bounce, True), "restricted")
        self.assertEqual(d_bounce.calls[2][1], (20.0,))

        # 3. 探测未拦截 -> 拖至 duration - 3，返回 dragged
        watch_vido.drag_progress_condition = True
        d_ok = FakeDriver([
            [False, ""],          # 静态检测通过
            [0.0, 120.0],         # 元数据就绪
            None,                 # 探测写入 probe_t=20
            [20.2, False, False], # 探测未被回弹
            None,                 # 拖至 117.0
        ])
        with mock.patch.object(watch_vido.time, "sleep"):
            self.assertEqual(watch_vido.click_video_progress_end(d_ok, True), "dragged")
        self.assertEqual(d_ok.calls[4][1], (117.0,))

    def test_check_vido_play_tolerates_brief_pause_at_1x(self):
        import tempfile
        import task.watch_vido as watch_vido

        class FakePausedDriver:
            def __init__(self):
                self.js_calls = 0

            def find_element(self, *args, **kwargs):
                raise RuntimeError("no button")

            def execute_script(self, script, *args):
                self.js_calls += 1

        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(os.environ, {"XUEXITONG_DATA_DIR": tmpdir}):
                d = FakePausedDriver()
                state = {"pause_count": 2, "pause_start_time": 0.0}
                # 第 3 次暂停在 1x 下不再抛异常崩溃
                watch_vido.check_vido_play(d, "0:10", "0:10", "1", False, None, state)
                self.assertEqual(state["pause_count"], 3)
                # 连续 10 次暂停才触发异常
                state["pause_count"] = 9
                with self.assertRaises(Exception):
                    watch_vido.check_vido_play(d, "0:10", "0:10", "1", False, None, state)


if __name__ == "__main__":
    unittest.main()
