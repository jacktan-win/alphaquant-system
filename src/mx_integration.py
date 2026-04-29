#!/usr/bin/env python3
"""
MX Data/Search 集成模块
将东方财富妙想数据查询和搜索功能集成到AlphaQuant智投系统
"""
import json
import requests
from datetime import datetime
from pathlib import Path
import pandas as pd


class MXDataClient:
    """东方财富妙想数据查询客户端"""
    
    BASE_URL = "https://mkapi2.dfcfs.com/finskillshub/api/claw/query"
    
    def __init__(self, api_key=None):
        """初始化客户端"""
        self.api_key = api_key or "mkt_OOQKX3clISPuHe9Zc9K4bLQML0A71zZifwjZbvAgzpc"
        if not self.api_key:
            raise ValueError("MX_APIKEY 未设置")
    
    def query(self, tool_query):
        """查询金融数据"""
        headers = {
            "Content-Type": "application/json",
            "apikey": self.api_key
        }
        data = {
            "toolQuery": tool_query
        }
        
        response = requests.post(self.BASE_URL, headers=headers, json=data, timeout=30)
        response.raise_for_status()
        return response.json()
    
    def get_stock_quote(self, stock_code):
        """获取股票最新行情数据"""
        query = f"{stock_code}最新价_涨跌幅_成交量_市盈率_市净率"
        result = self.query(query)
        
        # 解析结果
        if result.get("status") != 0:
            return None
        
        data = result.get("data", {}).get("data", {})
        search_result = data.get("searchDataResultDTO", {})
        dto_list = search_result.get("dataTableDTOList", [])
        
        if not dto_list:
            return None
        
        # 提取第一个表格数据
        first_dto = dto_list[0]
        table = first_dto.get("table", {})
        head_name = table.get("headName", [])
        
        # 提取最新数据
        latest_data = {}
        for key, values in table.items():
            if key != "headName" and isinstance(values, list) and values:
                latest_data[key] = values[0]
        
        return latest_data
    
    def get_financial_growth(self, stock_code, years=3):
        """获取股票业绩增长率数据"""
        query = f"{stock_code}近{years}年营收_净利润_增长率"
        result = self.query(query)
        
        if result.get("status") != 0:
            return None
        
        data = result.get("data", {}).get("data", {})
        search_result = data.get("searchDataResultDTO", {})
        dto_list = search_result.get("dataTableDTOList", [])
        
        if not dto_list:
            return None
        
        return result
    
    def get_valuation_indicators(self, stock_code):
        """获取股票估值指标"""
        query = f"{stock_code}市盈率_市净率_市销率_股息率"
        result = self.query(query)
        
        if result.get("status") != 0:
            return None
        
        return result


class MXSearchClient:
    """东方财富妙想搜索客户端"""
    
    def __init__(self, api_key=None):
        """初始化客户端"""
        self.api_key = api_key or "mkt_OOQKX3clISPuHe9Zc9K4bLQML0A71zZifwjZbvAgzpc"
        self.data_client = MXDataClient(api_key)
    
    def search_stock_news(self, stock_name, count=5):
        """搜索股票相关新闻"""
        query = f"{stock_name}最近{count}条新闻"
        result = self.data_client.query(query)
        
        if result.get("status") != 0:
            return None
        
        return self._parse_news_result(result, count)
    
    def search_research_reports(self, stock_name, count=3):
        """搜索股票相关研报"""
        query = f"{stock_name}最近{count}篇研报"
        result = self.data_client.query(query)
        
        if result.get("status") != 0:
            return None
        
        return self._parse_report_result(result, count)
    
    def search_industry_trends(self, industry_name, count=5):
        """搜索行业动态"""
        query = f"{industry_name}行业最近{count}条动态"
        result = self.data_client.query(query)
        
        if result.get("status") != 0:
            return None
        
        return self._parse_news_result(result, count)
    
    def _parse_news_result(self, result, count):
        """解析新闻搜索结果"""
        data = result.get("data", {}).get("data", {})
        search_result = data.get("searchDataResultDTO", {})
        dto_list = search_result.get("dataTableDTOList", [])
        
        if not dto_list:
            return None
        
        news_list = []
        table = dto_list[0].get("table", {})
        
        # 处理不同格式的数据
        if isinstance(table, list):
            for item in table[:count]:
                if isinstance(item, dict):
                    news_list.append({
                        "title": item.get("标题", item.get("title", "")),
                        "source": item.get("来源", item.get("source", "")),
                        "time": item.get("时间", item.get("time", "")),
                        "content": item.get("内容", item.get("content", ""))[:200] + "..."
                    })
        elif isinstance(table, dict):
            # MX API特殊格式处理
            title_key = next((k for k in table if "标题" in k or "title" in k.lower()), None)
            time_key = next((k for k in table if "时间" in k or "time" in k.lower()), None)
            content_key = next((k for k in table if "内容" in k or "content" in k.lower()), None)
            
            if title_key and time_key:
                titles = table.get(title_key, [])
                times = table.get(time_key, [])
                contents = table.get(content_key, []) if content_key else []
                
                for i in range(min(count, len(titles))):
                    news_item = {
                        "title": titles[i],
                        "time": times[i],
                        "content": ""
                    }
                    if contents and i < len(contents):
                        news_item["content"] = str(contents[i])[:200] + "..."
                    news_list.append(news_item)
        
        return news_list
    
    def _parse_report_result(self, result, count):
        """解析研报搜索结果"""
        data = result.get("data", {}).get("data", {})
        search_result = data.get("searchDataResultDTO", {})
        dto_list = search_result.get("dataTableDTOList", [])
        
        if not dto_list:
            return None
        
        reports = []
        table = dto_list[0].get("table", {})
        
        if isinstance(table, dict):
            report_keys = [k for k in table if isinstance(table[k], list) and table[k]]
            if report_keys:
                for i in range(count):
                    report = {}
                    for key in report_keys:
                        values = table[key]
                        if i < len(values):
                            report[key] = values[i]
                    if report:
                        reports.append(report)
        
        return reports


