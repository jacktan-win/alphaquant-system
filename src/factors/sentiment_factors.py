#!/usr/bin/env python3
"""
情绪因子计算 — 资金流向、量价背离、北向资金、涨停强度
基于 tushare moneyflow 和日线数据
"""
import sys, os
import numpy as np
import pandas as pd

_ASTOCK_DIR = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'skills', 'astock-analyst', 'scripts')
sys.path.insert(0, _ASTOCK_DIR)


class SentimentFactorCalculator:
    """情绪因子计算器"""

    def __init__(self, pro_api):
        self.pro = pro_api

    def calc_money_flow_factor(self, ts_code, days=5):
        """
        资金流向因子 — 主力资金净流入/流出
        计算近N日大单净流入占比
        """
        try:
            df = self.pro.moneyflow(ts_code=ts_code, limit=days)
            if df.empty:
                return {'net_mf_ratio': 0.5, 'detail': {}}

            total_vol = df['vol'].sum()
            if total_vol == 0:
                return {'net_mf_ratio': 0.5, 'detail': {}}

            buy_lg = df['buy_lg_vol'].sum()
            sell_lg = df['sell_lg_vol'].sum()
            buy_elg = df['buy_elg_vol'].sum()
            sell_elg = df['sell_elg_vol'].sum()

            # 主力净买 = 大单净买 + 超大单净买
            net_major = (buy_lg + buy_elg) - (sell_lg + sell_elg)
            net_ratio = net_major / total_vol

            # 归一化：-0.2 → 0, 0 → 0.5, 0.2 → 1.0
            score = np.clip(0.5 + net_ratio * 2.5, 0, 1)

            return {
                'net_mf_ratio': round(score, 4),
                'detail': {
                    'net_major_vol': round(float(net_major), 0),
                    'net_ratio_pct': round(float(net_ratio * 100), 2),
                    'buy_elg_vol': round(float(buy_elg), 0),
                    'sell_elg_vol': round(float(sell_elg), 0),
                }
            }
        except Exception:
            return {'net_mf_ratio': 0.5, 'detail': {}}

    def calc_volume_price_divergence(self, close_prices, volumes, period=10):
        """
        量价背离因子
        量价同向健康，背离预示反转
        公式：Corr(Δprice, Δvolume) 标准化
        """
        if len(close_prices) < period + 1 or len(volumes) < period + 1:
            return 0.5

        price_chg = np.diff(close_prices[-period - 1:])
        vol_chg = np.diff(volumes[-period - 1:])

        if np.std(price_chg) == 0 or np.std(vol_chg) == 0:
            return 0.5

        corr = np.corrcoef(price_chg, vol_chg)[0, 1]
        if np.isnan(corr):
            return 0.5

        # 正相关 = 健康，负相关 = 背离
        # 映射到 0-1：-1→0, 0→0.5, 1→1
        score = np.clip(0.5 + corr * 0.5, 0, 1)
        return round(score, 4)

    def calc_turnover_anomaly(self, turnover_series, period=20):
        """
        换手率异常因子 — 突然放量通常预示方向变化
        Z-score of latest turnover vs rolling mean
        """
        if len(turnover_series) < period:
            return 0.5

        hist = turnover_series[-period - 1:-1]
        latest = turnover_series[-1]

        mean = np.mean(hist)
        std = np.std(hist)

        if std == 0:
            return 0.5

        z = (latest - mean) / std

        # |Z| < 1: normal (0.5), |Z| > 2.5: extreme (0 or 1)
        # 适度放量(0.5 < Z < 1.5)为最佳(涨时有量)
        abs_z = abs(z)

        if abs_z < 0.5:
            score = 0.5  # 正常
        elif abs_z < 2.0:
            # 适度异常 → 看方向
            score = 0.7 if z > 0 else 0.3  # 放量偏多，缩量偏空
        else:
            score = 0.85 if z > 0 else 0.15  # 极度异常

        return round(score, 4)

    def calc_limit_strength(self, ts_code, days=10):
        """
        涨停强度因子 — 近N日涨停次数和封板力度
        """
        try:
            df = self.pro.stk_limit(ts_code=ts_code, limit=days)
            if df.empty:
                return 0.5

            up_count = int(df['up_count'].sum()) if 'up_count' in df.columns else 0
            total_days = len(df)

            if total_days == 0:
                return 0.5

            # 涨停率
            limit_ratio = up_count / total_days
            # 0% → 0.2 (没涨停也正常), 5% → 0.5, 20% → 1.0
            score = np.clip(0.2 + limit_ratio * 4.0, 0, 1)
            return round(score, 4)
        except Exception:
            return 0.5

    def compute_all(self, ts_code, daily_df, turnover_rate=None):
        """
        一次性计算所有情绪因子
        daily_df: tushare daily DataFrame (sorted by trade_date ascending)
        返回 dict
        """
        results = {}

        # 1. 资金流向
        mf = self.calc_money_flow_factor(ts_code)
        results['money_flow'] = mf

        # 2. 量价背离
        if daily_df is not None and len(daily_df) >= 11:
            close_prices = daily_df['close'].astype(float).values
            volumes = daily_df['vol'].astype(float).values
            vp_div = self.calc_volume_price_divergence(close_prices, volumes)
        else:
            vp_div = 0.5
        results['volume_price_div'] = {'score': vp_div}

        # 3. 换手率异常
        if daily_df is not None and len(daily_df) >= 21 and 'turnover_rate' in daily_df.columns:
            tr_series = daily_df['turnover_rate'].astype(float).values
            tr_anomaly = self.calc_turnover_anomaly(tr_series)
        elif turnover_rate is not None:
            tr_anomaly = 0.5
        else:
            tr_anomaly = 0.5
        results['turnover_anomaly'] = {'score': tr_anomaly}

        # 4. 涨停强度
        limit_score = self.calc_limit_strength(ts_code)
        results['limit_strength'] = {'score': limit_score}

        return results
