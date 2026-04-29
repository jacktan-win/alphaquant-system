#!/usr/bin/env python3
"""
AlphaQuant 智投系统 — 项目启动总结
"""
import os
import sys

def main():
    project_dir = os.path.dirname(os.path.abspath(__file__))
    print("\n" + "=" * 70)
    print("🎉 AlphaQuant 智投系统 — 项目打包完成！".center(70))
    print("=" * 70)
    
    print("\n📦 项目状态：✅ 已完整打包，可以运行\n")
    
    print("✨ 核心功能已就绪：")
    print("   • 13 个因子（市场、情绪、质量）")
    print("   • 4 种权重优化方法")
    print("   • 回测与 IC 分析")
    print("   • astock-analyst 交易逻辑集成")
    print()
    
    print("📊 快速开始：")
    print()
    print("  第1步：配置 Tushare Token")
    print("  ────────────────────────")
    config_path = os.path.join(project_dir, "config.json")
    example_path = os.path.join(project_dir, "config.json.example")
    
    if os.path.exists(config_path):
        print(f"  ✅ 已找到: {config_path}")
        print("     请检查 Token 是否已正确设置")
    else:
        print(f"  📋 配置模板: {example_path}")
        print(f"  $ cp config.json.example config.json")
        print(f"  $ nano config.json  # 编辑并设置你的 Token")
    print()
    
    print("  第2步：运行分析")
    print("  ──────────────")
    print("  # 单股票分析")
    print("  $ python src/pipeline.py --code 600160")
    print()
    print("  # 批量分析")
    print("  $ python src/pipeline.py --pool sample_stock_pool.csv")
    print()
    print("  # 权重优化")
    print("  $ python src/pipeline.py --code 600160 --optimize ic_weighted")
    print()
    
    print("📚 文档：")
    print("  • QUICKSTART.md     - 使用指南")
    print("  • ALPHAQUANT_README.md - 系统设计文档")
    print("  • README.md         - 项目概述")
    print()
    
    print("🔧 验证项目完整性：")
    print("  $ python verify_project.py")
    print()
    
    print("=" * 70)
    print("💡 提示：获取 Tushare Token 请访问 https://www.tushare.pro".center(70))
    print("=" * 70 + "\n")

if __name__ == '__main__':
    main()
