#!/usr/bin/env python3
"""
多因子分析管线 — 整合所有因子 + 权重优化 + 评分 + 回测
用法: python3 pipeline.py --code 600160 [--optimize ic_weighted]
"""
import sys, os, argparse, json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# 添加路径
_SRC = os.path.dirname(os.path.abspath(__file__))
_BASE = os.path.dirname(_SRC)
_ASTOCK_DIR = os.path.join(_BASE, '..', 'skills', 'astock-analyst', 'scripts')
sys.path.insert(0, _ASTOCK_DIR)
sys.path.insert(0, _SRC)
sys.path.insert(0, _BASE)

# 导入外部集成模块
from astock_integration import determine_trading_action
from mx_integration import enrich_stock_report, format_mx_info

from factors.market_factors import MarketFactorCalculator
from factors.sentiment_factors import SentimentFactorCalculator
from factors.quality_factors import QualityFactorCalculator
from optimization import WeightOptimizer, CompositeScorer
from backtest import BacktestEngine

# 复用 astock-analyst 基础设施
from lib.common import load_config, init_tushare, parse_code


ALL_FACTORS = [
    # 市场因子
    'beta', 'size', 'liquidity', 'relative_strength',
    # 情绪因子
    'money_flow', 'volume_price_div', 'turnover_anomaly', 'limit_strength',
    # 质量因子
    'earnings_quality', 'financial_health', 'efficiency',
    'earnings_stability', 'growth_consistency',
]

FACTOR_CATEGORIES = {
    '市场因子': ['beta', 'size', 'liquidity', 'relative_strength'],
    '情绪因子': ['money_flow', 'volume_price_div', 'turnover_anomaly', 'limit_strength'],
    '质量因子': ['earnings_quality', 'financial_health', 'efficiency',
                'earnings_stability', 'growth_consistency'],
}


def init_pro_api(config=None):
    if config is None:
        config = load_config()
    return init_tushare(config)


def fetch_stock_data(pro, code, market, days=120):
    """拉取完整的股票数据"""
    ts_code = f"{code}.{market}"

    result = {'ts_code': ts_code}

    # 日线数据
    try:
        df = pro.daily(ts_code=ts_code, limit=days)
        if not df.empty:
            df = df.sort_values('trade_date')
            result['daily_df'] = df
            result['close_prices'] = df['close'].astype(float).values
            result['daily_returns'] = df['pct_chg'].astype(float).values.tolist()
    except Exception:
        result['daily_df'] = None

    # 估值+换手率
    try:
        df_basic = pro.daily_basic(ts_code=ts_code, limit=days,
                                    fields='trade_date,total_mv,turnover_rate,pe_ttm,pb')
        if not df_basic.empty:
            df_basic = df_basic.sort_values('trade_date')
            latest = df_basic.iloc[-1]
            result['total_mv_billion'] = round(float(latest['total_mv']) / 1e4, 2) if pd.notna(latest['total_mv']) else None
            result['turnover_rate'] = float(latest['turnover_rate']) if pd.notna(latest.get('turnover_rate')) else None
            # turnover series for anomaly: align by trade_date instead of positional assignment
            if 'turnover_rate' in df_basic.columns and result.get('daily_df') is not None:
                daily_df = result['daily_df'].copy()
                if 'trade_date' in daily_df.columns:
                    daily_df = daily_df.merge(
                        df_basic[['trade_date', 'turnover_rate']],
                        on='trade_date', how='left', suffixes=('', '_basic')
                    )
                    daily_df['turnover_rate'] = daily_df['turnover_rate'].combine_first(daily_df.get('turnover_rate_basic'))
                    daily_df.drop(columns=[col for col in ['turnover_rate_basic'] if col in daily_df.columns], inplace=True)
                    result['daily_df'] = daily_df
    except Exception as e:
        result['daily_basic_error'] = str(e)

    # 行业信息
    try:
        df_info = pro.stock_basic(ts_code=ts_code, fields='ts_code,industry')
        if not df_info.empty:
            result['industry'] = str(df_info.iloc[0].get('industry', ''))
    except Exception:
        result['industry'] = ''

    return result


