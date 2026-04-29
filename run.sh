#!/bin/bash
# AlphaQuant 智投系统启动脚本

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 检查虚拟环境
if [ ! -d ".venv" ]; then
    echo "📦 初始化虚拟环境..."
    python3 -m venv .venv
fi

# 激活虚拟环境
source .venv/bin/activate

# 检查依赖
echo "📦 检查依赖..."
pip install -q numpy pandas scikit-learn flask flask-cors requests tushare 2>/dev/null || true

# 检查配置
if [ ! -f "config.json" ]; then
    if [ -f "config.json.example" ]; then
        echo "⚠️  配置文件不存在，使用示例配置..."
        cp config.json.example config.json
        echo "❌ 请编辑 config.json 设置你的 Tushare Token"
        echo "   获取 token: https://www.tushare.pro"
        exit 1
    fi
fi

# 显示帮助
if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    .venv/bin/python src/pipeline.py --help
    exit 0
fi

# 默认运行示例分析
echo "🚀 启动 AlphaQuant 智投系统..."
echo ""
echo "使用方法："
echo "  单股票分析:    python src/pipeline.py --code 600160"
echo "  批量分析:      python src/pipeline.py --pool sample_stock_pool.csv"
echo "  权重优化:      python src/pipeline.py --code 600160 --optimize ic_weighted"
echo ""
echo "或执行:"
.venv/bin/python src/pipeline.py "$@"
