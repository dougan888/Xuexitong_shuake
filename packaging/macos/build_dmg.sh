#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"
if [ ! -x "$PYTHON_BIN" ]; then
  echo "未找到虚拟环境 Python: $PYTHON_BIN" >&2
  exit 1
fi

ARCH="$(uname -m)"
APP_NAME="学习通刷课.app"
APP_PATH="$ROOT_DIR/dist/$APP_NAME"
DMG_STAGING="$ROOT_DIR/build/dmg_staging"
DMG_OUT="$ROOT_DIR/dist/XuexitongShuake-macOS-${ARCH}.dmg"

rm -rf "$ROOT_DIR/build" "$APP_PATH" "$ROOT_DIR/dist/学习通刷课" "$DMG_OUT"

echo "==> 1. 执行 PyInstaller 打包 ($ARCH)..."
"$PYTHON_BIN" -m PyInstaller --noconfirm --clean "$ROOT_DIR/packaging/macos/XuexitongShuake.spec"

if [ ! -d "$APP_PATH" ]; then
  echo "打包失败，未找到 $APP_PATH" >&2
  exit 1
fi

echo "==> 2. 执行代码签名..."
SIGN_ID="${APPLE_SIGN_IDENTITY:--}"
codesign --force --deep --sign "$SIGN_ID" "$APP_PATH"
codesign --verify --deep --strict "$APP_PATH" || true

echo "==> 3. 生成 DMG 安装镜像..."
mkdir -p "$DMG_STAGING"
cp -R "$APP_PATH" "$DMG_STAGING/"
ln -s /Applications "$DMG_STAGING/Applications"

cat > "$DMG_STAGING/首次打开说明.txt" <<'EOF'
学习通刷课 macOS 版安装与首次打开说明
========================================

1. 请先将「学习通刷课.app」拖入左侧/右侧的「Applications（应用程序）」文件夹中。
2. 前提条件：电脑已安装 Google Chrome 或 Microsoft Edge 浏览器；首次在“设置”页保持「浏览器：自动选择（推荐）」和「驱动地址：自动管理（无需填写）」即可自动匹配驱动。
3. 若首次双击时提示“无法打开，因为来自身份不明的开发者”或“已损坏”：
   方法 A：按住 Control 键点击「学习通刷课.app」-> 选择“打开”-> 在弹窗中点击“打开”（若系统设置 -> 隐私与安全性底部出现“仍要打开”，点击即可）。
   方法 B：打开“终端（Terminal）”，执行以下命令解除隔离属性后即可正常双击打开：
          xattr -cr "/Applications/学习通刷课.app"
4. 数据与日志存放位置：
   ~/Library/Application Support/XuexitongShuake/
EOF

hdiutil create \
  -volname "学习通刷课 macOS" \
  -srcfolder "$DMG_STAGING" \
  -ov \
  -format UDZO \
  "$DMG_OUT"

rm -rf "$DMG_STAGING"
echo "==> 打包完成: $DMG_OUT"
ls -lh "$DMG_OUT"
