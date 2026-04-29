    
    return {
        'support_levels': list(set(support_levels)),
        'resistance_levels': list(set(resistance_levels)),
        'fib_levels': fib_levels,
        'best_buy_entry': best_buy,
        'best_sell_target': best_sell,
        'recent_high': recent_high,
        'recent_low': recent_low
    }


def determine_trading_action(report, df=None):
    """确定交易行动 (astock-analyst 决策逻辑)"""
    cs = report['composite_score']
    factor_scores = report['factor_scores']
    
    # 五关论证
    five_checks = calculate_five_checks(factor_scores, cs, df)
    weighted_score = five_checks['weighted_score']
    
    # 量价和K线形态分析
    volume_anomalies = []
    candlestick_patterns = []
    atr = None
    supports = None
    resistances = None
    short_term_levels = None
    
    if df is not None and not df.empty:
        volume_anomalies = detect_volume_anomaly(df)
        candlestick_patterns = detect_candlestick_patterns(df)
        atr = calc_atr(df)
        supports, resistances = calc_support_resistance(df)
        short_term_levels = calculate_short_term_levels(df)
    
    # 计算信号得分 (彻底修复版)
    signal_score = weighted_score * 2  # 转换为0-2分制
    
    # 加入量价信号 (优化版 - 合理权重)
    for anomaly in volume_anomalies:
        if anomaly['signal'] == 'buy':
            signal_score += anomaly['strength'] * 0.3
        elif anomaly['signal'] == 'sell':
            signal_score -= anomaly['strength'] * 0.3
    
    # 加入K线信号 (优化版 - 合理权重)
    for pattern in candlestick_patterns:
        if pattern['signal'] == 'buy':
            signal_score += pattern['strength'] * 0.2
        elif pattern['signal'] == 'sell':
            signal_score -= pattern['strength'] * 0.2
    
    # 加入质量因子惩罚机制
    earnings_quality = factor_scores.get('earnings_quality', 0.5)
    financial_health = factor_scores.get('financial_health', 0.5)
    if earnings_quality < 0.3:
        signal_score -= 0.8
    if financial_health < 0.3:
        signal_score -= 0.6
    
    # 加入动量因子惩罚机制
    relative_strength = factor_scores.get('relative_strength', 0.5)
    if relative_strength == 0.0:
        signal_score -= 1.0
    
    # 信号得分范围限制
    signal_score = max(-20, min(20, signal_score))
    
    # 确定行动 (最终优化版 - 合理阈值)
    if signal_score >= 5:
        action = "强烈买入"
        confidence = "高"
    elif signal_score >= 2:
        action = "买入"
        confidence = "中"
    elif signal_score >= 0:
        action = "谨慎买入"
        confidence = "中低"
    elif signal_score <= -5:
        action = "强烈卖出"
        confidence = "高"
    elif signal_score <= -2:
        action = "卖出"
        confidence = "中"
    elif signal_score <= 0:
        action = "减持/观望"
        confidence = "中低"
    else:
        action = "观望"
        confidence = "低"
    
    # 计算ATR动态止损
    entry_price = report.get('stock_info', {}).get('last_price', None)
    stop_loss = None
    target_price = None
    
    if entry_price and atr:
        # ATR动态止损
        stop_loss = round(entry_price - 2 * atr, 2)
        target_price = round(entry_price + 3 * atr, 2)
    elif entry_price:
        # 固定比例止损 (astock-analyst 8%止损铁律)
        stop_loss = round(entry_price * 0.92, 2)
        target_price = round(entry_price * 1.15, 2)
    
    # 整合结果
    result = {
        'action': action,
        'confidence': confidence,
        'signal_score': round(signal_score, 2),
        'five_checks': five_checks,
        'volume_anomalies': volume_anomalies,
        'candlestick_patterns': candlestick_patterns,
        'entry_price': entry_price,
        'stop_loss': stop_loss,
        'target_price': target_price,
        'atr': atr,
        'supports': supports,
        'resistances': resistances,
        'analysis_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    if short_term_levels:
        result.update(short_term_levels)
    
    return result