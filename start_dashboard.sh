#!/bin/bash
set -e

# 设置环境变量
PYTHONPATH=$PYTHONPATH:/home/jack/.openclaw/workspace/第二周_因子优化

# 检查依赖
if ! python3 -c "import flask; import flask_cors; print('Dependencies OK')"; then
    echo "安装依赖中..."
    pip install --user flask flask-cors gunicorn
fi

# 启动仪表盘
cd dashboard/
echo "启动仪表盘服务器..."
echo "仪表盘将在 http://0.0.0.0:5000 可用"
echo "按 Ctrl+C 停止服务器"
python3 __init__.py