def compute_all_factors(pro, stock_data):
    """计算所有三类因子"""
    ts_code = stock_data['ts_code']
    daily_df = stock_data.get('daily_df')
    all_scores = {}

    # ── 市场因子 ──
    market_calc = MarketFactorCalculator(pro)
    market_input = {
        'daily_returns': stock_data.get('daily_returns', []),
        'total_mv_billion': stock_data.get('total_mv_billion'),
        'turnover_rate': stock_data.get('turnover_rate'),
        'close_prices': stock_data.get('close_prices', []),
        'sector_close': None,
    }
    # 尝试获取行业指数
    if stock_data.get('industry'):
        market_input['sector_close'] = market_calc.fetch_sector_index(
            stock_data['industry'])
    market_results = market_calc.compute_all(market_input)
    for fname, fdata in market_results.items():
        all_scores[fname] = fdata.get('score', 0.5)

    # ── 情绪因子 ──
    sentiment_calc = SentimentFactorCalculator(pro)
    sentiment_results = sentiment_calc.compute_all(
        ts_code, daily_df, stock_data.get('turnover_rate'))
    for fname, fdata in sentiment_results.items():
        if isinstance(fdata, dict) and 'net_mf_ratio' in fdata:
            all_scores['money_flow'] = fdata['net_mf_ratio']
        elif isinstance(fdata, dict) and 'score' in fdata:
            all_scores[fname] = fdata['score']

    # ── 质量因子 ──
    quality_calc = QualityFactorCalculator(pro)
    quality_results = quality_calc.compute_all(ts_code)
    for fname, fdata in quality_results.items():
        all_scores[fname] = fdata.get('score', 0.5)

    return all_scores


def build_historical_factors(pro, code, market, dates):
    """构建历史因子数据（用于回测和IC计算）"""
    ts_code = f"{code}.{market}"
    if not dates:
        return pd.DataFrame()

    dates = pd.to_datetime(dates)
    start_date = (dates.min() - pd.Timedelta(days=240)).strftime('%Y%m%d')
    end_date = dates.max().strftime('%Y%m%d')

    try:
        df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
    except Exception:
        return pd.DataFrame()

    if df is None or df.empty:
        return pd.DataFrame()

    df = df.sort_values('trade_date')
    df['trade_date'] = pd.to_datetime(df['trade_date'])
    df.set_index('trade_date', inplace=True)
    df['returns'] = df['pct_chg'].astype(float) / 100

    market_calc = MarketFactorCalculator(pro)
    sentiment_calc = SentimentFactorCalculator(pro)
    quality_calc = QualityFactorCalculator(pro)

    try:
        quality_scores = {k: v.get('score', 0.5) for k, v in quality_calc.compute_all(ts_code).items()}
    except Exception:
        quality_scores = {name: 0.5 for name in ALL_FACTORS if name in ['earnings_quality', 'financial_health', 'efficiency', 'earnings_stability', 'growth_consistency']}

    try:
        df_info = pro.stock_basic(ts_code=ts_code, fields='industry')
        industry = df_info.iloc[0].get('industry', '') if (df_info is not None and not df_info.empty) else None
    except Exception:
        industry = None

    if industry:
        sector_close = market_calc.fetch_sector_index(industry)
    else:
        sector_close = None

    historical = []
    for date in dates:
        if date not in df.index:
            continue

        idx = df.index.get_loc(date)
        window = df.iloc[max(0, idx - 119):idx + 1]
        if len(window) < 5:
            continue

        market_input = {
            'daily_returns': window['pct_chg'].astype(float).values.tolist(),
            'total_mv_billion': float(window['total_mv'].iloc[-1]) / 1e4 if 'total_mv' in window.columns and pd.notna(window['total_mv'].iloc[-1]) else None,
            'turnover_rate': float(window['turnover_rate'].iloc[-1]) if 'turnover_rate' in window.columns and pd.notna(window['turnover_rate'].iloc[-1]) else None,
            'close_prices': window['close'].astype(float).values.tolist(),
            'sector_close': sector_close,
        }
        market_results = market_calc.compute_all(market_input)

        sentiment_scores = {
            'money_flow': 0.5,
            'volume_price_div': sentiment_calc.calc_volume_price_divergence(window['close'].astype(float).values, window['vol'].astype(float).values) if 'vol' in window.columns else 0.5,
            'turnover_anomaly': sentiment_calc.calc_turnover_anomaly(window['turnover_rate'].astype(float).values) if 'turnover_rate' in window.columns else 0.5,
            'limit_strength': 0.5,
        }

        record = {
            'date': date,
        }
        for fname, fdata in market_results.items():
            record[fname] = fdata.get('score', 0.5)
        record.update(sentiment_scores)
        record.update(quality_scores)
        historical.append(record)

    if not historical:
        return pd.DataFrame()

    factor_df = pd.DataFrame(historical).set_index('date').sort_index()
    return factor_df


