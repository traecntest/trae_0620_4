"""
分析计划生成器
将NLU结果映射为查询计划、统计方法与可视化类型
生成可执行的SQL查询
"""
import re
from typing import Dict, List, Optional
from modules.nlu_engine import NLUResult
from modules.metadata_service import metadata_service


class AnalysisPlan:
    """分析计划"""

    def __init__(self):
        self.tables: List[str] = []
        self.joins: List[Dict] = []
        self.select_fields: List[str] = []
        self.group_by_fields: List[str] = []
        self.where_conditions: List[str] = []
        self.having_conditions: List[str] = []
        self.order_by: List[str] = []
        self.limit: Optional[int] = None
        self.sql: str = ''
        self.chart_type: str = 'bar'
        self.x_axis: Optional[str] = None
        self.y_axis: List[str] = []
        self.legend: List[str] = []
        self.metrics_info: List[Dict] = []
        self.dimensions_info: List[Dict] = []

    def to_dict(self) -> Dict:
        return {
            'tables': self.tables,
            'joins': self.joins,
            'select_fields': self.select_fields,
            'group_by_fields': self.group_by_fields,
            'where_conditions': self.where_conditions,
            'order_by': self.order_by,
            'limit': self.limit,
            'sql': self.sql,
            'chart_type': self.chart_type,
            'x_axis': self.x_axis,
            'y_axis': self.y_axis,
            'legend': self.legend,
            'metrics_info': self.metrics_info,
            'dimensions_info': self.dimensions_info
        }


