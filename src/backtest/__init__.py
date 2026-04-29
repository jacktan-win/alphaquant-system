#!/usr/bin/env python3
"""
回测引擎 — 多因子模型绩效验证
支持滚动窗口回测、IC分析、绩效指标
"""
import numpy as np
import pandas as pd
from datetime import datetime


class BacktestEngine:
    """多因子回测引擎"""

    def __init__(self, composite_scorer=None):
        self.scorer = composite_scorer
        self.results = None

    def run(self, factor_history, price_data, rebalance_freq='M', lookback=12):
        """
        滚动窗口回测
        factor_history: dict {date: {factor_name: score}}
        price_data: Series with datetime index (close prices)
        rebalance_freq: 调仓频率 ('M' monthly, 'W' weekly)
        lookback: 因子计算回溯月数
        """
        if self.scorer is None:
            raise ValueError("需要设置 composite_scorer")

        # 转换为DataFrame
        factor_df = pd.DataFrame.from_dict(factor_history, orient='index')
        factor_df.index = pd.to_datetime(factor_df.index)
        factor_df = factor_df.sort_index()

        # 对齐价格和因子日期
        common_dates = factor_df.index.intersection(price_data.index)
        if len(common_dates) < 2:
            return {'error': '数据不足，无法回测'}

        factor_df = factor_df.loc[common_dates]
        price_series = price_data.loc[common_dates]

        # 计算每个调仓日的综合得分
        scores = []
        dates = []

        for i, date in enumerate(factor_df.index):
            factor_values = factor_df.iloc[i].to_dict()
            # 过滤NaN
            factor_values = {k: v for k, v in factor_values.items() if not np.isnan(v)}
            score = self.scorer.score(factor_values)
            scores.append(score)
            dates.append(date)

        score_series = pd.Series(scores, index=dates, name='composite_score')

        # 计算策略收益
        returns = price_series.pct_change().dropna()
        strategy_returns = self._simulate_strategy(score_series, returns, rebalance_freq)

        # 绩效指标
        metrics = self._calculate_metrics(strategy_returns)

        self.results = {
            'score_series': score_series,
            'strategy_returns': strategy_returns,
            'metrics': metrics,
        }
        return self.results

    def _simulate_strategy(self, score_series, daily_returns, freq):
        """
        模拟策略：得分 > 50 持仓，<=50 空仓（简化版）
        """
        # 重采样到调仓频率
        resampled = score_series.resample(freq).last().dropna()

        strategy_ret = pd.Series(0.0, index=daily_returns.index)

        current_signal = 0
        for i, date in enumerate(daily_returns.index):
            # 检查是否有新的调仓信号
            if date in resampled.index or date >= resampled.index[0]:
                # 找到最近的调仓日
                past_signals = resampled[resampled.index <= date]
                if not past_signals.empty:
                    last_score = past_signals.iloc[-1]
                    current_signal = 1 if last_score > 50 else 0  # 1=持仓, 0=空仓

            strategy_ret.iloc[i] = daily_returns.iloc[i] * current_signal

        return strategy_ret

    def _calculate_metrics(self, strategy_returns):
        """计算绩效指标"""
        rets = strategy_returns.values
        rets = rets[~np.isnan(rets)]

        if len(rets) < 2:
            return {'error': '收益序列过短'}

        # 总收益
        total_return = float(np.prod(1 + rets) - 1)

        # 年化收益（假设252交易日）
        annual_return = float((1 + total_return) ** (252 / len(rets)) - 1)

        # 年化波动率
        annual_vol = float(np.std(rets) * np.sqrt(252))

        # Sharpe 比率（假设无风险利率2%）
        sharpe = (annual_return - 0.02) / annual_vol if annual_vol > 0 else 0

        # 最大回撤
        cumulative = np.cumprod(1 + rets)
        peak = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - peak) / peak
        max_drawdown = float(drawdown.min())

        # 胜率
        win_rate = float(np.sum(rets > 0) / len(rets))

        # 盈亏比
        gains = rets[rets > 0]
        losses = rets[rets < 0]
        profit_loss_ratio = abs(gains.mean() / losses.mean()) if len(losses) > 0 else float('inf')

        # Calmar比率
        calmar = annual_return / abs(max_drawdown) if max_drawdown != 0 else 0

        return {
            'total_return': round(total_return * 100, 2),
            'annual_return': round(annual_return * 100, 2),
            'annual_volatility': round(annual_vol * 100, 2),
            'sharpe_ratio': round(sharpe, 2),
            'max_drawdown': round(max_drawdown * 100, 2),
            'win_rate': round(win_rate * 100, 1),
            'profit_loss_ratio': round(float(profit_loss_ratio), 2) if profit_loss_ratio != float('inf') else '∞',
            'calmar_ratio': round(calmar, 2),
            'total_days': len(rets),
        }

    def analyze_ic(self, factor_history, forward_returns, periods=[1, 5, 20]):
        """
        IC分析 — 各因子在不同前瞻期的信息系数
        factor_history: DataFrame, index=date, columns=factor_names
        forward_returns: Series, index=date
        """
        results = {}
        for period in periods:
            fwd_ret = forward_returns.rolling(period).sum().shift(-period)
            ic_results = {}
            for col in factor_history.columns:
                common = factor_history[col].dropna().index.intersection(fwd_ret.dropna().index)
                if len(common) < 10:
                    ic_results[col] = None
                    continue
                ic = factor_history.loc[common, col].corr(fwd_ret.loc[common], method='spearman')
                ic_results[col] = round(ic, 4) if not np.isnan(ic) else 0
            results[f'T+{period}'] = ic_results

        return results

    def summary(self):
        """打印回测摘要"""
        if self.results is None:
            return "尚未运行回测"

        m = self.results['metrics']
        lines = [
            "=" * 55,
            "📊 多因子模型回测结果",
            "=" * 55,
            f"📈 总收益:     {m.get('total_return', 'N/A')}%",
            f"📈 年化收益:   {m.get('annual_return', 'N/A')}%",
            f"📉 年化波动:   {m.get('annual_volatility', 'N/A')}%",
            f"🎯 Sharpe:     {m.get('sharpe_ratio', 'N/A')}",
            f"📉 最大回撤:   {m.get('max_drawdown', 'N/A')}%",
            f"✅ 胜率:       {m.get('win_rate', 'N/A')}%",
            f"📊 盈亏比:     {m.get('profit_loss_ratio', 'N/A')}",
            f"⚡ Calmar:     {m.get('calmar_ratio', 'N/A')}",
            f"📅 回测天数:   {m.get('total_days', 'N/A')}",
            "=" * 55,
            "",
            "💡 解读:",
            f"Sharpe {m.get('sharpe_ratio', 0)}: " + (
                "优秀(>1.5)" if m.get('sharpe_ratio', 0) > 1.5 else
                "良好(>1.0)" if m.get('sharpe_ratio', 0) > 1.0 else
                "一般(>0.5)" if m.get('sharpe_ratio', 0) > 0.5 else
                "偏低(<0.5)"
            ),
            f"最大回撤 {m.get('max_drawdown', 0)}%: " + (
                "控制良好(<10%)" if abs(m.get('max_drawdown', 0)) < 10 else
                "中等(10-20%)" if abs(m.get('max_drawdown', 0)) < 20 else
                "偏大(>20%)"
            ),
        ]
        return '\n'.join(lines)