def run_pipeline(code_or_list, optimize_method='equal', pro=None):
    """
    运行多因子分析管线
    code_or_list: str或list [股票代码]
    pro: tushare pro 客户端，可选
    """
    if pro is None:
        pro = init_pro_api()

    if isinstance(code_or_list, list):
        return run_batch_pipeline(code_or_list, optimize_method, pro=pro)
    return run_single_pipeline(code_or_list, optimize_method, pro=pro)


def run_single_pipeline(code, optimize_method='equal', pro=None):
    """单股票分析"""
    """完整管线"""
    if pro is None:
        pro = init_pro_api()
    c, mkt = parse_code(code)
    ts_code = f"{c}.{mkt}"

    # 1. 拉取数据
    stock_data = fetch_stock_data(pro, c, mkt, days=120)

    # 2. 计算因子
    factor_scores = compute_all_factors(pro, stock_data)

    # 3. 权重优化
    optimizer = WeightOptimizer()
    # 对于无历史数据的情况，先使用等权
    weights = optimizer.optimize(
        optimize_method,
        factor_scores=pd.DataFrame([factor_scores]),
        returns=pd.Series(dtype=float),
        factor_names=list(factor_scores.keys()),
    )

    # 4. 综合评分
    scorer = CompositeScorer(weights)
    score_result = scorer.score_with_breakdown(factor_scores)

    # 5. 分类汇总
    category_summary = {}
    for cat_name, cat_factors in FACTOR_CATEGORIES.items():
        cat_vals = {f: factor_scores.get(f, 0.5) for f in cat_factors}
        cat_score = scorer.score(cat_vals)
        category_summary[cat_name] = {
            'score': cat_score,
            'factors': cat_vals,
        }

    # 6. 评级
    cs = score_result['composite_score']
    if cs >= 75:
        grade, suggestion = 'A 强烈推荐', '多维度共振向上，可积极配置'
    elif cs >= 60:
        grade, suggestion = 'B 偏多', '多数因子向好，适合跟踪关注'
    elif cs >= 45:
        grade, suggestion = 'C 中性', '信号分歧，等待方向确认'
    elif cs >= 35:
        grade, suggestion = 'D 偏空', '多数因子偏弱，建议观望或减仓'
    else:
        grade, suggestion = 'E 回避', '多维度全面走弱，建议回避'

    # 7. 买卖点分析
    rs_score = factor_scores.get('relative_strength', 0.5)
    mf_score = factor_scores.get('money_flow', 0.5)
    
    buy_signal = False
    sell_signal = False
    buy_reason = []
    sell_reason = []
    
    # 买入信号条件
    if cs >= 70 and rs_score >= 0.7 and mf_score >= 0.6:
        buy_signal = True
        buy_reason.append("综合得分优秀(≥70)")
        buy_reason.append(f"相对强度较强({rs_score:.2f}≥0.7)")
        buy_reason.append(f"资金流入明显({mf_score:.2f}≥0.6)")
    elif cs >= 60 and rs_score >= 0.6 and mf_score >= 0.5:
        buy_signal = "谨慎买入"
        buy_reason.append("综合得分良好(≥60)")
        buy_reason.append(f"相对强度适中({rs_score:.2f}≥0.6)")
        buy_reason.append(f"资金流中性偏多({mf_score:.2f}≥0.5)")
    
    # 卖出信号条件
    if cs <= 30 and rs_score <= 0.3 and mf_score <= 0.4:
        sell_signal = True
        sell_reason.append("综合得分较差(≤30)")
        sell_reason.append(f"相对强度较弱({rs_score:.2f}≤0.3)")
        sell_reason.append(f"资金流出明显({mf_score:.2f}≤0.4)")
    elif cs <= 40 and rs_score <= 0.4 and mf_score <= 0.5:
        sell_signal = "谨慎卖出"
        sell_reason.append("综合得分不佳(≤40)")
        sell_reason.append(f"相对强度偏弱({rs_score:.2f}≤0.4)")
        sell_reason.append(f"资金流中性偏空({mf_score:.2f}≤0.5)")
    
    # 8. 风控建议
    risk_control = {
        'stop_loss': {
            'ratio': 0.08,  # 默认8%止损
            'suggestion': '设置8%止损位，跌破坚决离场'
        },
        'take_profit': {
            'ratio': 0.15,  # 默认15%止盈
            'suggestion': '达到15%盈利可考虑部分止盈'
        },
        'position': {
            'max_ratio': 0.2,  # 单票最大仓位20%
            'suggestion': '单票仓位不超过总资金20%'
        }
    }
    
    # 8. 集成astock-analyst决策逻辑
    # 获取K线数据用于形态分析
    trading_action = None
    if stock_data.get('daily_df') is not None:
        # 添加最新价格到stock_info
        last_price = float(stock_data['daily_df']['close'].iloc[-1]) if not stock_data['daily_df'].empty else None
        stock_info = {
            'industry': stock_data.get('industry', '—'),
            'total_mv_billion': stock_data.get('total_mv_billion'),
            'turnover_rate': stock_data.get('turnover_rate'),
            'last_price': last_price
        }
        
        # 调用astock决策逻辑
        trading_action = determine_trading_action({
            'composite_score': cs,
            'factor_scores': factor_scores
        }, stock_data['daily_df'])
    else:
        stock_info = {
            'industry': stock_data.get('industry', '—'),
            'total_mv_billion': stock_data.get('total_mv_billion'),
            'turnover_rate': stock_data.get('turnover_rate'),
        }
    
    # 构建报告
    report = {
        'code': ts_code,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'optimize_method': optimize_method,
        'weights': weights,
        'factor_scores': factor_scores,
        'composite_score': cs,
        'grade': grade,
        'suggestion': suggestion,
        'buy_signal': buy_signal,
        'sell_signal': sell_signal,
        'buy_reason': buy_reason if buy_signal else [],
        'sell_reason': sell_reason if sell_signal else [],
        'risk_control': risk_control,
        'category_summary': category_summary,
        'score_breakdown': score_result['breakdown'],
        'stock_info': stock_info,
        'astock_analysis': trading_action,
    }
    
    # 使用MX数据增强报告
    stock_name = stock_data.get('industry', '')  # 如果有股票名称可以替换这里
    report = enrich_stock_report(c, stock_name, report)

    return report


