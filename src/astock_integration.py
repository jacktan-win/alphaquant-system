#!/usr/bin/env python3
"""
AlphaQuant 智投系统 - astock-analyst 核心功能集成模块
移植内容:
1. 五关论证逻辑链
2. 严格止损铁律
3. 量价异常识别
4. K线形态分析
5. ATR动态止损
"""
import pandas as pd
import numpy as np
from datetime import datetime


def detect_volume_anomaly(df):
    """检测成交量异常 (astock-analyst 算法)"""
    if df.empty or len(df) < 25:
        return []
    anomalies = []
    vol = df['vol'].astype(float)
    close = df['close'].astype(float)
    
    vol_ma20 = vol.rolling(20).mean()
    vol_ma5 = vol.rolling(5).mean()
    latest_vol = float(vol.iloc[-1])
    
    # 确保数值是可序列化的基本类型
    try:
        vol_ma20_last = float(vol_ma20.iloc[-1]) if not pd.isna(vol_ma20.iloc[-1]) else 0
    except:
        vol_ma20_last = 0
    
    if vol_ma20_last > 0:
        vol_ratio_20 = latest_vol / vol_ma20_last
        
        try:
            vol_ma5_last = float(vol_ma5.iloc[-1]) if not pd.isna(vol_ma5.iloc[-1]) else 1
        except:
            vol_ma5_last = 1
            
        vol_ratio_5 = latest_vol / vol_ma5_last if vol_ma5_last > 0 else 1
        
        # 计算涨跌幅
        if len(close) >= 2:
            try:
                pct_chg = (close.iloc[-1] - close.iloc[-2]) / close.iloc[-2] * 100
                pct_chg = float(pct_chg)
            except:
                pct_chg = 0
            
            # 放量突破 (量>均量1.5倍且涨幅>1%)
            if vol_ratio_20 > 1.5 and pct_chg > 1:
                anomalies.append({
                    'type': 'volume_surge_up',
                    'desc': f'放量上涨(量比{vol_ratio_20:.1f}倍,涨幅{pct_chg:.1f}%)',
                    'signal': 'buy',
                    'strength': 3
                })
            
            # 放量下跌 (量>均量1.5倍且跌幅>1%)
            if vol_ratio_20 > 1.5 and pct_chg < -1:
                anomalies.append({
                    'type': 'volume_surge_down',
                    'desc': f'放量下跌(量比{vol_ratio_20:.1f}倍,跌幅{pct_chg:.1f}%)',
                    'signal': 'sell',
                    'strength': 3
                })
            
            # 缩量回调 (量<均量0.6倍且跌幅<2%) — 健康回踩
            if vol_ratio_20 < 0.6 and -2 < pct_chg < 0:
                anomalies.append({
                    'type': 'volume_shrink_pullback',
                    'desc': f'缩量回调(量比{vol_ratio_20:.1f}倍),健康回踩特征',
                    'signal': 'buy',
                    'strength': 2
                })
            
            # 天量见顶 (量>均量3倍且涨幅>3%后回调)
            if len(close) >= 3:
                try:
                    pct_chg_prev = (close.iloc[-2] - close.iloc[-3]) / close.iloc[-3] * 100
                    pct_chg_prev = float(pct_chg_prev)
                except:
                    pct_chg_prev = 0
                if vol_ratio_20 > 3 and pct_chg < 0 and pct_chg_prev > 2:
                    anomalies.append({
                        'type': 'volume_blowoff',
                        'desc': f'前日天量后回落,可能见顶信号',
                        'signal': 'sell',
                        'strength': 4
                    })
    
    return anomalies


def detect_candlestick_patterns(df):
    """识别常见K线形态 (astock-analyst 算法)"""
    if df.empty or len(df) < 3:
        return []
    patterns = []
    
    open_p = df['open'].astype(float)
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    close = df['close'].astype(float)
    
    # 取最近3根K线
    o, h, l, c = open_p.iloc[-3:], high.iloc[-3:], low.iloc[-3:], close.iloc[-3:]
    
    # 当前K线
    body = abs(c.iloc[-1] - o.iloc[-1])
    upper_shadow = h.iloc[-1] - max(o.iloc[-1], c.iloc[-1])
    lower_shadow = min(o.iloc[-1], c.iloc[-1]) - l.iloc[-1]
    total_range = h.iloc[-1] - l.iloc[-1]
    
    if total_range == 0:
        return patterns
    
    # 锤子线 (下影线长为实体的2倍以上，上影线很短)
    if (lower_shadow > body * 2 and upper_shadow < body * 0.3
            and body > 0 and lower_shadow > total_range * 0.4):
        is_bullish = c.iloc[-1] > o.iloc[-1]
        patterns.append({
            'pattern': 'hammer' if is_bullish else 'inverted_hammer',
            'desc': '锤子线' if is_bullish else '倒锤子线',
            'signal': 'buy',
            'strength': 3
        })
    
    # 射击之星 (上影线长为实体的2倍以上，下影线很短)
    if (upper_shadow > body * 2 and lower_shadow < body * 0.3
            and body > 0 and upper_shadow > total_range * 0.4):
        is_bearish = c.iloc[-1] < o.iloc[-1]
        if is_bearish:
            patterns.append({
                'pattern': 'shooting_star',
                'desc': '射击之星',
                'signal': 'sell',
                'strength': 3
            })
    
    # 十字星 (实体极小)
    if body < total_range * 0.1 and total_range > 0:
        patterns.append({
            'pattern': 'doji',
            'desc': '十字星',
            'signal': 'neutral',
            'strength': 2
        })
    
    # 吞没形态
    if len(c) >= 2:
        prev_body = abs(c.iloc[-2] - o.iloc[-2])
        prev_is_red = c.iloc[-2] > o.iloc[-2]
        curr_is_red = c.iloc[-1] > o.iloc[-1]
        
        if (not prev_is_red and curr_is_red
                and c.iloc[-1] > o.iloc[-2] and o.iloc[-1] < c.iloc[-2]
                and body > prev_body * 0.8):
            patterns.append({
                'pattern': 'bullish_engulfing',
                'desc': '看涨吞没',
                'signal': 'buy',
                'strength': 4
            })
        elif (prev_is_red and not curr_is_red
              and o.iloc[-1] > c.iloc[-2] and c.iloc[-1] < o.iloc[-2]
              and body > prev_body * 0.8):
            patterns.append({
                'pattern': 'bearish_engulfing',
                'desc': '看跌吞没',
                'signal': 'sell',
                'strength': 4
            })
    
    return patterns


