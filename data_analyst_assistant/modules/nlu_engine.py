"""
自然语言理解（NLU）模块
识别用户问题中的意图、指标、维度、过滤条件、时间范围等
"""
import re
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date, timedelta
from modules.metadata_service import metadata_service


class NLUResult:
    """NLU解析结果"""

    def __init__(self):
        self.intent = 'query'
        self.metrics: List[Dict] = []
        self.dimensions: List[Dict] = []
        self.filters: List[Dict] = []
        self.time_range: Optional[Dict] = None
        self.aggregation: Optional[str] = None
        self.chart_type: Optional[str] = None
        self.sort_by: Optional[str] = None
        self.sort_order: Optional[str] = None
        self.limit: Optional[int] = None
        self.raw_query: str = ''
        self.confidence: float = 0.0

    def to_dict(self) -> Dict:
        return {
            'intent': self.intent,
            'metrics': self.metrics,
            'dimensions': self.dimensions,
            'filters': self.filters,
            'time_range': self.time_range,
            'aggregation': self.aggregation,
            'chart_type': self.chart_type,
            'sort_by': self.sort_by,
            'sort_order': self.sort_order,
            'limit': self.limit,
            'raw_query': self.raw_query,
            'confidence': self.confidence
        }


class NLUEngine:
    """自然语言理解引擎 - 混合规则+LLM的解析器"""

    TIME_PATTERNS = [
        (r'近\s*(\d+)\s*天', 'days', -1),
        (r'最近\s*(\d+)\s*天', 'days', -1),
        (r'过去\s*(\d+)\s*天', 'days', -1),
        (r'近\s*(\d+)\s*周', 'weeks', -1),
        (r'最近\s*(\d+)\s*周', 'weeks', -1),
        (r'近\s*(\d+)\s*个月', 'months', -1),
        (r'最近\s*(\d+)\s*个月', 'months', -1),
        (r'近\s*(\d+)\s*年', 'years', -1),
        (r'最近\s*(\d+)\s*年', 'years', -1),
        (r'今年', 'year', 0),
        (r'去年', 'year', -1),
        (r'前年', 'year', -2),
        (r'本月', 'month', 0),
        (r'上月', 'month', -1),
        (r'本周', 'week', 0),
        (r'上周', 'week', -1),
        (r'今天', 'day', 0),
        (r'昨天', 'day', -1),
        (r'前天', 'day', -2),
    ]

    CHART_PATTERNS = [
        (r'(柱状图|柱状|柱图|条形图|bar)', 'bar'),
        (r'(折线图|折线|趋势图|line)', 'line'),
        (r'(饼图|饼状图|pie)', 'pie'),
        (r'(环形图|环图|donut)', 'donut'),
        (r'(热力图|热图|heatmap)', 'heatmap'),
        (r'(散点图|散点|scatter)', 'scatter'),
        (r'(面积图|面积|area)', 'area'),
        (r'(漏斗图|漏斗|funnel)', 'funnel'),
        (r'(雷达图|雷达|radar)', 'radar'),
        (r'(表格|列表|table)', 'table'),
    ]

    INTENT_PATTERNS = [
        (r'(多少|总额|总计|合计|总数|总和|sum)', 'query_aggregation'),
        (r'(排名|排行|top|前\d+|最高|最低)', 'query_ranking'),
        (r'(趋势|变化|增长|下降|同比|环比)', 'query_trend'),
        (r'(占比|比例|百分比|分布|构成)', 'query_proportion'),
        (r'(对比|比较|vs| versus )', 'query_comparison'),
        (r'(平均|均值|avg)', 'query_average'),
        (r'(明细|详情|列表|清单)', 'query_detail'),
    ]

    SORT_PATTERNS = [
        (r'(按.*从高到低|按.*降序|desc|从大到小)', 'desc'),
        (r'(按.*从低到高|按.*升序|asc|从小到大)', 'asc'),
        (r'(最高|最大|最多)', 'desc'),
        (r'(最低|最小|最少)', 'asc'),
    ]

    LIMIT_PATTERNS = [
        (r'top\s*(\d+)',),
        (r'前\s*(\d+)\s*(名|个|条)',),
        (r'排名前\s*(\d+)',),
    ]

    def __init__(self):
        self.metadata = metadata_service

    def parse(self, query: str) -> NLUResult:
        """解析用户自然语言问题"""
        result = NLUResult()
        result.raw_query = query

        query_lower = query.lower()

        intent = self._detect_intent(query_lower)
        result.intent = intent

        metrics = self._extract_metrics(query)
        result.metrics = metrics

        dimensions = self._extract_dimensions(query)
        result.dimensions = dimensions

        time_range = self._extract_time_range(query)
        result.time_range = time_range

        filters = self._extract_filters(query, dimensions)
        result.filters = filters

        chart_type = self._detect_chart_type(query_lower)
        result.chart_type = chart_type

        sort_by, sort_order = self._detect_sorting(query_lower)
        result.sort_by = sort_by
        result.sort_order = sort_order

        limit = self._detect_limit(query_lower)
        result.limit = limit

        result.confidence = self._calculate_confidence(result)

        return result

    def _detect_intent(self, query: str) -> str:
        """检测用户意图"""
        for pattern, intent in self.INTENT_PATTERNS:
            if re.search(pattern, query):
                return intent
        return 'query'

    def _extract_metrics(self, query: str) -> List[Dict]:
        """提取指标"""
        metrics = []
        all_metrics = self.metadata.get_all_metrics()

        found_codes = set()

        for code, metric in all_metrics.items():
            synonyms = [metric['metric_name']] + (metric.get('synonyms') or [])
            for syn in synonyms:
                if syn in query and code not in found_codes:
                    metrics.append({
                        'code': code,
                        'name': metric['metric_name'],
                        'formula': metric['formula'],
                        'unit': metric.get('unit'),
                        'aggregation': metric.get('aggregation'),
                        'matched_text': syn
                    })
                    found_codes.add(code)
                    break

        if not metrics:
            metrics.append({
                'code': 'sales_amount',
                'name': '销售额',
                'formula': 'SUM(fact_sales.amount)',
                'unit': '元',
                'aggregation': 'sum',
                'matched_text': '默认指标'
            })

        return metrics

    def _extract_dimensions(self, query: str) -> List[Dict]:
        """提取维度"""
        dimensions = []
        all_dimensions = self.metadata.get_all_dimensions()

        found_codes = set()

        for code, dim in all_dimensions.items():
            synonyms = [dim['dimension_name']] + (dim.get('synonyms') or [])
            for syn in synonyms:
                if syn in query and code not in found_codes:
                    granularity = self._detect_dimension_granularity(query, code)
                    dimensions.append({
                        'code': code,
                        'name': dim['dimension_name'],
                        'granularity': granularity,
                        'matched_text': syn
                    })
                    found_codes.add(code)
                    break

        return dimensions

    def _detect_dimension_granularity(self, query: str, dim_code: str) -> str:
        """检测维度的粒度"""
        if dim_code == 'date':
            if re.search(r'(年|年度|year)', query):
                return 'year'
            elif re.search(r'(季度|quarter)', query):
                return 'quarter'
            elif re.search(r'(月|月度|month)', query):
                return 'month'
            elif re.search(r'(周|星期|week)', query):
                return 'week'
            else:
                return 'day'
        elif dim_code == 'region':
            if re.search(r'(大区|区域)', query):
                return 'region'
            elif re.search(r'(省|省份)', query):
                return 'province'
            elif re.search(r'(城市|城市级|市)', query):
                return 'city'
            else:
                return 'city'
        elif dim_code == 'product':
            if re.search(r'(大类|类别|category)', query):
                return 'category'
            elif re.search(r'(子类|sub)', query):
                return 'sub_category'
            elif re.search(r'(品牌|brand)', query):
                return 'brand'
            else:
                return 'category'
        elif dim_code == 'customer':
            if re.search(r'(类型|type)', query):
                return 'customer_type'
            elif re.search(r'(等级|级别|level)', query):
                return 'level'
            elif re.search(r'(性别|gender)', query):
                return 'gender'
            elif re.search(r'(年龄|年龄段)', query):
                return 'age_group'
            else:
                return 'customer_type'
        return 'default'

    def _extract_time_range(self, query: str) -> Optional[Dict]:
        """提取时间范围"""
        today = date.today()

        for pattern, unit, offset in self.TIME_PATTERNS:
            match = re.search(pattern, query)
            if match:
                if unit == 'year':
                    year = today.year + offset
                    start = date(year, 1, 1)
                    if offset == 0:
                        end = today
                    else:
                        end = date(year, 12, 31)
                elif unit == 'month':
                    if offset == 0:
                        start = date(today.year, today.month, 1)
                        end = today
                    else:
                        target_month = today.month + offset
                        target_year = today.year
                        if target_month <= 0:
                            target_month += 12
                            target_year -= 1
                        start = date(target_year, target_month, 1)
                        if target_month == 12:
                            end = date(target_year, 12, 31)
                        else:
                            end = date(target_year, target_month + 1, 1) - timedelta(days=1)
                elif unit == 'week':
                    weekday = today.weekday()
                    week_start = today - timedelta(days=weekday)
                    start = week_start + timedelta(weeks=offset)
                    end = start + timedelta(days=6)
                    if offset == 0:
                        end = today
                elif unit == 'day':
                    start = today + timedelta(days=offset)
                    end = start
                elif unit in ['days', 'weeks', 'months', 'years']:
                    n = int(match.group(1))
                    end = today
                    if unit == 'days':
                        start = today - timedelta(days=n - 1)
                    elif unit == 'weeks':
                        start = today - timedelta(weeks=n)
                    elif unit == 'months':
                        start = today - timedelta(days=n * 30)
                    elif unit == 'years':
                        start = today - timedelta(days=n * 365)
                else:
                    start = today - timedelta(days=30)
                    end = today

                return {
                    'start_date': start.isoformat(),
                    'end_date': end.isoformat(),
                    'granularity': self._detect_time_granularity(start, end),
                    'raw_text': match.group(0)
                }

        return {
            'start_date': (today - timedelta(days=30)).isoformat(),
            'end_date': today.isoformat(),
            'granularity': 'day',
            'raw_text': '默认近30天'
        }

    def _detect_time_granularity(self, start: date, end: date) -> str:
        """根据时间范围自动选择粒度"""
        days = (end - start).days
        if days <= 1:
            return 'day'
        elif days <= 31:
            return 'day'
        elif days <= 90:
            return 'week'
        elif days <= 730:
            return 'month'
        else:
            return 'quarter'

    def _extract_filters(self, query: str, dimensions: List[Dict]) -> List[Dict]:
        """提取过滤条件"""
        filters = []

        region_values = ['华东', '上海', '南京', '苏州', '无锡', '杭州', '宁波', '合肥', '江苏', '浙江', '安徽']
        for val in region_values:
            if val in query:
                filters.append({
                    'dimension': 'region',
                    'operator': 'contains',
                    'value': val,
                    'raw_text': val
                })

        product_values = ['电子产品', '手机', '电脑', '家电', '电视', '空调', '服装', '食品饮料']
        for val in product_values:
            if val in query:
                filters.append({
                    'dimension': 'product',
                    'operator': 'contains',
                    'value': val,
                    'raw_text': val
                })

        channel_values = ['线上', '线下', '门店', '电商']
        for val in channel_values:
            if val in query:
                filters.append({
                    'dimension': 'channel',
                    'operator': '=',
                    'value': val,
                    'raw_text': val
                })

        customer_values = ['VIP', '会员', '个人', '企业', '金卡', '银卡']
        for val in customer_values:
            if val in query:
                filters.append({
                    'dimension': 'customer',
                    'operator': 'contains',
                    'value': val,
                    'raw_text': val
                })

        return filters

    def _detect_chart_type(self, query: str) -> Optional[str]:
        """检测用户期望的图表类型"""
        for pattern, chart_type in self.CHART_PATTERNS:
            if re.search(pattern, query):
                return chart_type
        return None

    def _detect_sorting(self, query: str) -> Tuple[Optional[str], Optional[str]]:
        """检测排序方式"""
        sort_order = None
        for pattern, order in self.SORT_PATTERNS:
            if re.search(pattern, query):
                sort_order = order
                break
        return None, sort_order

    def _detect_limit(self, query: str) -> Optional[int]:
        """检测结果数量限制"""
        for pattern_tuple in self.LIMIT_PATTERNS:
            pattern = pattern_tuple[0]
            match = re.search(pattern, query)
            if match:
                return int(match.group(1))
        return None

    def _calculate_confidence(self, result: NLUResult) -> float:
        """计算解析置信度"""
        score = 0.0
        max_score = 100.0

        if result.metrics:
            score += 30
        if result.dimensions:
            score += 20
        if result.time_range:
            score += 20
        if result.intent != 'query':
            score += 15
        if result.filters:
            score += 15

        return min(score / max_score, 1.0)


nlu_engine = NLUEngine()