def print_report(report_or_df):
    """打印报告"""
    if isinstance(report_or_df, pd.DataFrame):
        return print_batch_report(report_or_df)
    return print_single_report(report_or_df)


def print_single_report(report):
    """打印单股票报告"""
    print("=" * 65)
    print(f"📊 AlphaQuant 智投系统 — 多因子综合分析报告")
    print(f"   股票代码: {report['code']}")
    print("=" * 65)
    print(f"生成时间: {report['generated_at']}")
    print(f"行业: {report['stock_info']['industry']}")
    print(f"总市值: {report['stock_info']['total_mv_billion']}亿")
    print(f"权重方法: {report['optimize_method']}")
    print()

    # 因子得分（分类展示）
    for cat_name, cat_data in report['category_summary'].items():
        print(f"📌 {cat_name} — 分类得分: {cat_data['score']:.1f}/100")
        for fname, fscore in cat_data['factors'].items():
            bar = '█' * int(fscore * 20) + '░' * (20 - int(fscore * 20))
            print(f"  {fname:<22s} {fscore:.3f}  {bar}")
        print()

    # 权重
    print("⚖️ 因子权重:")
    sorted_w = sorted(report['weights'].items(), key=lambda x: x[1], reverse=True)
    for fname, w in sorted_w[:8]:
        print(f"  {fname:<22s} {w:.4f}")
    print()

    # 综合
    print("=" * 65)
    print(f"🎯 综合得分: {report['composite_score']:.1f}/100")
    print(f"🏅 综合评级: {report['grade']}")
    print(f"💡 操作建议: {report['suggestion']}")
    print()
    
    # 买卖点信号
    print("📈 买卖点信号:")
    if report['buy_signal']:
        if report['buy_signal'] is True:
            print("  🟢 买入信号: 强烈建议买入")
        else:
            print("  🟡 买入信号: 谨慎买入")
        for reason in report['buy_reason']:
            print(f"     • {reason}")
    
    if report['sell_signal']:
        if report['sell_signal'] is True:
            print("  🔴 卖出信号: 强烈建议卖出")
        else:
            print("  🟠 卖出信号: 谨慎卖出")
        for reason in report['sell_reason']:
            print(f"     • {reason}")
    
    if not report['buy_signal'] and not report['sell_signal']:
        print("  ⚪ 观望信号: 暂无明确买卖信号，建议观望")
    print()
    
    # 风控建议
    print("🛡️ 风控建议:")
    print(f"  止损: {report['risk_control']['stop_loss']['ratio']*100:.0f}% - {report['risk_control']['stop_loss']['suggestion']}")
    print(f"  止盈: {report['risk_control']['take_profit']['ratio']*100:.0f}% - {report['risk_control']['take_profit']['suggestion']}")
    print(f"  仓位: 单票不超过{report['risk_control']['position']['max_ratio']*100:.0f}% - {report['risk_control']['position']['suggestion']}")
    
    # astock-analyst 专业分析
    if report.get('astock_analysis'):
        astock = report['astock_analysis']
        print()
        print("=" * 65)
        print("🔍 astock专业分析:")
        print(f"  🎯 行动建议: {astock['action']} (置信度: {astock['confidence']})")
        print(f"  📊 信号得分: {astock['signal_score']:.2f}")
        
        # 五关论证结果
        checks = astock['five_checks']
        print(f"  ✅ 五关论证: {checks['passed_count']}/{checks['total_checks']}项通过")
        print("    检查详情:")
        for name, check in checks['checks'].items():
            status = "✅ 通过" if check['passed'] else "❌ 未通过"
            print(f"      • {check['name']}: {status} (得分:{check['score']:.2f})")
        
        # 量价和K线信号
        if astock['volume_anomalies']:
            print()
            print("  📈 量价信号:")
            for anomaly in astock['volume_anomalies']:
                print(f"    • {anomaly['desc']} [{anomaly['signal']}]")
        
        if astock['candlestick_patterns']:
            print()
            print("  🕯️ K线形态:")
            for pattern in astock['candlestick_patterns']:
                print(f"    • {pattern['desc']} [{pattern['signal']}]")
        
        # 入场止损目标位
        if astock['entry_price']:
            print()
            print("  🎯 交易参考:")
            print(f"    入场价: {astock['entry_price']:.2f}")
            if astock['stop_loss']:
                print(f"    止损位: {astock['stop_loss']:.2f} (ATR动态止损)")
            if astock['target_price']:
                print(f"    目标位: {astock['target_price']:.2f}")
        
        # 短线买卖价位分析
        if 'best_buy_entry' in astock and astock['best_buy_entry']:
            print()
            print("  🎯 短线买卖价位:")
            print(f"    最佳买入位: {astock['best_buy_entry']:.2f}")
            if astock.get('best_sell_target'):
                print(f"    最佳卖出位: {astock['best_sell_target']:.2f}")
                
        # 支撑阻力位分析
        if 'support_levels' in astock and astock['support_levels']:
            print()
            print("  🛡️ 关键支撑位:")
            for i, support in enumerate(astock['support_levels'][:3]):
                print(f"    {i+1}. {support:.2f}")
                
        if 'resistance_levels' in astock and astock['resistance_levels']:
            print()
            print("  🚀 关键阻力位:")
            for i, resistance in enumerate(astock['resistance_levels'][:3]):
                print(f"    {i+1}. {resistance:.2f}")
        
        # 斐波那契回撤位
        if 'fib_levels' in astock and astock['fib_levels']:
            print()
            print("  📏 斐波那契回撤位:")
            for fib in astock['fib_levels']:
                print(f"    {fib['name']}: {fib['level']:.2f}")
    
    # 显示MX东方财富数据
    mx_text = format_mx_info(report)
    if mx_text:
        print(mx_text)
    
    print("=" * 65)

    # 得分分解
    print("\n📊 得分分解 Top 5:")
    breakdown = sorted(
        report['score_breakdown'].items(),
        key=lambda x: x[1]['contribution'], reverse=True
    )
    for fname, bd in breakdown[:5]:
        print(f"  {fname:<22s} 得分{bd['score']:.3f} × 权重{bd['weight']:.4f} = 贡献{bd['contribution']:.1f}")

    return report


