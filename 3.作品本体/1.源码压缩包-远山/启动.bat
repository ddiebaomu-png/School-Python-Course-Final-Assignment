@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/3] 检查 Python ...
python --version
if errorlevel 1 (
    echo 找不到 python 命令，请先把 Python 加入 PATH，或在 PyCharm 里直接运行本脚本。
    pause
    exit /b 1
)

echo [2/3] 安装依赖 Flask ...
python -m pip install --upgrade flask
if errorlevel 1 (
    echo 安装失败，可试试国内镜像：
    echo     python -m pip install flask -i https://pypi.tuna.tsinghua.edu.cn/simple
    pause
    exit /b 1
)

echo [3/3] 启动远山 · 国内旅行指南 ...
echo 浏览器打开 http://127.0.0.1:5000 ，按 Ctrl+C 结束。
python "远山-纯Python单文件版.py" --port 5000
pause
