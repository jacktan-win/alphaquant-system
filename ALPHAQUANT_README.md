# AlphaQuant 智投系统

## 🎯 系统定位
融合astock-analyst成熟交易逻辑与自定义多因子模型的专业A股分析系统

## 🚀 核心功能

### 1. 多因子量化分析
- 市场因子：beta、size、liquidity、relative_strength
- 情绪因子：money_flow、volume_price_div、turnover_anomaly、limit_strength
- 质量因子：earnings_quality、financial_health、efficiency、earnings_stability、growth_consistency

### 2. astock-analyst 移植功能
- **五关论证逻辑链**：综合得分、动量、资金流、质量、量能五项检查
- **严格止损铁律**：ATR动态止损 + 8%固定止损备用
- **量价异常识别**：放量、缩量、天量等异常信号
- **K线形态分析**：锤子线、十字星、吞没形态等识别

### 3. 决策支持系统
- 综合得分与评级（A-E级）
- 买卖点信号生成
- 风控建议与资金管理
- 专业行动建议

## 📊 使用方法

### 单股票分析
```bash
python src/pipeline.py --code 600160
```

### 批量股票分析
```bash
python src/pipeline.py --pool sample_stock_pool.csv
```

### 权重优化方法
```bash
python src/pipeline.py --code 600160 --optimize ic_weighted
python src/pipeline.py --code 600160 --optimize risk_parity
```

## 🏆 系统特色

1. **优势融合**：结合自定义多因子模型与astock-analyst成熟交易经验
2. **科学决策**：五关论证逻辑链 + 多信号共振确认
3. **严格风控**：动态止损 + 固定比例止损双重保障
4. **灵活扩展**：模块化架构，易于添加新因子和功能
5. **专业分析**：量价分析 + K线形态 + 多因子综合评分

## 🛠️ 技术架构

```
┌───────────────────────────────────────────┐
│               AlphaQuant 智投系统               │
├───────────────┬───────────────┬───────────────┤
│  多因子分析引擎  │  astock集成模块  │  决策支持系统  │
│               │               │               │
│ • 市场因子     │ • 五关论证     │ • 评级系统     │
│ • 情绪因子     │ • 量价分析     │ • 买卖点信号   │
│ • 质量因子     │ • K线形态     │ • 风控建议     │
│ • 权重优化     │ • 动态止损     │ • 行动建议     │
└───────────────┴───────────────┴───────────────┘
```

## 📈 发展规划

1. 加入更多特色因子（舆情因子、事件驱动因子）
2. 完善回测框架与绩效分析
3. 实现个性化配置与预警系统
4. 对接实时行情API
5. 优化移动端响应式界面

---
**AlphaQuant 智投系统 — 专业A股分析，智能投资决策** 🚀