def run_batch_pipeline(stock_list, optimize_method='equal', pro=None):
    """批量分析股票池"""
    if pro is None:
        pro = init_pro_api()
    results = []
    
    for code in stock_list:
        try:
            report = run_single_pipeline(code, optimize_method, pro=pro)
            results.append({
                'code': report['code'],
                'industry': report['stock_info']['industry'],
                'composite_score': report['composite_score'],
                'grade': report['grade'],
                'total_mv': report['stock_info']['total_mv_billion'],
                'suggestion': report['suggestion'],
                'buy_signal': report.get('buy_signal', False),
                'sell_signal': report.get('sell_signal', False),
            })
            print(f"✓ 完成 {code} 分析")
        except Exception as e:
            print(f"✗ 分析 {code} 失败: {e}")
            continue
    
    df = pd.DataFrame(results)
    if not df.empty:
        df = df.sort_values('composite_score', ascending=False)
        df['rank'] = df['composite_score'].rank(ascending=False, method='first')
    return df


def print_batch_report(df):
    """打印批量分析报告"""
    print("=" * 80)
    print(f"📊 AlphaQuant 智投系统 — 股票池多因子综合评级报告")
    print("=" * 80)
    print(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"股票数量: {len(df)}")
    print()
    
    # 表格打印
    print("    名次  代码      得分    评级  行业")
    print("  ──────────────────────────────────")
    
    total = len(df)
    for idx, row in df.iterrows():
        grade_key = str(row['grade']).split()[0] if isinstance(row['grade'], str) else row['grade']
        grade_color = {
            'A': '🟢', 'B': '🟡',
            'C': '🟠', 'D': '🔴',
            'E': '⚫',
        }.get(grade_key, '⚪')
        
        signal_icon = ""
        if row.get('buy_signal'):
            if row['buy_signal'] is True:
                signal_icon = "🟢"
            else:
                signal_icon = "🟡"
        elif row.get('sell_signal'):
            if row['sell_signal'] is True:
                signal_icon = "🔴"
            else:
                signal_icon = "🟠"
        
        print(f"  {grade_color} {signal_icon} {int(row['rank']):<3d}  {row['code']:<8s} {row['composite_score']:5.1f}  {row['grade']}  {row['industry']}")
    
    # 统计
    grade_counts = df['grade'].value_counts().sort_index()
    print("\n🎯 评级分布: ")
    for grade, count in grade_counts.items():
        ratio = round(count / total * 100, 1)
        print(f"  {grade}级: {count}只 ({ratio}%)")
        
    # TOP3提示
    top3 = df.head(3)
    if not top3.empty:
        print("\n🏆 TOP3推荐:")
        for i, (_, row) in enumerate(top3.iterrows(), start=1):
            print(f"  {i}. {row['code']:<8s} 得分{row['composite_score']:.1f} - {row['suggestion']}")
    
    return df


