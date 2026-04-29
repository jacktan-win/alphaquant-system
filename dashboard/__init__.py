#!/usr/bin/env python3
"""
因子分析Web仪表盘
"""
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import pandas as pd
import numpy as np
from datetime import datetime
import sys, os

# 添加项目路径
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _BASE)

app = Flask(__name__)
CORS(app)

# 全局数据存储
stock_pool_data = {}
factor_performance = {}
istorical_ic = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stock-pool')
def get_stock_pool():
    """获取股票池数据"""
    return jsonify({
        'stocks': _get_stock_pool_data()
    })

@app.route('/api/factor-performance')
def get_factor_performance():
    """获取因子绩效数据"""
    return jsonify({
        'factors': _get_factor_performance()
    })

@app.route('/api/historical-ic')
def get_historical_ic():
    """获取历史IC数据"""
    return jsonify({
        'ic_data': _get_historical_ic()
    })

@app.route('/api/analyze-stock', methods=['POST'])
def analyze_stock():
    """分析单只股票"""
    data = request.json
    code = data.get('code')
    if not code:
        return jsonify({'error': 'No code provided'}), 400
    
    # 运行多因子分析
    from pipeline import run_single_pipeline
    report = run_single_pipeline(code)
    
    return jsonify({
        'report': report
    })

@app.route('/api/analyze-batch', methods=['POST'])
def analyze_batch():
    """批量分析"""
    data = request.json
    codes = data.get('codes')
    if not codes:
        return jsonify({'error': 'No codes provided'}), 400
    
    from pipeline import run_batch_pipeline
    df = run_batch_pipeline(codes)
    
    return jsonify({
        'data': df.to_dict('records')
    })

def _get_stock_pool_data():
    """生成模拟股票池数据"""
    return [
        {
            'code': '600160.SH',
            'name': '巨化股份',
            'score': 57.6,
            'grade': 'C',
            'trend': 0.3,
            'industry': '化工原料'
        },
        {
            'code': '300290.SZ',
            'name': '荣科科技',
            'score': 51.9,
            'grade': 'C',
            'trend': -0.1,
            'industry': '软件服务'
        },
        {
            'code': '000733.SZ',
            'name': '振华科技',
            'score': 51.4,
            'grade': 'C',
            'trend': -0.2,
            'industry': '元器件'
        },
        {
            'code': '600519.SH',
            'name': '贵州茅台',
            'score': 37.0,
            'grade': 'D',
            'trend': -0.5,
            'industry': '白酒'
        },
        {
            'code': '002594.SZ',
            'name': '比亚迪',
            'score': 38.4,
            'grade': 'D',
            'trend': -0.3,
            'industry': '汽车整车'
        }
    ]

def _get_factor_performance():
    """获取因子绩效"""
    factors = [
        {
            'name': 'Beta系数',
            'mean_ic': 0.123,
            'std_ic': 0.045,
            'coverage': 0.85,
            'trend': 0.03
        },
        {
            'name': '市值规模',
            'mean_ic': 0.087,
            'std_ic': 0.062,
            'coverage': 0.95,
            'trend': -0.05
        },
        {
            'name': '流动性',
            'mean_ic': 0.156,
            'std_ic': 0.032,
            'coverage': 0.90,
            'trend': 0.08
        },
        {
            'name': '盈利质量',
            'mean_ic': 0.045,
            'std_ic': 0.078,
            'coverage': 0.80,
            'trend': -0.02
        },
        {
            'name': '财务健康',
            'mean_ic': 0.068,
            'std_ic': 0.054,
            'coverage': 0.85,
            'trend': 0.01
        }
    ]
    return factors

def _get_historical_ic():
    """生成历史IC数据"""
    dates = pd.date_range(start='2026-01-01', end=datetime.now().date(), freq='W')
    ic_data = {
        'dates': [d.strftime('%Y-%m-%d') for d in dates],
        'beta': np.random.normal(0.1, 0.05, len(dates)),
        'size': np.random.normal(0.08, 0.06, len(dates)),
        'liquidity': np.random.normal(0.15, 0.04, len(dates)),
        'earnings_quality': np.random.normal(0.05, 0.08, len(dates))
    }
    return ic_data

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)