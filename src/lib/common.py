#!/usr/bin/env python3
"""
本地公共库 — 替代外部 astock-analyst 的 lib.common
"""
import os
import json
import tushare as ts


def load_config():
    """
    加载配置，优先读取环境变量 TUSHARE_TOKEN，否则从本地配置文件读取
    """
    # 尝试从环境变量读取 token
    token = os.getenv('TUSHARE_TOKEN')
    if token:
        return {'tushare_token': token}
    
    # 尝试从本地配置文件读取
    config_paths = [
        os.path.expanduser('~/.alphaquant/config.json'),
        os.path.expanduser('~/.config/alphaquant.json'),
        os.path.join(os.path.dirname(__file__), '..', '..', 'config.json'),
    ]
    
    for config_path in config_paths:
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    if 'tushare_token' in config:
                        return config
            except Exception:
                pass
    
    # 如果没有找到配置，返回默认值（用户需要设置环境变量）
    return {'tushare_token': 'your_token_here'}


def init_tushare(config):
    """
    初始化 tushare pro 客户端
    config: dict with 'tushare_token' key
    """
    token = config.get('tushare_token')
    if not token or token == 'your_token_here':
        raise ValueError(
            "Tushare token not configured. "
            "Set TUSHARE_TOKEN environment variable or create ~/.alphaquant/config.json"
        )
    
    ts.set_token(token)
    return ts.pro_api()


def parse_code(code):
    """
    解析股票代码
    600160 -> ('600160', 'SH')
    000001 -> ('000001', 'SZ')
    """
    code = str(code).strip()
    
    if '.' in code:
        parts = code.split('.')
        return parts[0], parts[1].upper()
    
    # 根据首位数字判断市场
    if code.startswith('6') or code.startswith('9'):
        return code, 'SH'
    elif code.startswith('0') or code.startswith('3'):
        return code, 'SZ'
    else:
        # 默认深市
        return code, 'SZ'


def calc_ma(series, period=20):
    """
    计算移动平均线（可选实现，目前未使用）
    """
    import numpy as np
    if len(series) < period:
        return np.array([np.nan] * len(series))
    
    ma = np.convolve(series, np.ones(period)/period, mode='valid')
    padding = np.array([np.nan] * (len(series) - len(ma)))
    return np.concatenate([padding, ma])