def main():
    parser = argparse.ArgumentParser(description='多因子综合分析')
    parser.add_argument('--code', help='股票代码 (e.g. 600160)，可逗号分隔多个')
    parser.add_argument('--pool', help='股票池文件路径 (CSV)')
    parser.add_argument('--optimize', default='equal',
                        choices=['equal', 'ic_weighted', 'risk_parity', 'ridge'],
                        help='权重优化方法 (default: equal)')
    parser.add_argument('--output', choices=['text', 'json', 'csv'], default='text',
                        help='输出格式')
    parser.add_argument('--backtest', action='store_true',
                        help='运行回测（需要历史数据）')
    args = parser.parse_args()

    # 确定输入来源
    if args.pool:
        df = pd.read_csv(args.pool)
        stock_list = df['ts_code'].tolist()
        pro = init_pro_api()
        result = run_pipeline(stock_list, args.optimize, pro=pro)
    elif args.code:
        if ',' in args.code:
            stock_list = args.code.split(',')
            stock_list = [c.strip() for c in stock_list]
            pro = init_pro_api()
            result = run_pipeline(stock_list, args.optimize, pro=pro)
        else:
            result = run_pipeline(args.code, args.optimize)
    else:
        parser.error('必须提供 --code 或 --pool')
    
    # 输出
    if args.output == 'json' and not isinstance(result, pd.DataFrame):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.output == 'csv' and isinstance(result, pd.DataFrame):
        fname = f"stock_pool_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        result.to_csv(fname, index=False, encoding='utf_8_sig')
        print(f"✅ 结果已保存到: {fname}")
    elif args.output == 'text':
        print_report(result)
    
    # 保存结果
    if isinstance(result, pd.DataFrame):
        results_dir = os.path.join(_BASE, 'results')
        os.makedirs(results_dir, exist_ok=True)
        fname = f"stock_pool_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        result.to_csv(os.path.join(results_dir, fname), index=False, encoding='utf_8_sig')
    else:
        results_dir = os.path.join(_BASE, 'results')
        os.makedirs(results_dir, exist_ok=True)
        
        # 临时修复：将bool值转换为1/0
        def fix_bool(obj):
            if isinstance(obj, dict):
                return {k: fix_bool(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [fix_bool(i) for i in obj]
            elif isinstance(obj, bool):
                return 1 if obj else 0
            else:
                return obj
        
        fixed_result = fix_bool(result)
        fname = f"{args.code}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(os.path.join(results_dir, fname), 'w', encoding='utf-8') as f:
            json.dump(fixed_result, f, ensure_ascii=False, indent=2, default=str)
    
    # 退出码
    if not isinstance(result, pd.DataFrame):
        if result.get('composite_score', 50) < 35:
            sys.exit(2)  # 弱信号
        elif result.get('composite_score', 50) < 45:
            sys.exit(1)  # 偏弱
        else:
            sys.exit(0)
    else:
        # 批量模式返回0
        sys.exit(0)


if __name__ == '__main__':
    main()
