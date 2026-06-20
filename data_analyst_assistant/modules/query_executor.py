"""
查询与计算引擎适配器
支持SQL执行、结果缓存、统计计算
"""
import hashlib
import json
import time
from typing import Dict, List, Optional, Any
from utils.database import execute_query, execute_query_pandas


class QueryResult:
    """查询结果封装"""

    def __init__(self):
        self.success = False
        self.data: List[Dict] = []
        self.columns: List[str] = []
        self.row_count = 0
        self.error: Optional[str] = None
        self.execution_time: float = 0.0
        self.from_cache = False
        self.sql = ''

    def to_dict(self) -> Dict:
        return {
            'success': self.success,
            'data': self.data,
            'columns': self.columns,
            'row_count': self.row_count,
            'error': self.error,
            'execution_time': self.execution_time,
            'from_cache': self.from_cache,
            'sql': self.sql
        }

    def to_pandas(self):
        import pandas as pd
        return pd.DataFrame(self.data)


class QueryExecutor:
    """SQL查询执行器"""

    _instance = None
    _cache = {}
    _cache_ttl = 1800

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def execute(self, sql: str, use_cache: bool = True) -> QueryResult:
        """执行SQL查询"""
        result = QueryResult()
        result.sql = sql

        cache_key = self._get_cache_key(sql)

        if use_cache and cache_key in self._cache:
            cached = self._cache[cache_key]
            if time.time() - cached['timestamp'] < self._cache_ttl:
                result.success = True
                result.data = cached['data']
                result.columns = cached['columns']
                result.row_count = len(cached['data'])
                result.from_cache = True
                result.execution_time = 0
                return result

        start_time = time.time()

        try:
            data = execute_query(sql)
            result.success = True
            result.data = data
            result.row_count = len(data)
            if data:
                result.columns = list(data[0].keys())

            if use_cache and result.success:
                self._cache[cache_key] = {
                    'data': data,
                    'columns': result.columns,
                    'timestamp': time.time()
                }

        except Exception as e:
            result.success = False
            result.error = str(e)

        result.execution_time = time.time() - start_time

        return result

    def execute_with_yoy(self, sql: str, yoy_sql: str) -> Dict:
        """执行同比查询"""
        current_result = self.execute(sql)
        prev_result = self.execute(yoy_sql)

        return {
            'current': current_result.to_dict(),
            'previous': prev_result.to_dict(),
            'yoy_calculated': current_result.success and prev_result.success
        }

    def _get_cache_key(self, sql: str) -> str:
        """生成缓存键"""
        return hashlib.md5(sql.encode('utf-8')).hexdigest()

    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()

    def invalidate_table_cache(self, table_name: str):
        """失效指定表的缓存"""
        keys_to_remove = []
        for key in self._cache:
            if table_name.lower() in key.lower():
                keys_to_remove.append(key)
        for key in keys_to_remove:
            del self._cache[key]


class StatisticsCalculator:
    """统计计算引擎 - 提供SQL之外的高级统计功能"""

    @staticmethod
    def calculate_growth_rate(current: float, previous: float) -> Optional[float]:
        """计算增长率"""
        if previous == 0 or previous is None or current is None:
            return None
        return ((current - previous) / previous) * 100

    @staticmethod
    def calculate_percentage(value: float, total: float) -> Optional[float]:
        """计算占比"""
        if total == 0 or total is None or value is None:
            return None
        return (value / total) * 100

    @staticmethod
    def calculate_rank(values: List[float], value: float, ascending: bool = False) -> Optional[int]:
        """计算排名"""
        if not values or value is None:
            return None
        sorted_vals = sorted(values, reverse=not ascending)
        try:
            return sorted_vals.index(value) + 1
        except ValueError:
            return None

    @staticmethod
    def detect_outliers(data: List[float], threshold: float = 2.0) -> List[int]:
        """检测异常值（基于Z-score）"""
        import numpy as np
        if len(data) < 3:
            return []

        arr = np.array(data)
        mean = np.mean(arr)
        std = np.std(arr)

        if std == 0:
            return []

        z_scores = np.abs((arr - mean) / std)
        outliers = [i for i, z in enumerate(z_scores) if z > threshold]
        return outliers

    @staticmethod
    def calculate_moving_average(data: List[float], window: int = 3) -> List[float]:
        """计算移动平均"""
        import numpy as np
        if len(data) < window:
            return data
        return list(np.convolve(data, np.ones(window) / window, mode='valid'))

    @staticmethod
    def perform_ttest(group1: List[float], group2: List[float]) -> Dict:
        """执行t检验"""
        try:
            from scipy import stats
            t_stat, p_value = stats.ttest_ind(group1, group2, equal_var=False)
            return {
                't_statistic': float(t_stat),
                'p_value': float(p_value),
                'significant': p_value < 0.05
            }
        except ImportError:
            return {'error': 'scipy not available'}


query_executor = QueryExecutor()
statistics_calculator = StatisticsCalculator()