def calc_atr(df, period=14):
    """计算平均真实波幅 ATR (astock-analyst 算法)"""
    if df.empty or len(df) < period + 1:
        return None
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    close = df['close'].astype(float)
    prev_close = close.shift(1)
    
    tr = pd.concat([high - low,
                    (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean().iloc[-1]
    return round(float(atr), 4)


def calc_support_resistance(df, lookback=60):
    """计算支撑位和阻力位 (astock-analyst 算法)"""
    if df.empty or len(df) < 20:
        return None, None
    
    close = df['close'].astype(float).iloc[-lookback:]
    high = df['high'].astype(float).iloc[-lookback:]
    low = df['low'].astype(float).iloc[-lookback:]
    latest = float(df['close'].iloc[-1])
    
    # 前低前高
    recent_high = float(high.iloc[-20:].max())
    recent_low = float(low.iloc[-20:].min())
    
    # MA支撑
    ma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else None
    ma60 = float(close.rolling(60).mean().iloc[-1]) if len(close) >= 60 else None
    
    # 构建支撑位列表
    supports = [recent_low]
    if ma20 and ma20 < latest * 1.1:
        supports.append(ma20)
    if ma60 and ma60 < latest:
        supports.append(ma60)
    supports = sorted(set(round(s, 2) for s in supports))
    
    # 阻力位
    resistances = [recent_high]
    if ma20 and ma20 > latest:
        resistances.append(ma20)
    if ma60 and ma60 > latest:
        resistances.append(ma60)
    resistances = sorted(set(round(r, 2) for r in resistances))
    
    return supports, resistances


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
            'passed': False,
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


def calculate_short_term_levels(df, entry_price=None):
    """计算短线买卖价位 (支撑位/阻力位/关键价位分析)"""
    if df.empty or len(df) < 20:
        return None
    
    close = df['close'].astype(float)
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    
    # 近期价格范围
    recent_high = float(high.iloc[-20:].max())
    recent_low = float(low.iloc[-20:].min())
    current_price = float(close.iloc[-1]) if entry_price is None else entry_price
    
    # 计算支撑位 (前低 + 均线支撑)
    support_levels = []
    support_levels.append(round(recent_low * 0.99, 2))  # 前低支撑
    
    # 均线支撑
    for period in [20, 60, 120]:
        if len(close) >= period:
            ma = float(close.rolling(period).mean().iloc[-1])
            support_levels.append(round(ma, 2))
    
    # 计算阻力位 (前高 + 均线阻力)
    resistance_levels = []
    resistance_levels.append(round(recent_high * 1.01, 2))  # 前高阻力
    
    # 均线阻力
    for period in [20, 60, 120]:
        if len(close) >= period:
            ma = float(close.rolling(period).mean().iloc[-1])
            if ma > current_price:
                resistance_levels.append(round(ma, 2))
    
    # 斐波那契回撤位 (近期高低点)
    fib_levels = []
    if recent_high > recent_low:
        diff = recent_high - recent_low
        fib_levels.append({
            'level': round(current_price - diff * 0.382, 2),
            'type': 'fib_retrace_382',
            'name': '斐波那契38.2%回撤'
        })
        fib_levels.append({
            'level': round(current_price - diff * 0.618, 2),
            'type': 'fib_retrace_618',
            'name': '斐波那契61.8%回撤'
        })
    
    # 短线最佳买卖点
    best_buy = None
    best_sell = None
    
    # 寻找最接近当前价格的支撑位作为买入参考
    support_levels = sorted(list(set(support_levels)))
    for support in support_levels:
        if support < current_price * 1.02 and support > current_price * 0.9:
            best_buy = support
            break
    
    # 寻找最接近当前价格的阻力位作为卖出参考
    resistance_levels = sorted(list(set(resistance_levels)))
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