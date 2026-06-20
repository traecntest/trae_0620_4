"""
语义解析与上下文管理模块
维护对话状态、消歧与历史引用
"""
import uuid
import json
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from modules.nlu_engine import NLUResult


class ConversationContext:
    """会话上下文"""

    def __init__(self, session_id: str = None):
        self.session_id = session_id or str(uuid.uuid4())
        self.history: List[Dict] = []
        self.current_state: Dict = {}
        self.slots: Dict = {}
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.turn_count = 0

    def add_turn(self, user_query: str, nlu_result: NLUResult, response: Dict):
        """添加一轮对话"""
        self.turn_count += 1
        self.updated_at = datetime.now()

        self.history.append({
            'turn': self.turn_count,
            'role': 'user',
            'content': user_query,
            'nlu_result': nlu_result.to_dict(),
            'timestamp': datetime.now().isoformat()
        })

        self.history.append({
            'turn': self.turn_count,
            'role': 'assistant',
            'content': response.get('answer', ''),
            'sql': response.get('sql'),
            'chart_config': response.get('chart_config'),
            'result_data': response.get('result_data'),
            'timestamp': datetime.now().isoformat()
        })

        self._update_slots(nlu_result)
        self._update_state(nlu_result, response)

    def _update_slots(self, nlu_result: NLUResult):
        """更新槽位信息"""
        if nlu_result.metrics:
            self.slots['metrics'] = nlu_result.metrics
        if nlu_result.dimensions:
            self.slots['dimensions'] = nlu_result.dimensions
        if nlu_result.time_range:
            self.slots['time_range'] = nlu_result.time_range
        if nlu_result.filters:
            self.slots['filters'] = nlu_result.filters

    def _update_state(self, nlu_result: NLUResult, response: Dict):
        """更新当前状态"""
        self.current_state = {
            'last_intent': nlu_result.intent,
            'last_metrics': nlu_result.metrics,
            'last_dimensions': nlu_result.dimensions,
            'last_time_range': nlu_result.time_range,
            'last_filters': nlu_result.filters,
            'last_chart_type': nlu_result.chart_type,
            'last_sql': response.get('sql'),
            'last_result_count': len(response.get('result_data', [])) if response.get('result_data') else 0
        }

    def get_last_nlu(self) -> Optional[Dict]:
        """获取上一轮的NLU结果"""
        for item in reversed(self.history):
            if item['role'] == 'user' and 'nlu_result' in item:
                return item['nlu_result']
        return None

    def get_slot(self, key: str, default=None):
        """获取槽位值"""
        return self.slots.get(key, default)

    def set_slot(self, key: str, value):
        """设置槽位值"""
        self.slots[key] = value

    def get_recent_history(self, turns: int = 5) -> List[Dict]:
        """获取最近N轮对话"""
        user_turns = [h for h in self.history if h['role'] == 'user']
        recent = user_turns[-turns:]
        result = []
        for turn in recent:
            result.append({'role': 'user', 'content': turn['content']})
            for h in self.history:
                if h['role'] == 'assistant' and h['turn'] == turn['turn']:
                    result.append({'role': 'assistant', 'content': h['content']})
                    break
        return result

    def to_dict(self) -> Dict:
        return {
            'session_id': self.session_id,
            'turn_count': self.turn_count,
            'slots': self.slots,
            'current_state': self.current_state,
            'history': self.history,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


class ContextManager:
    """上下文管理器"""

    _instance = None
    _contexts: Dict[str, ConversationContext] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_context(self, session_id: str = None) -> ConversationContext:
        """获取或创建会话上下文"""
        if session_id is None:
            ctx = ConversationContext()
            self._contexts[ctx.session_id] = ctx
            return ctx

        if session_id not in self._contexts:
            self._contexts[session_id] = ConversationContext(session_id)
        return self._contexts[session_id]

    def save_context(self, context: ConversationContext):
        """保存上下文"""
        self._contexts[context.session_id] = context

    def clear_context(self, session_id: str):
        """清除会话上下文"""
        if session_id in self._contexts:
            del self._contexts[session_id]

    def cleanup_expired(self, ttl_seconds: int = 3600):
        """清理过期会话"""
        now = datetime.now()
        expired = []
        for sid, ctx in self._contexts.items():
            if (now - ctx.updated_at).total_seconds() > ttl_seconds:
                expired.append(sid)
        for sid in expired:
            del self._contexts[sid]
        return len(expired)


class ContextResolver:
    """上下文解析器 - 处理指代消解和省略补全"""

    def __init__(self):
        self.context_manager = ContextManager()

    def resolve(self, query: str, nlu_result: NLUResult, session_id: str = None) -> NLUResult:
        """
        解析上下文，补全省略信息
        处理："它"、"这个"、"再按城市分组"、"换成折线图"等
        """
        context = self.context_manager.get_context(session_id)
        last_nlu = context.get_last_nlu()

        if last_nlu is None:
            return nlu_result

        if not nlu_result.metrics and last_nlu.get('metrics'):
            nlu_result.metrics = last_nlu['metrics']

        if not nlu_result.time_range and last_nlu.get('time_range'):
            nlu_result.time_range = last_nlu['time_range']

        if not nlu_result.filters and last_nlu.get('filters'):
            nlu_result.filters = last_nlu['filters']

        nlu_result = self._resolve_special_commands(query, nlu_result, last_nlu)
        nlu_result = self._resolve_pronouns(query, nlu_result, last_nlu)

        return nlu_result

    def _resolve_special_commands(self, query: str, nlu_result: NLUResult, last_nlu: Dict) -> NLUResult:
        """解析特殊指令"""
        query_lower = query.lower()

        if re.search(r'(按.*(分组|维度|分)|group by|分组)', query_lower):
            pass

        if re.search(r'(换成|改为|改成|用).*(图|chart)', query_lower):
            chart_type = self._extract_chart_from_query(query_lower)
            if chart_type:
                nlu_result.chart_type = chart_type

        if re.search(r'(加上|增加|添加).*过滤', query_lower):
            if last_nlu.get('filters'):
                nlu_result.filters = last_nlu['filters'] + (nlu_result.filters or [])

        if re.search(r'(同比|与去年|与上期|比较|对比)', query_lower):
            if last_nlu.get('time_range') and not nlu_result.time_range:
                nlu_result.time_range = last_nlu['time_range']
            nlu_result.intent = 'query_trend'

        return nlu_result

    def _resolve_pronouns(self, query: str, nlu_result: NLUResult, last_nlu: Dict) -> NLUResult:
        """解析代词指代"""
        pronouns = ['它', '这个', '这些', '那个', '那些', '此', '该']
        has_pronoun = any(p in query for p in pronouns)

        if has_pronoun:
            if not nlu_result.metrics and last_nlu.get('metrics'):
                nlu_result.metrics = last_nlu['metrics']
            if not nlu_result.dimensions and last_nlu.get('dimensions'):
                nlu_result.dimensions = last_nlu['dimensions']

        return nlu_result

    def _extract_chart_from_query(self, query: str) -> Optional[str]:
        """从查询中提取图表类型"""
        chart_map = {
            '柱状图': 'bar', '柱图': 'bar', '条形图': 'bar', 'bar': 'bar',
            '折线图': 'line', '折线': 'line', '趋势图': 'line', 'line': 'line',
            '饼图': 'pie', '饼状图': 'pie', 'pie': 'pie',
            '环形图': 'donut', '环图': 'donut',
            '热力图': 'heatmap', '热图': 'heatmap',
            '散点图': 'scatter', '散点': 'scatter',
            '面积图': 'area', '面积': 'area',
            '表格': 'table', '列表': 'table',
        }
        for key, value in chart_map.items():
            if key in query:
                return value
        return None


import re

context_manager = ContextManager()
context_resolver = ContextResolver()
