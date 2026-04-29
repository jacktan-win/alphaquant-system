#!/usr/bin/env python3
"""
修复后的五关论证逻辑链
"""
def calculate_five_checks(factor_scores, composite_score, df=None):
    """五关论证逻辑链 (astock-analyst 核心算法)"""
    checks = {
        'score_check': {
            'name': '综合得分检查',
            'passed': composite_score >= 70,
            'score': composite_score / 100,
            'threshold': 0.7,
            'weight': 0.4
        },
        'momentum_check': {
            'name': '动量因子检查',
            'passed': factor_scores.get('relative_strength', 0.5) >= 0.7,
            'score': factor_scores.get('relative_strength', 0.5),
            'threshold': 0.7,
            'weight': 0.2
        },
        'money_flow_check': {
            'name': '资金流检查',
            'passed': factor_scores.get('money_flow', 0.5) >= 0.6,
            'score': factor_scores.get('money_flow', 0.5),
            'threshold': 0.6,
            'weight': 0.15
        },
        'quality_check': {
            'name': '质量因子检查',
            'passed': factor_scores.get('earnings_quality', 0.5) >= 0.7,
            'score': factor_scores.get('earnings_quality', 0.5),
            'threshold': 0.7,
            'weight': 0.15
        },
        'volume_check': {
            'name': '量能检查',
            'passed': 0,
            'score': 0.5,
            'threshold': 0.8,
            'weight': 0.1
        }
    }
    
    # 如果有K线数据，更新量能检查
    if df is not None and not df.empty:
        vol_anomalies = detect_volume_anomaly(df)
        buy_anomalies = [a for a in vol_anomalies if a['signal'] == 'buy' and a['strength'] >= 3]
        checks['volume_check']['passed'] = len(buy_anomalies) > 0
        checks['volume_check']['score'] = 1.0 if len(buy_anomalies) > 0 else 0.3
    
    # 计算综合通过率
    total_weight = sum(c['weight'] for c in checks.values())
    weighted_score = sum(
        c['score'] * c['weight'] for c in checks.values()
    ) / total_weight
    
    return {
        'checks': checks,
        'weighted_score': weighted_score,
        'passed_count': sum(1 for c in checks.values() if c['passed']),
        'total_checks': len(checks)
    }