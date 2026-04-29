#!/usr/bin/env python3
"""
因子IC分析工具 — 评估因子有效性和权重计算
"""
import sys, os
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

_BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _BASE)
sys.path.insert(0, os.path.join(_BASE, '..', 'skills', 'astock-analyst', 'scripts'))

from lib.common import load_config, init_tushare
from factors.market_factors import MarketFactorCalculator
from factors.sentiment_factors import SentimentFactorCalculator
from factors.quality_factors import QualityFactorCalculator


class RollingICAnalyzer:
    """
    滚动IC分析器
    """
    def __init__(self, pro_api):
        self.pro = pro_api
        self.market_calc = MarketFactorCalculator(pro_api)
        self.sentiment_calc = SentimentFactorCalculator(pro_api)
        self.quality_calc = QualityFactorCalculator(pro_api)
    
    def fetch_stock_history(self, ts_code, years=2):
        """获取多年的历史数据"""
        try:
            # 计算开始日期
            end_date = datetime.now().strftime('%Y%m%d')
            start_date = (datetime.now() - timedelta(days=365*years)).strftime('%Y%m%d')
            
            # 获取日线数据
            df = self.pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            if df.empty:
                return None
            
            df = df.sort_values('trade_date')
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            df.set_index('trade_date', inplace=True)
            
            # 添加日收益
            df['returns'] = df['pct_chg'] / 100
            return df
        except Exception as e:
            print(f"获取历史数据失败: {e}")
            return None
    
    def calculate_factors(self, df, ts_code=None, window=60):
        """
        滚动窗口计算因子
        """
        factor_scores = []
        
        for i in range(window, len(df)):
            window_data = df.iloc[i-window:i]
            daily_data = window_data.iloc[-1]
            
            try:
                factors = {
                    # 市场因子（简化版）
                    'beta': self.calc_beta(window_data),
                    'size': self.calc_size(daily_data),
                    'liquidity': self.calc_liquidity(window_data),
                    'relative_strength': self.calc_rs(window_data),
                    
                    # 情绪因子（简化版）
                    'money_flow': self.calc_money_flow(window_data),
                    'volume_price_div': self.calc_vp_div(window_data),
                    
                    # 质量因子（简化版，用TTM近似）
                    'earnings_quality': self.calc_earnings_quality(ts_code) if ts_code else 0.5,
                    'financial_health': self.calc_financial_health(ts_code) if ts_code else 0.5,
                }
                factor_scores.append({
                    'date': df.index[i],
                    **factors
                })
            except Exception as e:
                print(f"计算因子失败: {e}")
                continue
        
        return pd.DataFrame(factor_scores).set_index('date')
    
    def calc_beta(self, window_data):
        """简化版Beta"""
        try:
            # 简化：用大盘收益的相关性近似
            bench_returns = self.fetch_benchmark_returns(window_data)
            if bench_returns is None:
                return 0.5
            corr = np.corrcoef(window_data['returns'], bench_returns)[0, 1]
            return max(0, min(1, corr + 0.5))  # 归一化
        except:
            return 0.5
    
    def calc_size(self, daily_data):
        """简化版Size因子"""
        try:
            # 用总市值计算
            mv = daily_data['total_mv']
            return max(0, min(1, 1 - np.log(mv) / np.log(1e5)))  # 简化归一化
        except:
            return 0.5
    
    def calc_liquidity(self, window_data):
        """简化版流动性"""
        try:
            turnover = window_data['turnover_rate'].mean()
            if turnover < 1:
                return 0.2
            elif turnover > 10:
                return 0.8
            else:
                return turnover / 10
        except:
            return 0.5
    
    def calc_rs(self, window_data):
        """简化版相对强度"""
        try:
            recent = window_data.iloc[-20:]
            return max(0, min(1, recent['returns'].mean() + 0.1))
        except:
            return 0.5
    
    def calc_money_flow(self, window_data):
        """简化版资金流向"""
        try:
            avg_vol = window_data['vol'].mean()
            recent_vol = window_data.iloc[-5]['vol']
            ratio = recent_vol / avg_vol
            return max(0, min(1, ratio / 2))
        except:
            return 0.5
    
    def calc_vp_div(self, window_data):
        """简化版量价背离"""
        try:
            price_corr = window_data['close'].corr(window_data['vol'])
            return max(0, min(1, price_corr + 0.5))
        except:
            return 0.5
    
    def calc_earnings_quality(self, ts_code):
        """简化版盈利质量"""
        try:
            return self.quality_calc.calc_earnings_quality(ts_code)
        except:
            return 0.5
    
    def calc_financial_health(self, ts_code):
        """简化版财务健康"""
        try:
            return self.quality_calc.calc_financial_health(ts_code)
        except:
            return 0.5
    
    def fetch_benchmark_returns(self, window_data):
        """获取基准收益"""
        try:
            pro = self.pro
            start_date = window_data.index[0].strftime('%Y%m%d')
            end_date = window_data.index[-1].strftime('%Y%m%d')
            df = pro.index_daily(ts_code='000300.SH', start_date=start_date, end_date=end_date)
            if df.empty:
                return None
            df = df.sort_values('trade_date')
            returns = df['pct_chg'].values / 100
            return returns
        except:
            return None
    
    def analyze_rolling_ic(self, factor_scores, price_data, forward_period=5):
        """滚动IC分析"""
        if isinstance(price_data, pd.DataFrame) and 'close' in price_data.columns:
            price_series = price_data['close'].astype(float)
        else:
            price_series = pd.Series(price_data, dtype=float)

        future_returns = price_series.shift(-forward_period) / price_series - 1
        results = {}

        for factor in factor_scores.columns:
            f_vals = factor_scores[factor].dropna()
            common = f_vals.index.intersection(future_returns.dropna().index)
            if len(common) < 10:
                results[factor] = {
                    'mean_ic': None,
                    'std_ic': None,
                }
                continue

            ic = f_vals.loc[common].corr(future_returns.loc[common], method='spearman')
            results[factor] = {
                'mean_ic': round(float(ic) if not np.isnan(ic) else 0, 4),
                'std_ic': None,
            }
            print(f"因子{factor}: 均值IC={ic:.3f}")

        return results
    
    def get_optimal_weights(self, factor_scores, returns):
        """
        基于IC计算最优权重
        """
        weights = {}
        common_idx = factor_scores.index.intersection(returns.index)
        if len(common_idx) < 5:
            return {factor: round(1.0 / len(factor_scores.columns), 4) for factor in factor_scores.columns}

        for factor in factor_scores.columns:
            ic = factor_scores.loc[common_idx, factor].corr(returns.loc[common_idx], method='spearman')
            weights[factor] = abs(ic) if not np.isnan(ic) else 0
        
        total = sum(weights.values())
        if total > 0:
            weights = {k: round(v/total, 4) for k, v in weights.items()}
        else:
            weights = {factor: round(1.0 / len(factor_scores.columns), 4) for factor in factor_scores.columns}
        
        print("\n最优权重:")
        for k, v in weights.items():
            print(f"{k}: {v:.4f}")
        
        return weights


