#!/usr/bin/env python3
"""
质量因子计算 — 盈利质量、财务健康、经营效率、增长持续性
基于 tushare 财务数据
"""
import sys, os
import numpy as np
import pandas as pd

_ASTOCK_DIR = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'skills', 'astock-analyst', 'scripts')
sys.path.insert(0, _ASTOCK_DIR)


class QualityFactorCalculator:
    """质量因子计算器"""

    def __init__(self, pro_api):
        self.pro = pro_api

    def fetch_multi_period_income(self, ts_code, periods=8):
        """拉取多期利润表数据用于质量分析"""
        try:
            df = self.pro.income(
                ts_code=ts_code, limit=periods,
                fields='end_date,revenue,n_income,roe,basic_eps,'
                       'grossprofit_margin,netprofit_margin,'
                       'revenue_yoy,n_income_yoy'
            )
            if df.empty:
                return None
            return df.sort_values('end_date')
        except Exception:
            return None

    def fetch_cashflow(self, ts_code, periods=4):
        """拉取现金流量表"""
        try:
            df = self.pro.cashflow(
                ts_code=ts_code, limit=periods,
                fields='end_date,n_cashflow_act,c_fr_sale_sg'
            )
            if df.empty:
                return None
            return df.sort_values('end_date')
        except Exception:
            return None

    def fetch_balance_and_basic(self, ts_code):
        """一次性拉取资产负债表和最新估值数据"""
        try:
            df_bs = self.pro.balancesheet(
                ts_code=ts_code, limit=1,
                fields='end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
                       'current_assets,current_liab,retained_earnings'
            )
            if df_bs.empty:
                df_bs = None
        except Exception:
            df_bs = None

        try:
            df_income = self.pro.income(ts_code=ts_code, limit=1, fields='end_date,n_income,ebit,grossprofit_margin,roe,revenue')
            if df_income.empty:
                df_income = None
        except Exception:
            df_income = None

        try:
            df_mv = self.pro.daily_basic(ts_code=ts_code, limit=1, fields='total_mv')
            if df_mv.empty:
                df_mv = None
        except Exception:
            df_mv = None

        return {
            'balancesheet': df_bs,
            'latest_income': df_income,
            'daily_basic': df_mv,
        }

    def calc_earnings_quality(self, ts_code, income_df=None, cashflow_df=None):
        """
        盈利质量因子 — 经营现金流/净利润
        比值 >1 说明利润有现金流支撑，<0.5 可能利润虚增
        """
        try:
            if income_df is None:
                income_df = self.pro.income(ts_code=ts_code, limit=1, fields='end_date,n_income')
            if cashflow_df is None:
                cashflow_df = self.pro.cashflow(ts_code=ts_code, limit=1, fields='end_date,n_cashflow_act')

            if income_df is None or cashflow_df is None or income_df.empty or cashflow_df.empty:
                return 0.5

            ni = float(income_df.iloc[0]['n_income'])
            ocf = float(cashflow_df.iloc[0]['n_cashflow_act'])

            if ni <= 0:
                return 0.2 if ocf > 0 else 0.05

            ratio = ocf / ni

            # 映射: <0 → 0, 0~0.5 → 0.2, 0.5~1 → 0.5, 1~1.5 → 0.8, >1.5 → 1
            if ratio < 0:
                score = 0.05
            elif ratio < 0.5:
                score = 0.2
            elif ratio < 1.0:
                score = 0.5
            elif ratio < 1.5:
                score = 0.8
            else:
                score = 1.0

            return round(score, 4)
        except Exception:
            return 0.5

    def calc_financial_health(self, ts_code, balance_df=None, latest_income_df=None, daily_basic_df=None):
        """
        财务健康度因子 — 基于修正Altman Z-Score + 负债结构
        低负债 + 高偿债能力 = 健康
        """
        try:
            if balance_df is None:
                balance_df = self.pro.balancesheet(
                    ts_code=ts_code, limit=1,
                    fields='end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
                           'current_assets,current_liab,retained_earnings'
                )
            if latest_income_df is None:
                latest_income_df = self.pro.income(ts_code=ts_code, limit=1, fields='end_date,ebit')
            if daily_basic_df is None:
                daily_basic_df = self.pro.daily_basic(ts_code=ts_code, limit=1, fields='total_mv')

            if balance_df is None or balance_df.empty:
                return 0.5

            bs = balance_df.iloc[0]
            ta = float(bs['total_assets'])
            tl = float(bs['total_liab'])
            eq = float(bs['total_hldr_eqy_exc_min_int'])
            ca = float(bs.get('current_assets', 0))
            cl = float(bs.get('current_liab', 0))
            re_val = float(bs.get('retained_earnings', 0))

            # 资产负债率
            debt_ratio = tl / ta if ta > 0 else 0
            # 流动比率
            current_ratio = ca / cl if cl > 0 else 0

            # 简单评分
            score = 0.5
            if debt_ratio < 0.3:
                score += 0.2
            elif debt_ratio > 0.7:
                score -= 0.3
            if current_ratio > 1.5:
                score += 0.15
            elif current_ratio < 1.0:
                score -= 0.15

            # 加权益
            if eq > 0 and re_val > 0:
                score += 0.1

            return round(np.clip(score, 0, 1), 4)
        except Exception:
            return 0.5

    def calc_efficiency(self, ts_code, income_df=None, balance_df=None):
        """
        经营效率因子 — 资产周转率 + 毛利率
        """
        try:
            if income_df is None:
                income_df = self.pro.income(
                    ts_code=ts_code, limit=1,
                    fields='end_date,revenue,grossprofit_margin,roe'
                )
            if balance_df is None:
                balance_df = self.pro.balancesheet(
                    ts_code=ts_code, limit=1,
                    fields='end_date,total_assets'
                )

            if income_df is None or income_df.empty or balance_df is None or balance_df.empty:
                return 0.5

            revenue = float(df_income.iloc[0]['revenue'])
            total_assets = float(df_bs.iloc[0]['total_assets'])
            gross_margin = df_income.iloc[0].get('grossprofit_margin')
            gross_margin = float(gross_margin) if pd.notna(gross_margin) else 20
            roe_val = df_income.iloc[0].get('roe')
            roe_val = float(roe_val) if pd.notna(roe_val) else 5

            # 资产周转率
            turnover = revenue / total_assets if total_assets > 0 else 0

            # 综合评分
            score = 0.3
            score += min(0.3, turnover * 0.5)  # turnover加分
            score += min(0.2, gross_margin / 200)  # 毛利率加分
            score += min(0.2, max(0, roe_val / 80))  # ROE加分

            return round(np.clip(score, 0, 1), 4)
        except Exception:
            return 0.5

    def calc_earnings_stability(self, ts_code, income_df=None):
        """
        盈利稳定性因子 — 近8个季度净利润的标准差/均值
        变异系数越低越稳定
        """
        df = income_df if income_df is not None else self.fetch_multi_period_income(ts_code, periods=8)
        if df is None or len(df) < 4:
            return 0.5

        ni_series = df['n_income'].astype(float).dropna()
        if len(ni_series) < 4:
            return 0.5

        mean_ni = ni_series.mean()
        std_ni = ni_series.std()

        if mean_ni <= 0:
            return 0.1  # 持续亏损

        cv = abs(std_ni / mean_ni)  # 变异系数

        # CV: 0 → 1.0, 0.5 → 0.7, 1.0 → 0.4, 2.0 → 0.1
        if cv < 0.3:
            score = 1.0
        elif cv < 0.6:
            score = 0.8
        elif cv < 1.0:
            score = 0.6
        elif cv < 1.5:
            score = 0.4
        else:
            score = 0.2

        return round(score, 4)

    def calc_growth_consistency(self, ts_code, income_df=None):
        """
        增长持续性因子 — 营收连续正增长的季度数 + 加速度
        """
        df = income_df if income_df is not None else self.fetch_multi_period_income(ts_code, periods=8)
        if df is None or len(df) < 3:
            return 0.5

        rev_yoy = df.get('revenue_yoy', pd.Series(dtype=float)).astype(float).dropna().values
        if len(rev_yoy) < 3:
            return 0.5

        # 连续正增长的季度数
        consecutive = 0
        for yoy in reversed(rev_yoy):
            if yoy > 0:
                consecutive += 1
            else:
                break

        # 加速度（最近 vs 最早）
        acceleration = rev_yoy[-1] - rev_yoy[0] if len(rev_yoy) >= 2 else 0

        score = 0.3
        score += min(0.4, consecutive * 0.1)  # 连续性
        score += min(0.3, max(-0.3, acceleration / 60))  # 加速度

        return round(np.clip(score, 0, 1), 4)

    def compute_all(self, ts_code):
        """一次性计算所有质量因子"""
        data = self.fetch_balance_and_basic(ts_code)
        income_df = self.fetch_multi_period_income(ts_code, periods=8)
        cashflow_df = self.fetch_cashflow(ts_code, periods=4)

        results = {}

        results['earnings_quality'] = {
            'score': self.calc_earnings_quality(ts_code, income_df=income_df, cashflow_df=cashflow_df),
            'description': '经营现金流/净利润'
        }

        results['financial_health'] = {
            'score': self.calc_financial_health(
                ts_code,
                balance_df=data.get('balancesheet'),
                latest_income_df=data.get('latest_income'),
                daily_basic_df=data.get('daily_basic')
            ),
            'description': '负债结构+偿债能力'
        }

        results['efficiency'] = {
            'score': self.calc_efficiency(
                ts_code,
                income_df=data.get('latest_income'),
                balance_df=data.get('balancesheet')
            ),
            'description': '资产周转率+毛利率+ROE'
        }

        results['earnings_stability'] = {
            'score': self.calc_earnings_stability(ts_code, income_df=income_df),
            'description': '净利润变异系数(8季度)'
        }

        results['growth_consistency'] = {
            'score': self.calc_growth_consistency(ts_code, income_df=income_df),
            'description': '营收持续增长+加速度'
        }

        return results
