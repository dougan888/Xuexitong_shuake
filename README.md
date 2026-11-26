# 学习通刷课工具（macOS 适配版）

> **声明与致谢**：本项目是基于开源项目 [**Mortal004/Xuexitong_shuake**](https://github.com/Mortal004/Xuexitong_shuake)（同步自上游最新源码提交 `6a33252` / Release `26.11.26`）改造的 macOS 跨平台适配下游版。**原作者为 [Mortal004](https://github.com/Mortal004)**，原版使用教程见 [**官方教程**](https://mortal004.github.io/xuexitong-tutorial/)。本项目严格遵循原仓库 [LICENSE](LICENSE) 开源协议，仅供个人学习与技术交流使用，**严禁任何商业用途、售卖或引流**。

---

## 本下游版（macOS）相比原版的核心优化

在完整保留原版全部学习任务功能的前提下，进行了全面稳定性、安全与防检测改造：

1. **低风控无扩展浏览器引擎（兼容最新 Chrome / Edge）**
   - 移除新版 Chrome 已禁止的 `.crx` 侧载扩展及 `pyautogui` 模拟按键依赖，改用 Chromium CDP 注入隐藏 `navigator.webdriver`、模拟 `window.chrome` 与中文语言特征、温和屏蔽切屏失焦暂停，并在页面内平滑控制与自动降级 `<video>` 倍速。
   - 移除 `--disable-web-security` 启动参数以消除浏览器风险提示，使用 `--mute-audio` 实现零权限静音。
   - 接入 Selenium 4 内置 **Selenium Manager**，默认选择「自动选择（推荐）」+「自动管理（无需填写）」即可自动匹配并下载对应架构驱动。
2. **全局强制不走任何代理（适配日常开 VPN 场景）**
   - 进程启动第一时间清除环境变量代理并禁用 `urllib`、`requests`、`httpx` 系统代理检测，自动化浏览器强制添加 `--no-proxy-server --proxy-bypass-list=*`，确保开着 VPN / 系统代理时学习通与 DeepSeek 请求依然直连、不触发异地 IP 风控。
   - *注：若开启 VPN 的 TUN 虚拟网卡全局模式，建议在 VPN 规则中对 `chaoxing.com` 与 `xuexitong.com` 配置 `DIRECT` 分流。*
3. **安全审计与原版稳定性 Bug 修复**
   - 修复 `task/quiz_ai.py` 使用 `eval()` 解析响应导致的潜在 RCE 安全风险，改为安全的 `ast.literal_eval()`。
   - 修复设置页点击“自动完成作业”触发未定义方法的崩溃、音频/直播时长解析错误、问卷确认按钮 `find_elements` 列表误调用 `.click()`、作业保存元素未初始化等原版隐患；PPT 翻页与章节切换增加自然随机间隔。
4. **原生 `caffeinate` 防休眠 & 线程/进程安全**
   - 开启「防锁屏」调用 macOS 原生 `caffeinate -dimsu -w <pid>`，零权限、不抢鼠标，结束自动释放。
   - 日志改用 `queue.Queue` + 主线程刷新消除 Cocoa 跨线程闪退；子进程运行在独立进程组（`start_new_session=True`），结束或退出时干净清理驱动进程且不误杀主界面。
   - 已移除启动倒计时弹窗、自动检查更新弹窗及内置赞助页面，界面更清爽；内置「帮助」页已同步更新为 macOS 专属指南。

---

## 安装与使用（免环境 `.dmg`）

1. 前往 [**Releases 下载页**](https://github.com/dougan888/Xuexitong_shuake/releases) 下载对应芯片架构的安装包：
   - **Apple Silicon（M1/M2/M3/M4 等）**：`XuexitongShuake-macOS-arm64.dmg`
   - **Intel Mac**：通过仓库 GitHub Actions 工作流构建 `XuexitongShuake-macOS-x86_64.dmg`
2. 双击打开 `.dmg`，将 **`学习通刷课.app`** 拖入 **`Applications（应用程序）`**。
3. 确保本机已安装 **Google Chrome** 或 **Microsoft Edge** 浏览器。
4. **首次打开放行**：由于未购买付费 Apple 开发者签名，首次双击若提示“无法打开”或“已损坏”，请按任一方式放行：
   - 在终端执行一次：
     ```bash
     xattr -cr "/Applications/学习通刷课.app"
     ```
   - 或按住 `Control` 键点击应用图标 → 选择「打开」。

---

## 源码运行与自行构建 `.dmg`

需要 Python 3.12（带完整 Tcl/Tk）：

```bash
brew install python@3.12 python-tk@3.12
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-build.txt

# 源码运行
.venv/bin/python start.py

# 运行兼容性与安全测试
.venv/bin/python -m unittest discover -s tests -v

# 构建 .app 与 .dmg
bash packaging/macos/build_dmg.sh
```

本仓库已配置 GitHub Actions 工作流（`.github/workflows/build-macos.yml`），推送至 GitHub 或打 `v*` 标签即可自动在 `macos-15`（arm64）与 `macos-15-intel`（x86_64）上构建双架构 `.dmg`。

---

## 免责声明与开源协议

- 原项目作者：[Mortal004](https://github.com/Mortal004) ｜ 原项目地址：<https://github.com/Mortal004/Xuexitong_shuake>
- 本项目仅供个人学习与技术研究使用，使用者应遵守学校及相关平台规定，因使用本软件产生的任何后果由使用者自行承担。
- 遵循原仓库 [LICENSE](LICENSE) 协议（非商业用途限制，保留原作者版权声明）。
