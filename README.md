# 学习通刷课 · macOS 版（Xuexitong_shuake）

> **声明与致谢**：本项目是由 [**豆干 (dougan888)**](https://github.com/dougan888) 基于开源项目 [**Mortal004/Xuexitong_shuake**](https://github.com/Mortal004/Xuexitong_shuake)（同步自上游提交 `6a33252`）深度适配优化的 **macOS 专版**。**原作者为 [Mortal004](https://github.com/Mortal004)**，原版使用教程见 [**官方教程**](https://mortal004.github.io/xuexitong-tutorial/)。本项目严格遵循原仓库 [LICENSE](LICENSE) 开源协议，仅供个人学习与技术交流使用，**严禁任何商业用途、售卖或引流**。

---

## 本 macOS 版的核心优化

在完整保留原版全部学习任务功能的前提下，针对 macOS 体验、AI 兼容性与稳定性做了全面升级：

1. **自定义 AI 引擎（支持任意 OpenAI 兼容接口）**
   - 内置 **「🤖 AI 参数配置」** 弹窗，支持 **腾讯云（TokenHub / DeepSeek / 混元）**、**DeepSeek 官方** 及任意自定义 `Base URL`、`Model`、`Temperature`、超时时间，并支持一键 **「⚡ 测试连接」**。
   - 解除旧版 `sk-` 前缀与固定模型限制，自动兼容推理模型 `<think>` 标签剥离。
2. **首次零门槛配置 + 一键检测课程**
   - 首次打开自动预填合理默认参数，允许课程名留空先保存账号密码。
   - 账号区新增 **「🔍 检测课程」** 按钮：优先免浏览器极速拉取全部课程列表，风控/验证码场景自动切换浏览器抓课，无需手打课程名称。
3. **macOS 原生剪贴板与交互修复**
   - 修复 CustomTkinter / Tk 在 macOS 下 `Command+V` 无法粘贴的问题，补充原生「编辑」菜单栏、`Command+V / C / X / A` 全局快捷键与输入框右键上下文菜单。
   - 移除启动倒计时弹窗、自动检查更新弹窗及内置赞助页面，界面更清爽直观。
4. **低风控无扩展浏览器引擎（兼容最新 Chrome / Edge）**
   - 移除新版 Chrome 已禁止的 `.crx` 侧载扩展及 `pyautogui` 依赖，改用 Chromium CDP 注入隐藏 `navigator.webdriver`、模拟中文语言与 `window.chrome` 特征、温和屏蔽切屏失焦暂停，并在页面内平滑控制 `<video>` 倍速。
   - 接入 Selenium 4 内置 **Selenium Manager**，默认「自动选择（推荐）」即可自动匹配并管理驱动。
5. **全局强制直连（不走任何系统/VPN 代理）**
   - 启动即清除代理环境变量并禁用 `urllib`、`requests`、`httpx` 系统代理检测，浏览器强制 `--no-proxy-server --proxy-bypass-list=*`，开着 VPN 时学习通与 AI 请求依然直连，避免异地 IP 风控。
   - *注：若开启 VPN 的 TUN 虚拟网卡全局模式，建议在 VPN 规则中对 `chaoxing.com` 与 `xuexitong.com` 配置 `DIRECT` 分流。*
6. **原生 `caffeinate` 防休眠 & 稳定/提速修复**
   - 「防锁屏」调用 macOS 原生 `caffeinate -dimsu -w <pid>`，零权限、不抢鼠标，退出自动释放。
   - **浏览器极速启动**：自动读取本机浏览器主版本并优先复用 `~/.cache/selenium` 中匹配的本地缓存驱动（失败自动回退 Selenium Manager），叠加轻量化启动参数，大幅缩短启动耗时。
   - **智能防拖拽秒过**：开启「秒过视频」时先静态预判禁止快进标记，再做小步快进回弹探测；遇到禁止拖拽或要求观看≥90%的视频自动放弃秒过并平滑恢复正常播放，不再报错或无限循环。
   - 修复原版 `eval()` RCE 风险、跨线程刷新 UI 闪退及多项任务解析 Bug；支持 `XUEXITONG_DATA_DIR` 环境变量实现多账号数据物理隔离双开。

---

## 安装与使用（免环境 `.dmg`）

1. 前往 [**Releases 下载页**](https://github.com/dougan888/Xuexitong_shuake/releases) 下载对应芯片架构的安装包：
   - **Apple Silicon（M1/M2/M3/M4 等）**：`XuexitongShuake-macOS-arm64.dmg`
   - **Intel Mac**：`XuexitongShuake-macOS-x86_64.dmg`
2. 双击打开 `.dmg`，将 **`学习通刷课.app`** 拖入 **`Applications（应用程序）`**。
3. 确保本机已安装 **Google Chrome** 或 **Microsoft Edge** 浏览器。
4. **首次打开放行**：由于未购买付费 Apple 开发者签名，首次打开若提示“无法打开”或“已损坏”，请执行一次：
   ```bash
   xattr -cr "/Applications/学习通刷课.app"
   ```
   或按住 `Control` 键点击应用图标 → 选择「打开」。

> **多账号双开提示**：如需同时刷两个不同账号，请勿直接双击硬双开（会串 Cookie），请在终端使用独立数据目录启动第二个窗口：
> ```bash
> open -n --env XUEXITONG_DATA_DIR="$HOME/Library/Application Support/XuexitongShuake_acc2" "/Applications/学习通刷课.app"
> ```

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

本仓库已配置 GitHub Actions 工作流（`.github/workflows/build-macos.yml`），打 `v*` 标签或手动触发即可在 `macos-15`（arm64）与 `macos-15-intel`（x86_64）上自动构建双架构 `.dmg` 并发布到 Release。

---

## 免责声明与开源协议

- 原项目作者：[Mortal004](https://github.com/Mortal004) ｜ 原项目地址：<https://github.com/Mortal004/Xuexitong_shuake>
- macOS 版适配维护：[豆干 (dougan888)](https://github.com/dougan888) ｜ 仓库地址：<https://github.com/dougan888/Xuexitong_shuake>
- 本项目仅供个人学习与技术研究使用，使用者应遵守学校及相关平台规定，因使用本软件产生的任何后果由使用者自行承担。
- 遵循原仓库 [LICENSE](LICENSE) 协议（非商业用途限制，保留原作者版权声明）。