def enrich_stock_report(stock_code, stock_name, report):
    """使用MX数据增强股票分析报告"""
    mx_data = MXDataClient()
    mx_search = MXSearchClient()
    
    try:
        # 1. 添加最新行情数据
        quote_data = mx_data.get_stock_quote(stock_code)
        if quote_data:
            report['mx_quote'] = quote_data
        
        # 2. 添加财务增长数据
        growth_data = mx_data.get_financial_growth(stock_code)
        if growth_data:
            report['mx_growth'] = growth_data
        
        # 3. 添加最新新闻
        news_data = mx_search.search_stock_news(stock_name)
        if news_data:
            report['mx_news'] = news_data
        
        # 4. 添加研报摘要
        report_data = mx_search.search_research_reports(stock_name)
        if report_data:
            report['mx_reports'] = report_data
        
        return report
    
    except Exception as e:
        print(f"MX数据集成出错: {e}")
        return report


def format_mx_info(report):
    """格式化MX数据为显示文本"""
    output = []
    
    # 最新行情
    if 'mx_quote' in report:
        quote = report['mx_quote']
        output.append("\n📊 东方财富最新数据:")
        output.append("  ────────────────────────")
        for key, value in quote.items():
            if value is not None:
                output.append(f"  • {key}: {value}")
    
    # 最新新闻
    if 'mx_news' in report:
        news = report['mx_news']
        if news:
            output.append("\n📰 最新新闻:")
            output.append("  ────────────────────────")
            for i, news_item in enumerate(news[:3]):
                title = news_item.get("title", "")
                time = news_item.get("time", "")
                source = news_item.get("source", "")
                output.append(f"  {i+1}. {title}")
                if time:
                    output.append(f"     {time} {source}")
    
    # 研报摘要
    if 'mx_reports' in report:
        reports = report['mx_reports']
        if reports:
            output.append("\n📑 研报摘要:")
            output.append("  ────────────────────────")
            for i, report_item in enumerate(reports[:2]):
                if isinstance(report_item, dict):
                    title = report_item.get("标题", report_item.get("title", f"研报{i+1}"))
                    output.append(f"  {i+1}. {title}")
    
    return "\n".join(output)


if __name__ == "__main__":
    # 测试代码
    client = MXDataClient()
    search_client = MXSearchClient()
    
    # 测试行情查询
    print("测试行情查询:")
    quote = client.get_stock_quote("600519")
    print(json.dumps(quote, indent=2, ensure_ascii=False))
    
    # 测试新闻搜索
    print("\n\n测试新闻搜索:")
    news = search_client.search_stock_news("贵州茅台")
    if news:
        for item in news:
            print(f"标题: {item['title']}")
            print(f"时间: {item['time']}")
            print(f"内容: {item['content']}")
            print("─"*50)