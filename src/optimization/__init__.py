#!/usr/bin/env python3
"""
因子权重优化 — 等权、IC加权、风险平价、岭回归
"""
import numpy as np
import pandas as pd


class WeightOptimizer:
    """
    因子权重优化器
    支持4种方法：equal / ic_weighted / risk_parity / ridge
    """

    @staticmethod
    def equal_weight(factor_names):
        """等权重法 — 所有因子平权"""
        w = 1.0 / len(factor_names)
        return {name: round(w, 4) for name in factor_names}

    @staticmethod
    def ic_weighted(factor_scores, returns, factor_names):
        """
        IC加权法 — 基于信息系数（因子值与未来收益的相关性）
        factor_scores: DataFrame, index=date, columns=factor_names
        returns: Series/array of forward returns, index=date
        """
        weights = {}
        valid_factors = []

        common_idx = factor_scores.index.intersection(returns.index)
        if len(common_idx) < 5:
            return WeightOptimizer.equal_weight(factor_names)

        for fname in factor_names:
            if fname not in factor_scores.columns:
                weights[fname] = 0
                continue

            f_vals = factor_scores.loc[common_idx, fname]
            r_vals = returns.loc[common_idx]

            # Spearman rank IC
            ic = f_vals.corr(r_vals, method='spearman')
            if np.isnan(ic):
                ic = 0

            weights[fname] = abs(ic)
            valid_factors.append((fname, abs(ic)))

        # 归一化
        total = sum(weights.values())
        if total > 0:
            weights = {k: round(v / total, 4) for k, v in weights.items()}
        else:
            weights = WeightOptimizer.equal_weight(factor_names)

        return weights

    @staticmethod
    def risk_parity(factor_returns, factor_names):
        """
        风险平价法 — 每个因子贡献等量风险
        factor_returns: DataFrame, index=date, columns=factor_names
        """
        if factor_returns.empty or len(factor_returns) < 10:
            return WeightOptimizer.equal_weight(factor_names)

        # 协方差矩阵
        cov = factor_returns.cov()

        # 简化为逆波动率加权
        vols = {}
        for fname in factor_names:
            if fname in factor_returns.columns:
                vol = factor_returns[fname].std()
                vols[fname] = 1.0 / vol if vol > 0 else 0
            else:
                vols[fname] = 0

        total = sum(vols.values())
        if total > 0:
            weights = {k: round(v / total, 4) for k, v in vols.items()}
        else:
            weights = WeightOptimizer.equal_weight(factor_names)

        return weights

    @staticmethod
    def ridge_regression(factor_scores, returns, factor_names, alpha=1.0):
        """
        岭回归优化 — L2正则化线性回归拟合权重
        factor_scores: DataFrame, columns=factor_names
        returns: Series of forward returns
        alpha: 正则化强度
        """
        from sklearn.linear_model import Ridge

        valid_names = [f for f in factor_names if f in factor_scores.columns]
        if len(valid_names) < 2:
            return WeightOptimizer.equal_weight(factor_names)

        # 对齐
        common_idx = factor_scores.index.intersection(returns.index)
        if len(common_idx) < 10:
            return WeightOptimizer.equal_weight(factor_names)

        X = factor_scores.loc[common_idx, valid_names].values
        y = returns.loc[common_idx].values

        # 标准化
        X_mean = X.mean(axis=0)
        X_std = X.std(axis=0)
        X_std[X_std == 0] = 1
        X_scaled = (X - X_mean) / X_std

        model = Ridge(alpha=alpha, fit_intercept=True)
        model.fit(X_scaled, y)

        # 提取系数作为权重（取绝对值然后归一化）
        coef = np.abs(model.coef_)
        total = coef.sum()
        if total > 0:
            w = coef / total
        else:
            w = np.ones(len(valid_names)) / len(valid_names)

        weights = {name: 0 for name in factor_names}
        for i, name in enumerate(valid_names):
            weights[name] = round(float(w[i]), 4)

        return weights

    def optimize(self, method, factor_scores, returns, factor_names, **kwargs):
        """
        统一接口
        method: 'equal' | 'ic_weighted' | 'risk_parity' | 'ridge'
        """
        if method == 'equal':
            return self.equal_weight(factor_names)
        elif method == 'ic_weighted':
            if returns is None or len(returns) == 0:
                return self.equal_weight(factor_names)
            return self.ic_weighted(factor_scores, returns, factor_names)
        elif method == 'risk_parity':
            if factor_scores is None or factor_scores.empty:
                return self.equal_weight(factor_names)
            return self.risk_parity(factor_scores, factor_names)
        elif method == 'ridge':
            if returns is None or len(returns) == 0:
                return self.equal_weight(factor_names)
            alpha = kwargs.get('alpha', 1.0)
            return self.ridge_regression(factor_scores, returns, factor_names, alpha)
        else:
            raise ValueError(f"Unknown method: {method}")


class CompositeScorer:
    """综合评分器 — 加权汇总多因子得分"""

    def __init__(self, weights):
        """
        weights: dict {factor_name: weight}
        """
        self.weights = weights

    def score(self, factor_values):
        """
        计算加权综合得分
        factor_values: dict {factor_name: score (0-1)}
        返回: composite_score (0-100)
        """
        total = 0
        weight_sum = 0

        for fname, fscore in factor_values.items():
            w = self.weights.get(fname, 0)
            if w > 0 and fscore is not None:
                total += w * fscore
                weight_sum += w

        if weight_sum == 0:
            return 50

        composite = (total / weight_sum) * 100
        return round(composite, 1)

    def score_with_breakdown(self, factor_values):
        """带分解的评分"""
        composite = self.score(factor_values)

        breakdown = {}
        for fname, fscore in factor_values.items():
            w = self.weights.get(fname, 0)
            contribution = w * fscore * 100 if fscore is not None else 0
            breakdown[fname] = {
                'score': fscore,
                'weight': w,
                'contribution': round(contribution, 2)
            }

        return {
            'composite_score': composite,
            'breakdown': breakdown,
        }
