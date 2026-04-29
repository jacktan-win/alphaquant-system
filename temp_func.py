233:def calculate_five_checks(factor_scores, composite_score, df=None):
234-    """五关论证逻辑链 (astock-analyst 核心算法)"""
235-    checks = {
236-        'score_check': {
237-            'name': '综合得分检查',
238-            passed: composite_score >= 70,
239-            score: composite_score / 100,
240-            threshold: 0.7,
241-            weight: 0.4
242-        },
243-        'momentum_check': {
244-            'name': '动量因子检查',
245-            passed: factor_scores.get(relative_strength, 0.5) >= 0.7,
246-            'score': factor_scores.get('relative_strength', 0.5),
247-            threshold: 0.7,
248-            'weight': 0.2
249-        },
250-        'money_flow_check': {
251-            'name': '资金流检查',
252-            passed: factor_scores.get(money_flow, 0.5) >= 0.6,
253-            'score': factor_scores.get('money_flow', 0.5),
254-            threshold: 0.6,
255-            weight: 0.15
256-        },
257-        'quality_check': {
258-            'name': '质量因子检查',
259-            passed: factor_scores.get(earnings_quality, 0.5) >= 0.7,
260-            'score': factor_scores.get('earnings_quality', 0.5),
261-            threshold: 0.7,
262-            weight: 0.15
263-        },
264-        'volume_check': {
265-            'name': '量能检查',
266-            passed: 0,
267-            'score': 0.5,
268-            threshold: 0.8,
269-            weight: 0.1
270-        }
271-    }
272-    
273-    # 如果有K线数据，更新量能检查
274-    if df is not None and not df.empty:
275-        vol_anomalies = detect_volume_anomaly(df)
276-        buy_anomalies = [a for a in vol_anomalies if a['signal'] == 'buy' and a['strength'] >= 3]
277-        checks['volume_check']['passed'] = len(buy_anomalies) > 0
278-        checks['volume_check']['score'] = 1.0 if len(buy_anomalies) > 0 else 0.3
279-    
280-    # 计算综合通过率
281-    total_weight = sum(c['weight'] for c in checks.values())
282-    weighted_score = sum(
283-        c['score'] * c['weight'] for c in checks.values()
284-    ) / total_weight
285-    
286-    return {
287-        'checks': checks,
288-        'weighted_score': weighted_score,
289-        'passed_count': sum(1 for c in checks.values() if c['passed']),
290-        'total_checks': len(checks)
291-    }
292-
293-