def main():
    import argparse
    parser = argparse.ArgumentParser(description='滚动IC分析')
    parser.add_argument('--code', required=True, help='股票代码')
    parser.add_argument('--years', type=float, default=2, help='历史数据年限')
    args = parser.parse_args()
    
    config = load_config()
    pro = init_tushare(config)
    
    # 解析代码
    code, market = args.code.split('.') if '.' in args.code else (args.code, None)
    if not market:
        market = 'SZ' if args.code.startswith('0') or args.code.startswith('3') else 'SH'
        
    ts_code = f"{code}.{market}"
    
    analyzer = RollingICAnalyzer(pro)
    
    print(f"📊 开始分析 {ts_code} 滚动IC...")
    
    # 1. 获取历史数据
    print("1. 获取历史数据...")
    df = analyzer.fetch_stock_history(ts_code, args.years)
    if df is None:
        print("❌ 获取历史数据失败")
        return
    
    # 2. 计算滚动因子
    print("2. 计算滚动因子...")
    factor_scores = analyzer.calculate_factors(df)
    if factor_scores.empty:
        print("❌ 计算因子失败")
        return
    
    # 3. 滚动IC分析
    print("3. 滚动IC分析...")
    ic_results = analyzer.analyze_rolling_ic(factor_scores, df)
    for factor, stats in ic_results.items():
        print(f"{factor} IC: {stats['mean_ic']}")

    # 4. 计算最优权重
    print("4. 计算最优权重...")
    forward_returns = df['close'].astype(float).pct_change().shift(-5).dropna()
    weights = analyzer.get_optimal_weights(factor_scores, forward_returns)
    print("权重计算完成。")


if __name__ == '__main__':
    main()
