#!/bin/bash

echo ""
echo "============================================"
echo "   知乎文章批量下载工具 - 启动中..."
echo "============================================"
echo ""

# Check Python
if command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo "[错误] 没有找到 Python！"
    echo ""
    echo "请先安装 Python："
    echo ""
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "  Mac 用户（选择一种方式）："
        echo "    方式1: 打开终端，输入 brew install python3"
        echo "    方式2: 访问 https://www.python.org/downloads/ 下载安装"
    else
        echo "  Linux 用户："
        echo "    Ubuntu/Debian: sudo apt install python3 python3-pip"
        echo "    CentOS/Fedora: sudo dnf install python3 python3-pip"
    fi
    echo ""
    exit 1
fi

echo "[√] 找到 Python: $PYTHON"

# Install dependencies
echo ""
echo "[*] 正在安装依赖包（首次运行需要等待一会儿）..."
$PYTHON -m pip install -r requirements.txt --quiet 2>/dev/null
if [ $? -ne 0 ]; then
    echo "[!] 尝试使用国内镜像..."
    $PYTHON -m pip install -r requirements.txt --quiet -i https://pypi.tuna.tsinghua.edu.cn/simple 2>/dev/null
fi
echo "[√] 依赖安装完成"

# Start the server
echo ""
echo "============================================"
echo "   启动成功！请打开浏览器访问："
echo ""
echo "   http://localhost:5000"
echo ""
echo "   （按 Ctrl+C 可以停止程序）"
echo "============================================"
echo ""

# Auto open browser
if [[ "$OSTYPE" == "darwin"* ]]; then
    open http://localhost:5000 2>/dev/null &
elif command -v xdg-open &>/dev/null; then
    xdg-open http://localhost:5000 2>/dev/null &
fi

$PYTHON app.py
