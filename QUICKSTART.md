# AlphaQuant 智投系统 — 使用指南

## 🎯 项目状态

✅ **项目已完整打包，所有模块可正常运行**

- 核心模块：多因子分析、权重优化、回测引擎
- 集成模块：astock-analyst 交易逻辑、东方财富数据
- 数据依赖：numpy、pandas、scikit-learn、tushare 已全部就绪

## 🚀 快速开始

### 1. 配置 Tushare Token

```bash
# 复制配置模板
cp config.json.example config.json

# 编辑 config.json，设置你的 Tushare Token
nano config.json
```

或设置环境变量：
```bash
export TUSHARE_TOKEN="your_token_here"
```

获取 Token：https://www.tushare.pro

### 2. 运行单股票分析

```bash
python src/pipeline.py --code 600160
```

输出：
- 综合得分与评级（A-E）
- 13 个因子详细评分
- 权重分配
- 买卖点信号
- 风控建议
- astock-analyst 专业分析

### 3. 批量分析股票池

```bash
python src/pipeline.py --pool sample_stock_pool.csv
```

CSV 格式（必须含 `ts_code` 列）：
```
ts_code,company_name
600160,浙江富润
000858,五粮液
```

### 4. 权重优化方法

```bash
# 等权（默认）
python src/pipeline.py --code 600160 --optimize equal

# IC加权（基于信息系数）
python src/pipeline.py --code 600160 --optimize ic_weighted

# 风险平价（逆波动率加权）
python src/pipeline.py --code 600160 --optimize risk_parity

# 岭回归（L2正则化）
python src/pipeline.py --code 600160 --optimize ridge
```

### 5. 输出格式

```bash
# 文本输出（默认）
python src/pipeline.py --code 600160 --output text

# JSON 输出
python src/pipeline.py --code 600160 --output json

# CSV 输出（批量分析）
python src/pipeline.py --pool sample_stock_pool.csv --output csv
```

## 📊 因子系统

### 市场因子（4 个）
- **Beta**：股票与市场的相关性
- **Size**：市值规模因子
- **Liquidity**：流动性因子
- **Relative Strength**：相对强度

### 情绪因子（4 个）
- **Money Flow**：资金流向
- **Volume-Price Divergence**：量价背离
- **Turnover Anomaly**：换手异常
- **Limit Strength**：涨跌停强度

### 质量因子（5 个）
- **Earnings Quality**：盈利质量
- **Financial Health**：财务健康
- **Efficiency**：运营效率
- **Earnings Stability**：盈利稳定性
- **Growth Consistency**：增长一致性

## 🎯 评级体系

| 评级 | 得分 | 含义 | 建议 |
|-----|------|-----|------|
| A | 75-100 | 强烈推荐 | 多维度共振向上，可积极配置 |
| B | 60-74 | 偏多 | 多数因子向好，适合跟踪关注 |
| C | 45-59 | 中性 | 信号分歧，等待方向确认 |
| D | 35-44 | 偏空 | 多数因子偏弱，建议观望或减仓 |
| E | <35 | 回避 | 多维度全面走弱，建议回避 |

## 🛡️ 风控建议

系统自动推荐：
- **止损**：8% 固定止损
- **止盈**：15% 目标止盈
- **仓位**：单票不超过 20%

## 📈 高级用法

### 与 astock-analyst 集成

系统自动融合：
- 五关论证逻辑链（综合得分、动量、资金流、质量、量能）
- 严格止损铁律（ATR 动态止损 + 8% 固定止损）
- 量价异常识别（放量、缩量、天量等）
- K 线形态分析（锤子线、十字星、吞没等）

### 自定义因子

编辑 `src/factors/` 目录下的文件来添加新因子：

```python
# src/factors/custom_factors.py
class CustomFactorCalculator:
    def compute_all(self, ts_code):
        return {
            'your_factor': {'score': 0.75}
        }
```

然后在 `src/pipeline.py` 中引入。

## 📁 项目结构

```
AlphaQuant_智投系统/
├── src/
│   ├── pipeline.py              # 主管线
│   ├── factors/                 # 因子计算
│   │   ├── market_factors.py
│   │   ├── sentiment_factors.py
│   │   └── quality_factors.py
│   ├── optimization/            # 权重优化
│   ├── backtest/                # 回测引擎
│   ├── lib/                     # 本地公共库
│   ├── astock_integration.py    # astock 集成
│   └── mx_integration.py        # 东方财富集成
├── dashboard/                   # Web 界面（可选）
├── results/                     # 分析结果
├── config.json                  # 配置文件
├── verify_project.py            # 项目验证脚本
└── README.md
```

## 🔧 故障排除

### 导入错误：No module named 'xxx'

```bash
# 确保虚拟环境被激活
source .venv/bin/activate

# 重新安装依赖
pip install numpy pandas scikit-learn tushare requests
```

### Tushare API 错误

```bash
# 检查 token 是否正确设置
echo $TUSHARE_TOKEN

# 验证 token 有效性
python -c "import tushare as ts; ts.set_token('your_token'); pro = ts.pro_api(); print(pro.stock_basic())"
```

### 数据获取失败

- 检查网络连接
- 确保 Tushare token 有效
- 有些数据可能需要付费权限

## 📞 支持

- 获取 Tushare Token：https://www.tushare.pro
- 项目文档：见 ALPHAQUANT_README.md
- 问题反馈：提交 issue

---

**AlphaQuant 智投系统 v1.0 - 专业 A 股分析，智能投资决策** 🚀
