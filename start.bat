@echo off
chcp 65001 >nul 2>&1
title 知乎文章批量下载工具

echo.
echo ============================================
echo    知乎文章批量下载工具 - 启动中...
echo ============================================
echo.

:: Check Python
where python >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON=python
    goto :found_python
)

where python3 >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON=python3
    goto :found_python
)

where py >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON=py
    goto :found_python
)

echo [错误] 没有找到 Python！
echo.
echo 请先安装 Python：
echo   1. 打开浏览器访问 https://www.python.org/downloads/
echo   2. 点击黄色的 "Download Python" 按钮下载
echo   3. 运行安装程序，注意勾选 "Add Python to PATH"
echo   4. 安装完成后，重新双击本文件
echo.
pause
exit /b 1

:found_python
echo [√] 找到 Python: %PYTHON%

:: Install dependencies
echo.
echo [*] 正在安装依赖包（首次运行需要等待一会儿）...
%PYTHON% -m pip install -r requirements.txt --quiet 2>&1
if %errorlevel% neq 0 (
    echo [!] 安装依赖时出错，尝试使用国内镜像...
    %PYTHON% -m pip install -r requirements.txt --quiet -i https://pypi.tuna.tsinghua.edu.cn/simple 2>&1
)
echo [√] 依赖安装完成

:: Start the server
echo.
echo ============================================
echo    启动成功！请打开浏览器访问：
echo.
echo    http://localhost:5000
echo.
echo    （按 Ctrl+C 可以停止程序）
echo ============================================
echo.

start http://localhost:5000

%PYTHON% app.py

pause
