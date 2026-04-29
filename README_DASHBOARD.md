# 多因子分析可视化仪表盘

## 🚀 快速开始

### 启动仪表盘

```bash
# 方法1: 使用启动脚本
./start_dashboard.sh

# 方法2: 手动启动
cd dashboard
python3 __init__.py
```

浏览器访问: [http://localhost:5000](http://localhost:5000)

## 📊 功能特性

### 1. 实时股票池监控
- 显示股票池的实时评级和得分
- 支持鼠标悬停查看详细信息
- 按评级和得分自动排序

### 2. 因子绩效分析
- 实时显示所有因子的均值IC、标准差
- 显示因子覆盖度和趋势
- 支持鼠标悬停查看详细IC值

### 3. 因子IC趋势图
- 交互式Chart.js图表
- 支持查看不同因子的历史IC值
- 支持缩放、平移、数据提示

### 4. 实时单只股票分析
- 输入股票代码，一键分析
- 显示综合得分、评级、操作建议
- 显示详细因子分解报告

### 5. 批量股票分析
- 支持同时分析多只股票
- 批量生成评级报告
- 支持排序和筛选

## 📁 技术架构

### 后端
- **Flask**: 轻量级Python Web框架
- **Pandas**: 数据处理和分析
- **Multi-Factor Pipeline**: 核心多因子分析引擎
- **RESTful API**: 标准化API接口

### 前端
- **HTML5/CSS3**: 响应式界面设计
- **JavaScript**: 实时数据更新
- **Chart.js**: 交互式图表可视化
- **Fetch API**: 异步数据获取

## 🎨 界面截图

### 主页
- 顶部控制面板，支持单股/批量分析
- 股票池实时监控列表
- 因子绩效表格
- IC趋势折线图

### 分析结果页
- 综合得分与评级展示
- 操作建议与因子分解
- 详细因子贡献度可视化

## ⚙️ 配置说明

### 端口设置
编辑 `dashboard/__init__.py`:

```python
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
```

### 自动更新频率
编辑 `dashboard/templates/index.html`:

```javascript
updateInterval = setInterval(function() {
    loadStockPool();
    loadFactorPerformance();
    updateLastUpdateTime();
}, 30000); // 毫秒，当前30秒
```

## 📈 性能优化

### 缓存策略
- 因子数据本地缓存
- 分析结果智能缓存
- 前端数据防抖处理

### 实时更新
- 后台异步任务处理
- 增量数据更新
- WebSocket实时推送（可选）

## 🤝 扩展开发

### 添加新可视化
1. 在后端API添加数据接口
2. 在前端添加新的Chart.js图表
3. 连接数据并添加到仪表盘页面

### 自定义因子
1. 在`factors/`目录下添加新因子
2. 在API中添加新因子的绩效计算
3. 在前端添加新因子的可视化展示

## 📞 故障排查

### 端口被占用
```bash
lsof -i :5000
kill -9 <PID>
```

### 依赖缺失
```bash
pip install --user flask flask-cors
```

### 防火墙设置
```bash
# 开放端口
sudo ufw allow 5000
# 或关闭防火墙
sudo ufw disable
```

## 📝 许可证

MIT License - 自由使用和修改
