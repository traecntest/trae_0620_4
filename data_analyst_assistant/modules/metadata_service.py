"""
元数据感知层
提供表结构、业务术语、指标维度定义等元数据服务
"""
from typing import List, Dict, Optional
from utils.database import execute_query


class MetadataService:
    """元数据服务 - 管理数据字典、业务术语、表关系等"""

    _instance = None
    _cache = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_metadata()
        return cls._instance

    def _load_metadata(self):
        """加载所有元数据到内存缓存"""
        try:
            self._cache['tables'] = self._load_tables()
            self._cache['columns'] = self._load_columns()
            self._cache['metrics'] = self._load_metrics()
            self._cache['dimensions'] = self._load_dimensions()
            self._cache['relations'] = self._load_relations()
        except Exception as e:
            print(f"加载元数据时出错: {e}")
            self._cache = {
                'tables': {},
                'columns': {},
                'metrics': {},
                'dimensions': {},
                'relations': []
            }

    def _load_tables(self) -> Dict[str, Dict]:
        rows = execute_query("SELECT * FROM meta_tables")
        return {row['table_name']: row for row in rows}

    def _load_columns(self) -> Dict[str, List[Dict]]:
        rows = execute_query("SELECT * FROM meta_columns ORDER BY table_name, id")
        result = {}
        for row in rows:
            tbl = row['table_name']
            if tbl not in result:
                result[tbl] = []
            result[tbl].append(row)
        return result

    def _load_metrics(self) -> Dict[str, Dict]:
        rows = execute_query("SELECT * FROM meta_metrics")
        return {row['metric_code']: row for row in rows}

    def _load_dimensions(self) -> Dict[str, Dict]:
        rows = execute_query("SELECT * FROM meta_dimensions")
        return {row['dimension_code']: row for row in rows}

    def _load_relations(self) -> List[Dict]:
        return execute_query("SELECT * FROM meta_table_relations")

    def refresh(self):
        """刷新元数据缓存"""
        self._load_metadata()

    def get_all_tables(self) -> Dict[str, Dict]:
        return self._cache.get('tables', {})

    def get_fact_tables(self) -> Dict[str, Dict]:
        return {
            name: info for name, info in self._cache.get('tables', {}).items()
            if info.get('is_fact_table')
        }

    def get_dimension_tables(self) -> Dict[str, Dict]:
        return {
            name: info for name, info in self._cache.get('tables', {}).items()
            if not info.get('is_fact_table')
        }

    def get_table_info(self, table_name: str) -> Optional[Dict]:
        return self._cache.get('tables', {}).get(table_name)

    def get_table_columns(self, table_name: str) -> List[Dict]:
        return self._cache.get('columns', {}).get(table_name, [])

    def get_metric_columns(self, table_name: str) -> List[Dict]:
        return [
            col for col in self._cache.get('columns', {}).get(table_name, [])
            if col.get('is_metric')
        ]

    def get_dimension_columns(self, table_name: str) -> List[Dict]:
        return [
            col for col in self._cache.get('columns', {}).get(table_name, [])
            if col.get('is_dimension')
        ]

    def get_all_metrics(self) -> Dict[str, Dict]:
        return self._cache.get('metrics', {})

    def get_metric(self, metric_code: str) -> Optional[Dict]:
        return self._cache.get('metrics', {}).get(metric_code)

    def get_all_dimensions(self) -> Dict[str, Dict]:
        return self._cache.get('dimensions', {})

    def get_dimension(self, dim_code: str) -> Optional[Dict]:
        return self._cache.get('dimensions', {}).get(dim_code)

    def get_table_relations(self) -> List[Dict]:
        return self._cache.get('relations', [])

    def find_join_path(self, tables: List[str]) -> List[Dict]:
        """查找多表之间的关联路径"""
        relations = self._cache.get('relations', [])
        table_set = set(tables)
        path = []
        used_tables = set()

        if tables:
            used_tables.add(tables[0])

        while used_tables != table_set and len(path) < len(tables) - 1:
            found = False
            for rel in relations:
                src = rel['source_table']
                tgt = rel['target_table']
                if src in used_tables and tgt in table_set and tgt not in used_tables:
                    path.append(rel)
                    used_tables.add(tgt)
                    found = True
                elif tgt in used_tables and src in table_set and src not in used_tables:
                    path.append({
                        'source_table': tgt,
                        'source_column': rel['target_column'],
                        'target_table': src,
                        'target_column': rel['source_column'],
                        'relation_type': rel['relation_type']
                    })
                    used_tables.add(src)
                    found = True
            if not found:
                break

        return path

    def search_metric_by_name(self, keyword: str) -> List[Dict]:
        """通过关键词搜索指标（支持同义词匹配）"""
        keyword = keyword.lower()
        results = []
        for code, metric in self._cache.get('metrics', {}).items():
            if keyword in metric['metric_name'].lower():
                results.append(metric)
                continue
            synonyms = metric.get('synonyms') or []
            for syn in synonyms:
                if keyword in syn.lower():
                    results.append(metric)
                    break
        return results

    def search_dimension_by_name(self, keyword: str) -> List[Dict]:
        """通过关键词搜索维度（支持同义词匹配）"""
        keyword = keyword.lower()
        results = []
        for code, dim in self._cache.get('dimensions', {}).items():
            if keyword in dim['dimension_name'].lower():
                results.append(dim)
                continue
            synonyms = dim.get('synonyms') or []
            for syn in synonyms:
                if keyword in syn.lower():
                    results.append(dim)
                    break
        return results

    def generate_schema_description(self) -> str:
        """生成数据库Schema的自然语言描述，供LLM使用"""
        lines = []
        lines.append("数据库Schema描述：")

        for table_name, table_info in self._cache.get('tables', {}).items():
            table_type = "事实表" if table_info.get('is_fact_table') else "维度表"
            lines.append(f"\n【{table_name}】- {table_type}")
            lines.append(f"  说明：{table_info.get('description', '')}")
            lines.append(f"  业务含义：{table_info.get('business_meaning', '')}")
            lines.append("  字段：")

            columns = self._cache.get('columns', {}).get(table_name, [])
            for col in columns:
                col_info = []
                col_info.append(f"    - {col['column_name']} ({col['data_type']})")
                col_info.append(f"：{col.get('description', '')}")
                if col.get('is_metric'):
                    col_info.append(f" [指标，聚合方式：{col.get('aggregation_type', 'sum')}]")
                if col.get('is_dimension'):
                    col_info.append(" [维度]")
                if col.get('is_foreign_key'):
                    col_info.append(f" [外键 -> {col.get('ref_table', '')}.{col.get('ref_column', '')}]")
                lines.append("".join(col_info))

        lines.append("\n业务指标定义：")
        for code, metric in self._cache.get('metrics', {}).items():
            lines.append(f"  - {metric['metric_name']} ({code})")
            lines.append(f"    公式：{metric['formula']}")
            lines.append(f"    单位：{metric.get('unit', '')}")
            if metric.get('synonyms'):
                lines.append(f"    同义词：{', '.join(metric['synonyms'])}")

        lines.append("\n业务维度定义：")
        for code, dim in self._cache.get('dimensions', {}).items():
            lines.append(f"  - {dim['dimension_name']} ({code})")
            lines.append(f"    说明：{dim['description']}")
            if dim.get('synonyms'):
                lines.append(f"    同义词：{', '.join(dim['synonyms'])}")

        return "\n".join(lines)


metadata_service = MetadataService()
