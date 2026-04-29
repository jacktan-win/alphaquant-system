#!/usr/bin/env python3
"""
滚动回测模块 — 支持多因子历史IC分析
"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

def fetch_historical_data(pro, ts_code, start_date, end_date):
    """获取区间内所有数据"""
    try:
        df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        if df.empty:
            return None
        df = df.sort_values('trade_date')
        return df
    except Exception:
        return None

def rolling_factor_calculation(calc_func, data, window=60):
    """
    滚动窗口因子计算
    calc_func: 因子计算函数，接收窗口数据
    data: 原始数据
    window: 窗口大小
    """
    results = []
    for i in range(window, len(data) + 1):
        window_data = data.iloc[i-window:i]
        score = calc_func(window_data)
        results.append({'date': data.iloc[i-1].name, 'score': score})
    return pd.DataFrame(results)

class RollingICAnalyzer:
    """滚动IC分析"""
    
    def __init__(self, pro_api):
        self.pro = pro_api
    
    def calculate_ic(self, factor_series, forward_returns, period=5):
        """
        计算滚动IC
        factor_series: pd.Series, index=date
        forward_returns: pd.Series, index=date
        """
        fwd_ret = forward_returns.rolling(period).sum().shift(-period)
        
        common_idx = factor_series.dropna().index.intersection(fwd_ret.dropna().index)
        if len(common_idx) < 10:
            return None
        
        ic = factor_series.loc[common_idx].corr(fwd_ret.loc[common_idx], method='spearman')
        return ic
    
    def multi_period_ic(self, factor_series, forward_returns, periods=[1,5,10,20]):
        """多周期IC分析"""
        results = {}
        for period in periods:
            ic = self.calculate_ic(factor_series, forward_returns, period)
            results[f'T+{period}'] = ic if ic is not None else np.nan
        return results
    
    def factor_ic_analysis(self, factor_name, factor_history, price_data, periods=[1,5,10,20]):
        """单因子IC分析"""
        factor_series = pd.Series(
            data=[d['score'] for d in factor_history],
            index=pd.to_datetime([d['date'] for d in factor_history])
        )
        
        returns = price_data.pct_change().dropna()
        
        return self.multi_period_ic(factor_series, returns, periods)


class BatchProcessor:
    """批量股票处理器"""
    
    def __init__(self, pro_api):
        self.pro = pro_api
        self.pipeline = None
        
    def load_stock_pool(self, pool_file):
        """加载股票池"""
        df = pd.read_csv(pool_file)
        return df['ts_code'].tolist()
        
    def analyze_stock_pool(self, stock_list, optimize_method='equal'):
        """批量分析股票池"""
        from ..pipeline import run_pipeline

        results = []
        for ts_code in stock_list:
            try:
                # 解析代码
                code, market = ts_code.split('.') if '.' in ts_code else (ts_code, None)
                # 运行多因子分析
                report = run_pipeline(code, optimize_method, pro=self.pro)
                results.append({
                    'ts_code': ts_code,
                    'composite_score': report['composite_score'],
                    'grade': report['grade'],
                    'suggestion': report['suggestion'],
                })
            except Exception as e:
                print(f"Error analyzing {ts_code}: {e}")
                continue
        
        return pd.DataFrame(results)
        
    def rank_stocks(self, analysis_results):
        """股票排序"""
        df = pd.DataFrame(analysis_results)
        df = df.sort_values('composite_score', ascending=False)
        df['rank'] = df['composite_score'].rank(ascending=False, method='first')
        return df


def run_backtest_with_ic(pro, ts_code, start_date, end_date, optimize_method='equal'):
    """完整回测 + IC分析流程"""
    from ..pipeline import build_historical_factors
    from ..optimization import CompositeScorer
    from . import BacktestEngine

    # 拉取历史数据
    df = fetch_historical_data(pro, ts_code, start_date, end_date)
    if df is None or df.empty:
        return None

    df = df.sort_values('trade_date')
    df['trade_date'] = pd.to_datetime(df['trade_date'])
    df.set_index('trade_date', inplace=True)
    df['close'] = df['close'].astype(float)

    # 计算历史因子
    factor_history = build_historical_factors(pro, *ts_code.split('.'), df.index)
    if factor_history is None or factor_history.empty:
        return None

    analyzer = RollingICAnalyzer(pro)
    forward_returns = df['close'].pct_change().shift(-5)

    ic_results = {}
    for factor in factor_history.columns:
        ic_results[factor] = analyzer.multi_period_ic(factor_history[factor], forward_returns, periods=[1, 5, 10, 20])

    optimal_weights = analyzer.get_optimal_weights(factor_history, forward_returns.dropna())
    scorer = CompositeScorer(optimal_weights)
    backtest_engine = BacktestEngine(scorer)
    backtest_results = backtest_engine.run(factor_history.to_dict('index'), df['close'])

    return {
        'ts_code': ts_code,
        'start_date': start_date,
        'end_date': end_date,
        'factor_history': factor_history,
        'ic_results': ic_results,
        'optimal_weights': optimal_weights,
        'backtest': backtest_results,
    }
