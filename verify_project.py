#!/usr/bin/env python3
"""
AlphaQuant 项目完整性检查脚本
验证所有模块可正确导入，项目结构完整
"""
import sys
import os

def check_project():
    """检查项目完整性"""
    print("=" * 60)
    print("📦 AlphaQuant 智投系统 — 项目完整性检查")
    print("=" * 60)
    
    # 检查 Python 版本
    print(f"\n✅ Python 版本: {sys.version.split()[0]}")
    
    # 添加 src 路径
    project_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(project_dir, 'src'))
    
    checks = {
        "核心模块": [
            ("pipeline", "from pipeline import run_pipeline"),
            ("factors", "from factors import MarketFactorCalculator"),
            ("optimization", "from optimization import WeightOptimizer"),
            ("backtest", "from backtest import BacktestEngine"),
        ],
        "集成模块": [
            ("astock_integration", "from astock_integration import determine_trading_action"),
            ("mx_integration", "from mx_integration import enrich_stock_report"),
        ],
        "数据支持": [
            ("numpy", "import numpy"),
            ("pandas", "import pandas"),
            ("sklearn", "import sklearn"),
            ("tushare", "import tushare"),
        ]
    }
    
    failed = []
    
    for category, modules in checks.items():
        print(f"\n📋 {category}:")
        for name, import_stmt in modules:
            try:
                exec(import_stmt)
                print(f"  ✅ {name}")
            except Exception as e:
                print(f"  ❌ {name}: {str(e)[:50]}")
                failed.append(name)
    
    # 检查文件结构
    print(f"\n📂 项目文件结构:")
    required_dirs = [
        'src',
        'src/factors',
        'src/backtest',
        'src/optimization',
        'src/lib',
    ]
    
    for dir_path in required_dirs:
        full_path = os.path.join(project_dir, dir_path)
        if os.path.isdir(full_path):
            print(f"  ✅ {dir_path}/")
        else:
            print(f"  ❌ {dir_path}/ (缺失)")
            failed.append(dir_path)
    
    # 检查关键文件
    required_files = [
        'src/pipeline.py',
        'src/factors/market_factors.py',
        'src/factors/sentiment_factors.py',
        'src/factors/quality_factors.py',
        'src/optimization/__init__.py',
        'src/backtest/__init__.py',
        'src/lib/common.py',
    ]
    
    print(f"\n📄 关键文件:")
    for file_path in required_files:
        full_path = os.path.join(project_dir, file_path)
        if os.path.isfile(full_path):
            print(f"  ✅ {file_path}")
        else:
            print(f"  ❌ {file_path} (缺失)")
            failed.append(file_path)
    
    # 总结
    print("\n" + "=" * 60)
    if not failed:
        print("🎉 项目检查完毕！所有模块和文件都已就绪")
        print("\n✨ 使用方法:")
        print("  python src/pipeline.py --code 600160")
        print("  python src/pipeline.py --pool sample_stock_pool.csv")
        print("\n⚙️ 需要配置 Tushare Token:")
        print("  1. 复制 config.json.example 为 config.json")
        print("  2. 设置你的 Tushare Token")
        print("  3. 获取 Token: https://www.tushare.pro")
        return 0
    else:
        print(f"❌ 检查失败，发现 {len(failed)} 个问题:")
        for item in failed:
            print(f"   - {item}")
        return 1

if __name__ == '__main__':
    sys.exit(check_project())
