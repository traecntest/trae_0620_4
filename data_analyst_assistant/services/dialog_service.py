"""
对话管理服务
编排整个分析流程：NLU解析 -> 上下文补全 -> 查询计划 -> SQL执行 -> 可视化 -> 洞察生成
"""
from typing import Dict, Optional
from modules.nlu_engine import nlu_engine
from modules.context_manager import context_manager, context_resolver
from modules.query_planner import query_planner
from modules.query_executor import query_executor
from modules.visualization_engine import visualization_engine
from modules.insight_generator import insight_generator
from modules.metadata_service import metadata_service


class DialogService:
    """对话服务 - 编排整个分析流程"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def process_query(self, query: str, session_id: str = None) -> Dict:
        """处理用户查询的完整流程"""
        result = {
            'success': False,
            'query': query,
            'session_id': '',
            'nlu_result': None,
            'analysis_plan': None,
            'sql': '',
            'query_result': None,
            'chart_config': None,
            'insights': None,
            'answer': '',
            'error': None
        }

        try:
            context = context_manager.get_context(session_id)
            result['session_id'] = context.session_id

            nlu_result = nlu_engine.parse(query)
            nlu_result = context_resolver.resolve(query, nlu_result, context.session_id)
            result['nlu_result'] = nlu_result.to_dict()

            plan = query_planner.generate_plan(nlu_result)
            result['analysis_plan'] = plan.to_dict()
            result['sql'] = plan.sql

            query_result = query_executor.execute(plan.sql)
            result['query_result'] = query_result.to_dict()

            if not query_result.success:
                result['error'] = query_result.error
                result['answer'] = f"查询执行失败：{query_result.error}"
                return result

            chart_type = nlu_result.chart_type or plan.chart_type
            chart_config = visualization_engine.generate_chart(
                query_result.data, plan.to_dict(), chart_type
            )
            result['chart_config'] = chart_config

            yoy_data = None
            if nlu_result.intent in ['query_trend', 'query_comparison']:
                yoy_sql = query_planner.generate_yoy_query(plan.sql, nlu_result)
                yoy_result = query_executor.execute(yoy_sql)
                yoy_data = {
                    'current': query_result.to_dict(),
                    'previous': yoy_result.to_dict(),
                    'yoy_calculated': yoy_result.success
                }

            insights = insight_generator.generate_insights(
                query_result.data, plan.to_dict(), yoy_data
            )
            result['insights'] = insights

            answer = insight_generator.generate_narrative(insights)
            result['answer'] = answer

            response_data = {
                'answer': answer,
                'sql': plan.sql,
                'chart_config': chart_config,
                'result_data': query_result.data
            }
            context.add_turn(query, nlu_result, response_data)
            context_manager.save_context(context)

            result['success'] = True

        except Exception as e:
            import traceback
            result['error'] = str(e)
            result['answer'] = f"处理查询时发生错误：{str(e)}"
            result['traceback'] = traceback.format_exc()

        return result

    def get_session(self, session_id: str) -> Optional[Dict]:
        """获取会话信息"""
        try:
            context = context_manager.get_context(session_id)
            return context.to_dict()
        except Exception:
            return None

    def clear_session(self, session_id: str) -> bool:
        """清除会话"""
        try:
            context_manager.clear_context(session_id)
            return True
        except Exception:
            return False

    def get_history(self, session_id: str) -> list:
        """获取对话历史"""
        try:
            context = context_manager.get_context(session_id)
            return context.get_recent_history(10)
        except Exception:
            return []

    def get_metadata_info(self) -> Dict:
        """获取元数据信息"""
        return {
            'tables': list(metadata_service.get_all_tables().keys()),
            'metrics': list(metadata_service.get_all_metrics().keys()),
            'dimensions': list(metadata_service.get_all_dimensions().keys()),
            'schema_description': metadata_service.generate_schema_description()
        }


dialog_service = DialogService()
