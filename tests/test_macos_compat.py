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


if __name__ == "__main__":
    unittest.main()