class QueryPlanner:
    """查询计划生成器"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def generate_plan(self, nlu_result: NLUResult) -> AnalysisPlan:
        """生成分析计划"""
        plan = AnalysisPlan()

        plan.metrics_info = nlu_result.metrics
        plan.dimensions_info = nlu_result.dimensions

        self._determine_tables(plan, nlu_result)
        self._build_joins(plan)
        self._build_select(plan, nlu_result)
        self._build_where(plan, nlu_result)
        self._build_group_by(plan, nlu_result)
        self._build_order_by(plan, nlu_result)
        self._build_limit(plan, nlu_result)
        self._determine_chart_type(plan, nlu_result)

        plan.sql = self._generate_sql(plan)

        return plan

    def _determine_tables(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """确定需要查询的表，确保fact_sales始终为第一个元素"""
        fact_table = 'fact_sales'
        dim_tables = set()

        for dim in nlu_result.dimensions:
            dim_code = dim.get('code', '')
            if dim_code == 'date':
                dim_tables.add('dim_date')
            elif dim_code == 'region':
                dim_tables.add('dim_region')
            elif dim_code == 'product':
                dim_tables.add('dim_product')
            elif dim_code == 'customer':
                dim_tables.add('dim_customer')

        for f in nlu_result.filters:
            dim_code = f.get('dimension', '')
            if dim_code == 'region':
                dim_tables.add('dim_region')
            elif dim_code == 'product':
                dim_tables.add('dim_product')
            elif dim_code == 'customer':
                dim_tables.add('dim_customer')
            elif dim_code == 'date':
                dim_tables.add('dim_date')

        if nlu_result.time_range:
            dim_tables.add('dim_date')

        ordered_tables = [fact_table] + sorted(dim_tables)
        plan.tables = ordered_tables

    def _build_joins(self, plan: AnalysisPlan):
        """构建JOIN条件"""
        if len(plan.tables) <= 1:
            return

        joins = metadata_service.find_join_path(plan.tables)
        plan.joins = joins

    def _build_select(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """构建SELECT字段"""
        select_fields = []

        for dim in nlu_result.dimensions:
            dim_code = dim.get('code', '')
            granularity = dim.get('granularity', 'default')

            if dim_code == 'date':
                date_expr = self._get_date_expression(granularity)
                select_fields.append(f"{date_expr} AS period")
            elif dim_code == 'region':
                region_field = self._get_region_field(granularity)
                select_fields.append(f"dr.{region_field} AS region_name")
            elif dim_code == 'product':
                product_field = self._get_product_field(granularity)
                select_fields.append(f"dp.{product_field} AS product_name")
            elif dim_code == 'customer':
                customer_field = self._get_customer_field(granularity)
                select_fields.append(f"dc.{customer_field} AS customer_name")
            elif dim_code == 'channel':
                select_fields.append("fs.sales_channel AS channel")

        for metric in nlu_result.metrics:
            metric_code = metric.get('code', '')
            metric_expr = self._get_metric_expression(metric_code)
            metric_alias = metric.get('name', metric_code)
            select_fields.append(f"{metric_expr} AS {self._safe_alias(metric_alias)}")

        plan.select_fields = select_fields

    def _get_date_expression(self, granularity: str) -> str:
        """获取时间维度的SQL表达式"""
        expr_map = {
            'year': "dd.year::text || '年'",
            'quarter': "dd.year::text || 'Q' || dd.quarter",
            'month': "dd.year::text || '-' || LPAD(dd.month::text, 2, '0')",
            'week': "dd.year::text || '第' || dd.week || '周'",
            'day': "dd.date::text"
        }
        return expr_map.get(granularity, "dd.date::text")

    def _get_region_field(self, granularity: str) -> str:
        """获取地区维度字段"""
        field_map = {
            'region': 'region_name',
            'province': 'province',
            'city': 'city',
            'default': 'city'
        }
        return field_map.get(granularity, 'city')

    def _get_product_field(self, granularity: str) -> str:
        """获取产品维度字段"""
        field_map = {
            'category': 'category',
            'sub_category': 'sub_category',
            'brand': 'brand',
            'default': 'category'
        }
        return field_map.get(granularity, 'category')

    def _get_customer_field(self, granularity: str) -> str:
        """获取客户维度字段"""
        field_map = {
            'customer_type': 'customer_type',
            'level': 'level',
            'gender': 'gender',
            'age_group': 'age_group',
            'default': 'customer_type'
        }
        return field_map.get(granularity, 'customer_type')

    def _get_metric_expression(self, metric_code: str) -> str:
        """获取指标的SQL表达式"""
        metric = metadata_service.get_metric(metric_code)
        if metric:
            formula = metric['formula']
            formula = formula.replace('fact_sales.', 'fs.')
            formula = formula.replace('dim_', '')
            return formula

        metric_map = {
            'sales_amount': 'SUM(fs.amount)',
            'sales_quantity': 'SUM(fs.quantity)',
            'profit_amount': 'SUM(fs.profit)',
            'profit_rate': 'SUM(fs.profit) / NULLIF(SUM(fs.amount), 0) * 100',
            'avg_price': 'AVG(fs.unit_price)',
            'order_count': 'COUNT(DISTINCT fs.order_no)',
            'customer_count': 'COUNT(DISTINCT fs.customer_id)',
            'discount_amount': 'SUM(fs.discount)',
        }
        return metric_map.get(metric_code, 'SUM(fs.amount)')

    def _safe_alias(self, name: str) -> str:
        """生成安全的别名"""
        return re.sub(r'[^a-zA-Z0-9_]', '_', name)

    def _build_where(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """构建WHERE条件"""
        conditions = []

        if nlu_result.time_range:
            date_condition = self._build_time_condition(nlu_result.time_range)
            if date_condition:
                conditions.append(date_condition)

        for f in nlu_result.filters:
            condition = self._build_filter_condition(f)
            if condition:
                conditions.append(condition)

        plan.where_conditions = conditions

    def _build_time_condition(self, time_range: Dict) -> Optional[str]:
        """构建时间过滤条件"""
        start = time_range.get('start_date')
        end = time_range.get('end_date')
        if start and end:
            return f"dd.date BETWEEN '{start}' AND '{end}'"
        return None

    def _build_filter_condition(self, filter_item: Dict) -> Optional[str]:
        """构建过滤条件"""
        dimension = filter_item.get('dimension', '')
        operator = filter_item.get('operator', '=')
        value = filter_item.get('value', '')

        if not value:
            return None

        if dimension == 'region':
            return f"(dr.region_name LIKE '%{value}%' OR dr.province LIKE '%{value}%' OR dr.city LIKE '%{value}%')"
        elif dimension == 'product':
            return f"(dp.category LIKE '%{value}%' OR dp.sub_category LIKE '%{value}%' OR dp.brand LIKE '%{value}%')"
        elif dimension == 'customer':
            return f"(dc.customer_type LIKE '%{value}%' OR dc.level LIKE '%{value}%')"
        elif dimension == 'channel':
            return f"fs.sales_channel = '{value}'"

        return None

    def _build_group_by(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """构建GROUP BY"""
        group_by = []

        for i, dim in enumerate(nlu_result.dimensions):
            group_by.append(str(i + 1))

        plan.group_by_fields = group_by

    def _build_order_by(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """构建ORDER BY"""
        order_by = []

        if nlu_result.dimensions and any(d.get('code') == 'date' for d in nlu_result.dimensions):
            order_by.append("period ASC")

        if nlu_result.sort_order:
            if nlu_result.metrics:
                metric_name = nlu_result.metrics[0].get('name', '销售额')
                order_by.append(f"{self._safe_alias(metric_name)} {nlu_result.sort_order.upper()}")
        elif not nlu_result.dimensions or not any(d.get('code') == 'date' for d in nlu_result.dimensions):
            if nlu_result.metrics:
                metric_name = nlu_result.metrics[0].get('name', '销售额')
                order_by.append(f"{self._safe_alias(metric_name)} DESC")

        plan.order_by = order_by

    def _build_limit(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """构建LIMIT"""
        if nlu_result.limit:
            plan.limit = nlu_result.limit
        elif nlu_result.intent == 'query_ranking':
            plan.limit = 10

    def _determine_chart_type(self, plan: AnalysisPlan, nlu_result: NLUResult):
        """确定图表类型"""
        if nlu_result.chart_type:
            plan.chart_type = nlu_result.chart_type
        elif nlu_result.intent == 'query_proportion':
            plan.chart_type = 'pie'
        elif any(d.get('code') == 'date' for d in nlu_result.dimensions):
            plan.chart_type = 'line'
        elif len(nlu_result.dimensions) == 2:
            plan.chart_type = 'bar'
        elif nlu_result.intent == 'query_ranking':
            plan.chart_type = 'bar'
        else:
            plan.chart_type = 'bar'

        if nlu_result.dimensions:
            first_dim = nlu_result.dimensions[0]
            dim_code = first_dim.get('code', '')
            if dim_code == 'date':
                plan.x_axis = 'period'
            elif dim_code == 'region':
                plan.x_axis = 'region_name'
            elif dim_code == 'product':
                plan.x_axis = 'product_name'
            elif dim_code == 'customer':
                plan.x_axis = 'customer_name'
            elif dim_code == 'channel':
                plan.x_axis = 'channel'
            else:
                plan.x_axis = 'category'

        if nlu_result.metrics:
            plan.y_axis = [m.get('name', m.get('code', '')) for m in nlu_result.metrics]

    def _generate_sql(self, plan: AnalysisPlan) -> str:
        """生成最终SQL"""
        sql_parts = []

        select_clause = "SELECT " + ", ".join(plan.select_fields)
        sql_parts.append(select_clause)

        sql_parts.append("FROM fact_sales fs")

        for join in plan.joins:
            target = join['target_table']
            if target == 'fact_sales':
                continue
            alias = self._get_table_alias(target)
            join_clause = (
                f"JOIN {target} {alias} "
                f"ON fs.{join['source_column']} = {alias}.{join['target_column']}"
            )
            sql_parts.append(join_clause)

        if 'dim_date' in plan.tables:
            has_date_join = any(
                j.get('target_table') == 'dim_date'
                for j in plan.joins
                if j.get('target_table') != 'fact_sales'
            )
            if not has_date_join:
                sql_parts.append("JOIN dim_date dd ON fs.date_id = dd.date_id")

        if plan.where_conditions:
            where_clause = "WHERE " + " AND ".join(plan.where_conditions)
            sql_parts.append(where_clause)

        if plan.group_by_fields:
            group_clause = "GROUP BY " + ", ".join(plan.group_by_fields)
            sql_parts.append(group_clause)

        if plan.order_by:
            order_clause = "ORDER BY " + ", ".join(plan.order_by)
            sql_parts.append(order_clause)

        if plan.limit:
            sql_parts.append(f"LIMIT {plan.limit}")

        return "\n".join(sql_parts)

    def _get_table_alias(self, table_name: str) -> str:
        """获取表别名"""
        alias_map = {
            'fact_sales': 'fs',
            'dim_date': 'dd',
            'dim_region': 'dr',
            'dim_product': 'dp',
            'dim_customer': 'dc',
        }
        return alias_map.get(table_name, table_name)

    def generate_yoy_query(self, base_sql: str, nlu_result: NLUResult) -> str:
        """生成同比查询（上一年同期）"""
        if not nlu_result.time_range:
            return base_sql

        from datetime import date, timedelta
        start = date.fromisoformat(nlu_result.time_range['start_date'])
        end = date.fromisoformat(nlu_result.time_range['end_date'])

        prev_start = date(start.year - 1, start.month, start.day)
        prev_end = date(end.year - 1, end.month, end.day)

        yoy_sql = base_sql.replace(
            f"BETWEEN '{start.isoformat()}' AND '{end.isoformat()}'",
            f"BETWEEN '{prev_start.isoformat()}' AND '{prev_end.isoformat()}'"
        )

        return yoy_sql


query_planner = QueryPlanner()
