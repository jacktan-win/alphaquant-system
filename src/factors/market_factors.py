#!/usr/bin/env python3
"""
市场因子计算 — Beta、市值、流动性、相对强度
基于 tushare 数据，集成 astock-analyst 缓存层
"""
import sys, os
import numpy as np
import pandas as pd

# 复用 astock-analyst 的公共库
_ASTOCK_DIR = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'skills', 'astock-analyst', 'scripts')
sys.path.insert(0, _ASTOCK_DIR)
from lib.common import calc_ma

try:
    import tushare as ts
except ImportError:
    ts = None


class MarketFactorCalculator:
    """
    市场因子计算器
    需要 tushare pro 实例和已缓存的日线数据
    """

    def __init__(self, pro_api):
        self.pro = pro_api
        self._benchmark_cache = None
        self._sector_index_cache = {}

    def _to_returns(self, series):
        values = np.asarray(series, dtype=float)
        if len(values) < 2:
            return values

        # 如果数值明显是价格序列，则转换为收益率
        if np.nanmax(values) > 50 or np.nanmin(values) < -20:
            return np.diff(values) / values[:-1]

        first = values[0]
        if first != 0:
            ratio = values[-1] / first
            if ratio > 1.5 or ratio < 0.5:
                return np.diff(values) / values[:-1]

        return values

    def calc_beta(self, stock_returns, benchmark_returns):
        """
        Beta 系数 — 个股相对于沪深300的系统性风险
        公式: β = Cov(R_stock, R_benchmark) / Var(R_benchmark)
        返回归一化到 0-1 的因子暴露（市场中性 ~0.5, 高Beta ~1.0）
        """
        s = self._to_returns(stock_returns)
        b = self._to_returns(benchmark_returns)

        if len(s) < 20 or len(b) < 20:
            return 0.5

        min_len = min(len(s), len(b))
        s = s[-min_len:]
        b = b[-min_len:]

        cov = np.cov(s, b)[0, 1]
        var = np.var(b)

        if var == 0:
            return 0.5

        beta = cov / var

        # 归一化：beta ∈ [0.3, 1.5] 映射到 [0, 1]
        normalized = np.clip((beta - 0.3) / 1.2, 0, 1)
        return round(normalized, 4)

    def calc_size_factor(self, total_mv_billion):
        """
        市值因子 — 小盘股溢价效应
        total_mv_billion: 总市值（亿元）
        返回 0-1，越小分值越高
        """
        if total_mv_billion is None or total_mv_billion <= 0:
            return 0.5

        # 规模递减函数：用对数映射
        # 50亿 ~ 0.9, 500亿 ~ 0.5, 5000亿 ~ 0.1
        log_mv = np.log10(total_mv_billion)
        score = 1.0 - (log_mv - np.log10(50)) / (np.log10(5000) - np.log10(50))
        return round(np.clip(score, 0, 1), 4)

    def calc_liquidity_factor(self, turnover_rate_pct):
        """
        流动性因子 — 换手率反映市场关注度
        适中换手率最优（太高=投机，太低=冷门）
        返回 0-1，换手率 2-10% 区间最优
        """
        if turnover_rate_pct is None:
            return 0.5

        # 倒U型评分：optimal range 2% ~ 10%
        if 2 <= turnover_rate_pct <= 5:
            return 1.0  # 黄金区间
        elif 5 < turnover_rate_pct <= 10:
            return round(1.0 - (turnover_rate_pct - 5) / 10, 4)
        elif 1 <= turnover_rate_pct < 2:
            return round(0.3 + (turnover_rate_pct - 1) * 0.7, 4)
        elif turnover_rate_pct < 1:
            return 0.1  # 无人问津
        else:  # > 10%
            return round(max(0, 1.0 - (turnover_rate_pct - 10) / 20), 4)

    def calc_relative_strength(self, stock_returns, sector_returns):
        """
        相对强度 — 个股相对于行业的表现
        RS = 个股N日涨幅 / 行业N日涨幅
        返回 0-1，越强分值越高
        """
        if len(stock_returns) < 5 or len(sector_returns) < 5:
            return 0.5

        stock_prices = np.asarray(stock_returns, dtype=float)
        sector_prices = np.asarray(sector_returns, dtype=float)

        stock_ret = self._to_returns(stock_prices)
        sector_ret = self._to_returns(sector_prices)

        if len(stock_ret) < 5 or len(sector_ret) < 5:
            return 0.5

        period = min(20, min(len(stock_ret), len(sector_ret)))
        stock_return = np.prod(1 + stock_ret[-period:]) - 1
        sector_return = np.prod(1 + sector_ret[-period:]) - 1

        rs = (1 + stock_return) / (1 + sector_return) - 1 if (1 + sector_return) != 0 else 0
        rs_pct = rs * 100

        score = np.clip(0.5 + rs_pct / 20, 0, 1)
        return round(score, 4)

    def fetch_benchmark_returns(self, days=60):
        """获取沪深300指数收盘价并缓存"""
        if self._benchmark_cache is not None and len(self._benchmark_cache) >= days:
            return self._benchmark_cache[-days:]

        try:
            df = self.pro.index_daily(ts_code='000300.SH', limit=days)
            if df.empty:
                return []
            df = df.sort_values('trade_date')
            closes = df['close'].astype(float).values.tolist()
            self._benchmark_cache = closes
            return closes[-days:]
        except Exception:
            return []

    def fetch_sector_index(self, industry_name, days=60):
        """获取行业指数走势并缓存"""
        cache_key = (industry_name, days)
        if cache_key in self._sector_index_cache:
            return self._sector_index_cache[cache_key]

        try:
            df = self.pro.index_classify(level='L1', src='SW2021')
            if df.empty:
                return None
            match = df[df['industry_name'].str.contains(industry_name[:2], na=False)]
            if match.empty:
                return None
            idx_code = match.iloc[0]['index_code']
            df_idx = self.pro.index_daily(ts_code=idx_code, limit=days)
            if df_idx.empty:
                return None
            df_idx = df_idx.sort_values('trade_date')
            closes = df_idx['close'].astype(float).values.tolist()
            self._sector_index_cache[cache_key] = closes
            return closes
        except Exception:
            return None

    def compute_all(self, stock_data_dict):
        """
        一次性计算所有市场因子
        stock_data_dict: {
            'daily_returns': list of pct_chg,
            'total_mv_billion': float,
            'turnover_rate': float,
            'sector_close': list or None,
            'industry_name': str,
        }
        返回 dict: {因子名: (原始值, 归一化得分)}
        """
        results = {}
        returns = stock_data_dict.get('daily_returns', [])

        # Beta
        bench_returns = self.fetch_benchmark_returns()
        if bench_returns and returns:
            beta_raw = self.calc_beta(returns, bench_returns)
        else:
            beta_raw = 0.5
        results['beta'] = {'raw': None, 'score': beta_raw}

        # 市值
        size_score = self.calc_size_factor(stock_data_dict.get('total_mv_billion'))
        results['size'] = {'raw': stock_data_dict.get('total_mv_billion'), 'score': size_score}

        # 流动性
        liq_score = self.calc_liquidity_factor(stock_data_dict.get('turnover_rate'))
        results['liquidity'] = {'raw': stock_data_dict.get('turnover_rate'), 'score': liq_score}

        # 相对强度
        sector_close = stock_data_dict.get('sector_close')
        close_prices = stock_data_dict.get('close_prices', [])
        if sector_close is not None and len(sector_close) >= 5 and len(close_prices) >= 5:
            rs_score = self.calc_relative_strength(close_prices, sector_close)
        else:
            bench_close = self.fetch_benchmark_returns()
            if bench_close and len(close_prices) >= 5:
                rs_score = self.calc_relative_strength(close_prices, bench_close)
            else:
                rs_score = 0.5
        results['relative_strength'] = {'raw': None, 'score': rs_score}

        return results
