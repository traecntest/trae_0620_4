"""
可视化渲染模块
自动选择图表类型并生成ECharts配置
"""
from typing import Dict, List, Optional
import random


class ChartConfig:
    """图表配置"""

    def __init__(self):
        self.chart_type: str = 'bar'
        self.title: str = ''
        self.subtitle: str = ''
        self.x_axis_data: List = []
        self.y_axis_config: Dict = {}
        self.series: List[Dict] = []
        self.legend_data: List[str] = []
        self.tooltip: Dict = {}
        self.grid: Dict = {}
        self.color: List[str] = []
        self.options: Dict = {}

    def to_dict(self) -> Dict:
        return {
            'chart_type': self.chart_type,
            'title': self.title,
            'subtitle': self.subtitle,
            'x_axis_data': self.x_axis_data,
            'y_axis_config': self.y_axis_config,
            'series': self.series,
            'legend_data': self.legend_data,
            'tooltip': self.tooltip,
            'grid': self.grid,
            'color': self.color,
            'options': self.options
        }


class VisualizationEngine:
    """可视化引擎 - 自动生成图表配置"""

    COLOR_PALETTES = {
        'default': ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de',
                    '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc'],
        'business': ['#1890ff', '#52c41a', '#faad14', '#f5222d', '#722ed1',
                     '#13c2c2', '#eb2f96', '#fa8c16', '#2f54eb'],
        'warm': ['#FF6B6B', '#FFE66D', '#4ECDC4', '#95E1D3', '#F38181',
                 '#AA96DA', '#FCBAD3', '#A8D8EA', '#FFD93D'],
    }

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def generate_chart(self, data: List[Dict], plan_dict: Dict,
                       chart_type: str = None) -> Dict:
        """生成图表配置"""
        if chart_type is None:
            chart_type = plan_dict.get('chart_type', 'bar')

        if chart_type == 'line':
            return self._generate_line_chart(data, plan_dict)
        elif chart_type == 'bar':
            return self._generate_bar_chart(data, plan_dict)
        elif chart_type == 'pie':
            return self._generate_pie_chart(data, plan_dict)
        elif chart_type == 'donut':
            return self._generate_donut_chart(data, plan_dict)
        elif chart_type == 'table':
            return self._generate_table_config(data, plan_dict)
        elif chart_type == 'area':
            return self._generate_area_chart(data, plan_dict)
        else:
            return self._generate_bar_chart(data, plan_dict)

    def _generate_bar_chart(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成分组柱状图配置"""
        config = self._init_chart_config('bar', plan_dict)

        x_field = plan_dict.get('x_axis', 'category')
        y_fields = plan_dict.get('y_axis', [])
        metrics_info = plan_dict.get('metrics_info', [])

        if not data:
            return config.to_dict()

        x_data = []
        series_data = {field: [] for field in y_fields}

        for row in data:
            x_val = row.get(x_field, '')
            if x_val not in x_data:
                x_data.append(str(x_val))
            for field in y_fields:
                series_data[field].append(self._safe_number(row.get(field, 0)))

        config.x_axis_data = x_data

        for i, field in enumerate(y_fields):
            metric_name = field
            if metrics_info and i < len(metrics_info):
                metric_name = metrics_info[i].get('name', field)

            config.series.append({
                'name': metric_name,
                'type': 'bar',
                'data': series_data[field],
                'itemStyle': {
                    'color': self.COLOR_PALETTES['business'][i % len(self.COLOR_PALETTES['business'])]
                }
            })
            config.legend_data.append(metric_name)

        config.tooltip = {
            'trigger': 'axis',
            'axisPointer': {'type': 'shadow'}
        }

        if len(y_fields) == 1 and metrics_info:
            unit = metrics_info[0].get('unit', '')
            config.y_axis_config = {
                'type': 'value',
                'name': unit,
                'axisLabel': {'formatter': '{value}'}
            }

        return config.to_dict()

    def _generate_line_chart(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成折线图配置"""
        config = self._init_chart_config('line', plan_dict)

        x_field = plan_dict.get('x_axis', 'period')
        y_fields = plan_dict.get('y_axis', [])
        metrics_info = plan_dict.get('metrics_info', [])

        if not data:
            return config.to_dict()

        x_data = []
        series_data = {field: [] for field in y_fields}

        for row in data:
            x_val = row.get(x_field, '')
            if x_val not in x_data:
                x_data.append(str(x_val))
            for field in y_fields:
                series_data[field].append(self._safe_number(row.get(field, 0)))

        config.x_axis_data = x_data

        for i, field in enumerate(y_fields):
            metric_name = field
            if metrics_info and i < len(metrics_info):
                metric_name = metrics_info[i].get('name', field)

            config.series.append({
                'name': metric_name,
                'type': 'line',
                'data': series_data[field],
                'smooth': True,
                'itemStyle': {
                    'color': self.COLOR_PALETTES['business'][i % len(self.COLOR_PALETTES['business'])]
                },
                'lineStyle': {'width': 2},
                'symbol': 'circle',
                'symbolSize': 6
            })
            config.legend_data.append(metric_name)

        config.tooltip = {
            'trigger': 'axis',
            'axisPointer': {'type': 'line'}
        }

        if len(y_fields) == 1 and metrics_info:
            unit = metrics_info[0].get('unit', '')
            config.y_axis_config = {
                'type': 'value',
                'name': unit,
                'axisLabel': {'formatter': '{value}'}
            }

        return config.to_dict()

    def _generate_area_chart(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成面积图配置"""
        config = self._generate_line_chart(data, plan_dict)

        for series in config.get('series', []):
            series['areaStyle'] = {'opacity': 0.3}

        return config

    def _generate_pie_chart(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成饼图配置"""
        config = self._init_chart_config('pie', plan_dict)

        x_field = plan_dict.get('x_axis', 'category')
        y_fields = plan_dict.get('y_axis', [])
        metrics_info = plan_dict.get('metrics_info', [])

        if not data:
            return config.to_dict()

        primary_metric = y_fields[0] if y_fields else 'value'
        metric_name = metrics_info[0].get('name', primary_metric) if metrics_info else primary_metric

        pie_data = []
        for row in data:
            name = str(row.get(x_field, '未知'))
            value = self._safe_number(row.get(primary_metric, 0))
            pie_data.append({
                'name': name,
                'value': value
            })

        colors = self.COLOR_PALETTES['business']
        config.color = colors[:len(pie_data)] if len(pie_data) <= len(colors) else colors

        config.series.append({
            'name': metric_name,
            'type': 'pie',
            'radius': '60%',
            'center': ['50%', '50%'],
            'data': pie_data,
            'label': {
                'show': True,
                'formatter': '{b}: {d}%'
            },
            'emphasis': {
                'itemStyle': {
                    'shadowBlur': 10,
                    'shadowOffsetX': 0,
                    'shadowColor': 'rgba(0, 0, 0, 0.5)'
                }
            }
        })

        config.legend_data = [item['name'] for item in pie_data]
        config.tooltip = {
            'trigger': 'item',
            'formatter': '{b}: {c} ({d}%)'
        }

        return config.to_dict()

    def _generate_donut_chart(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成环形图配置"""
        config = self._generate_pie_chart(data, plan_dict)
        for series in config.get('series', []):
            series['radius'] = ['40%', '60%']
        return config

    def _generate_table_config(self, data: List[Dict], plan_dict: Dict) -> Dict:
        """生成表格配置"""
        config = self._init_chart_config('table', plan_dict)

        columns = []
        if data:
            columns = list(data[0].keys())

        config.options = {
            'columns': columns,
            'data': data,
            'pagination': len(data) > 20,
            'pageSize': 20
        }

        return config.to_dict()

    def _init_chart_config(self, chart_type: str, plan_dict: Dict) -> ChartConfig:
        """初始化图表配置"""
        config = ChartConfig()
        config.chart_type = chart_type

        metrics_info = plan_dict.get('metrics_info', [])
        dims_info = plan_dict.get('dimensions_info', [])

        metric_names = [m.get('name', '') for m in metrics_info]
        dim_names = [d.get('name', '') for d in dims_info]

        if metric_names and dim_names:
            config.title = f"{'/'.join(metric_names)}按{'/'.join(dim_names)}分布"
        elif metric_names:
            config.title = '/'.join(metric_names)

        config.grid = {
            'left': '3%',
            'right': '4%',
            'bottom': '3%',
            'containLabel': True
        }

        return config

    def recommend_chart_type(self, data: List[Dict], plan_dict: Dict) -> str:
        """智能推荐图表类型"""
        dims_info = plan_dict.get('dimensions_info', [])
        metrics_info = plan_dict.get('metrics_info', [])
        intent = plan_dict.get('intent', 'query')

        if intent == 'query_proportion':
            return 'pie'

        if intent == 'query_trend' or intent == 'query_comparison':
            if any(d.get('code') == 'date' for d in dims_info):
                return 'line'

        if any(d.get('code') == 'date' for d in dims_info):
            return 'line'

        if len(dims_info) == 1 and len(data) <= 10:
            if intent == 'query_proportion' or intent == 'query':
                if len(data) <= 8:
                    return 'pie'

        if len(dims_info) == 2:
            return 'bar'

        if len(metrics_info) > 1 and any(d.get('code') == 'date' for d in dims_info):
            return 'line'

        return 'bar'

    def _safe_number(self, value) -> float:
        """安全转换为数字"""
        try:
            return float(value) if value is not None else 0
        except (ValueError, TypeError):
            return 0


visualization_engine = VisualizationEngine()
