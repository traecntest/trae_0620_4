"""
结果解释与洞察生成模块
用自然语言描述趋势、异常与业务含义
"""
from typing import Dict, List, Optional
import math


class InsightGenerator:
    """洞察生成器 - 自动分析数据并生成自然语言解释"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def generate_insights(self, data: List[Dict], plan_dict: Dict,
                          yoy_data: Dict = None) -> Dict:
        """生成数据洞察"""
        insights = {
            'summary': '',
            'key_findings': [],
            'trend_analysis': '',
            'outliers': [],
            'rankings': [],
            'business_implications': []
        }

        if not data:
            insights['summary'] = '未查询到数据，请检查筛选条件。'
            return insights

        metrics_info = plan_dict.get('metrics_info', [])
        dims_info = plan_dict.get('dimensions_info', [])
        y_fields = plan_dict.get('y_axis', [])
        x_field = plan_dict.get('x_axis', '')

        primary_metric = y_fields[0] if y_fields else 'value'
        metric_name = metrics_info[0].get('name', primary_metric) if metrics_info else primary_metric
        metric_unit = metrics_info[0].get('unit', '') if metrics_info else ''

        insights['summary'] = self._generate_summary(data, x_field, primary_metric,
                                                     metric_name, metric_unit, dims_info)

        key_findings = self._extract_key_findings(data, x_field, primary_metric,
                                                  metric_name, metric_unit)
        insights['key_findings'] = key_findings

        is_time_series = any(d.get('code') == 'date' for d in dims_info)
        if is_time_series:
            insights['trend_analysis'] = self._analyze_trend(data, x_field, primary_metric,
                                                             metric_name, metric_unit)

        outliers = self._detect_outliers(data, x_field, primary_metric, metric_name)
        insights['outliers'] = outliers

        rankings = self._generate_rankings(data, x_field, primary_metric,
                                           metric_name, metric_unit)
        insights['rankings'] = rankings

        biz_implications = self._generate_business_implications(data, x_field, primary_metric,
                                                                metric_name, is_time_series)
        insights['business_implications'] = biz_implications

        if yoy_data and yoy_data.get('yoy_calculated'):
            yoy_insights = self._generate_yoy_insights(yoy_data, primary_metric,
                                                       metric_name, metric_unit)
            insights['key_findings'].extend(yoy_insights)

        return insights

    def _generate_summary(self, data: List[Dict], x_field: str, metric_field: str,
                          metric_name: str, metric_unit: str, dims_info: List) -> str:
        """生成数据摘要"""
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]
        total = sum(values)
        avg = total / len(values) if values else 0
        max_val = max(values) if values else 0
        min_val = min(values) if values else 0

        dim_name = ''
        if dims_info:
            dim_name = dims_info[0].get('name', '')

        parts = []
        parts.append(f"本次查询共返回 {len(data)} 条数据记录。")

        if len(values) > 1:
            formatted_total = self._format_number(total, metric_unit)
            parts.append(f"{metric_name}总计为 {formatted_total}。")

            formatted_avg = self._format_number(avg, metric_unit)
            parts.append(f"平均{metric_name}为 {formatted_avg}。")

            if dim_name:
                max_idx = values.index(max_val)
                max_label = data[max_idx].get(x_field, '')
                min_idx = values.index(min_val)
                min_label = data[min_idx].get(x_field, '')
                formatted_max = self._format_number(max_val, metric_unit)
                formatted_min = self._format_number(min_val, metric_unit)
                parts.append(f"其中最高的是{max_label}，为 {formatted_max}；最低的是{min_label}，为 {formatted_min}。")
        else:
            formatted_val = self._format_number(values[0], metric_unit)
            parts.append(f"{metric_name}为 {formatted_val}。")

        return ''.join(parts)

    def _extract_key_findings(self, data: List[Dict], x_field: str,
                              metric_field: str, metric_name: str,
                              metric_unit: str) -> List[str]:
        """提取关键发现"""
        findings = []
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]

        if len(values) <= 1:
            return findings

        total = sum(values)
        if total > 0:
            top_3_idx = sorted(range(len(values)), key=lambda i: values[i], reverse=True)[:3]
            top_3_total = sum(values[i] for i in top_3_idx)
            top_3_ratio = (top_3_total / total) * 100

            if top_3_ratio > 50:
                top_names = [str(data[i].get(x_field, '')) for i in top_3_idx]
                findings.append(
                    f"头部效应明显，TOP 3（{'、'.join(top_names)}）"
                    f"的{metric_name}占总量的 {top_3_ratio:.1f}%。"
                )

        sorted_values = sorted(values, reverse=True)
        if len(sorted_values) >= 3:
            top_val = sorted_values[0]
            second_val = sorted_values[1]
            if second_val > 0:
                ratio = top_val / second_val
                if ratio > 1.5:
                    top_idx = values.index(top_val)
                    top_name = data[top_idx].get(x_field, '')
                    findings.append(
                        f"{top_name}的{metric_name}遥遥领先，"
                        f"是第二名的 {ratio:.1f} 倍。"
                    )

        if len(values) >= 5:
            mean_val = sum(values) / len(values)
            variance = sum((v - mean_val) ** 2 for v in values) / len(values)
            std_dev = math.sqrt(variance)
            cv = std_dev / mean_val * 100 if mean_val > 0 else 0

            if cv > 50:
                findings.append(
                    f"各分类之间{metric_name}差异较大，"
                    f"离散系数达 {cv:.1f}%，分布不均衡。"
                )
            elif cv < 20:
                findings.append(
                    f"各分类之间{metric_name}分布相对均衡，"
                    f"离散系数仅 {cv:.1f}%。"
                )

        return findings

    def _analyze_trend(self, data: List[Dict], x_field: str,
                       metric_field: str, metric_name: str,
                       metric_unit: str) -> str:
        """分析趋势"""
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]
        labels = [str(row.get(x_field, '')) for row in data]

        if len(values) < 3:
            return ''

        first_half = values[:len(values) // 2]
        second_half = values[len(values) // 2:]

        avg_first = sum(first_half) / len(first_half) if first_half else 0
        avg_second = sum(second_half) / len(second_half) if second_half else 0

        if avg_first > 0:
            change_rate = (avg_second - avg_first) / avg_first * 100

            if abs(change_rate) > 5:
                direction = "上升" if change_rate > 0 else "下降"
                return (
                    f"整体呈现{direction}趋势，"
                    f"后半段平均{metric_name}较前半段"
                    f"{'增长' if change_rate > 0 else '下降'}了 {abs(change_rate):.1f}%。"
                )

        recent_trend = self._detect_recent_trend(values)
        if recent_trend:
            return f"近期{metric_name}{recent_trend}。"

        return "整体趋势相对平稳，波动幅度不大。"

    def _detect_recent_trend(self, values: List[float]) -> str:
        """检测近期趋势"""
        if len(values) < 3:
            return ''

        recent = values[-3:]
        if len(recent) < 3:
            return ''

        if recent[0] < recent[1] < recent[2]:
            return "连续三期上升"
        elif recent[0] > recent[1] > recent[2]:
            return "连续三期下降"

        return ''

    def _detect_outliers(self, data: List[Dict], x_field: str,
                         metric_field: str, metric_name: str) -> List[str]:
        """检测异常值"""
        outliers = []
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]

        if len(values) < 5:
            return outliers

        mean_val = sum(values) / len(values)
        variance = sum((v - mean_val) ** 2 for v in values) / len(values)
        std_dev = math.sqrt(variance)

        if std_dev == 0:
            return outliers

        for i, val in enumerate(values):
            z_score = abs((val - mean_val) / std_dev)
            if z_score > 2:
                label = data[i].get(x_field, '')
                direction = "高于" if val > mean_val else "低于"
                outliers.append(
                    f"{label}的{metric_name}显著{direction}平均水平"
                    f"（Z-Score: {z_score:.2f}），属于异常值。"
                )

        return outliers

    def _generate_rankings(self, data: List[Dict], x_field: str,
                           metric_field: str, metric_name: str,
                           metric_unit: str) -> List[str]:
        """生成排名信息"""
        rankings = []
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]

        if len(values) < 3:
            return rankings

        sorted_indices = sorted(range(len(values)), key=lambda i: values[i], reverse=True)

        top3 = []
        for i in range(min(3, len(sorted_indices))):
            idx = sorted_indices[i]
            name = data[idx].get(x_field, '')
            val = self._format_number(values[idx], metric_unit)
            top3.append(f"{i+1}. {name}（{val}）")

        if top3:
            rankings.append(f"{metric_name}TOP 3：{'；'.join(top3)}。")

        total = sum(values)
        if total > 0 and len(sorted_indices) >= 3:
            first_val = values[sorted_indices[0]]
            last_val = values[sorted_indices[-1]]
            if last_val > 0:
                ratio = first_val / last_val
                first_name = data[sorted_indices[0]].get(x_field, '')
                last_name = data[sorted_indices[-1]].get(x_field, '')
                rankings.append(
                    f"第一名{first_name}是最后一名{last_name}的 {ratio:.1f} 倍。"
                )

        return rankings

    def _generate_business_implications(self, data: List[Dict], x_field: str,
                                        metric_field: str, metric_name: str,
                                        is_time_series: bool) -> List[str]:
        """生成业务启示"""
        implications = []
        values = [self._safe_float(row.get(metric_field, 0)) for row in data]

        if len(values) < 3:
            return implications

        total = sum(values)
        if total > 0:
            sorted_idx = sorted(range(len(values)), key=lambda i: values[i], reverse=True)
            top_idx = sorted_idx[0]
            top_name = data[top_idx].get(x_field, '')
            top_ratio = (values[top_idx] / total) * 100

            if top_ratio > 30:
                implications.append(
                    f"{top_name}是核心贡献者，占比达 {top_ratio:.1f}%，"
                    f"建议重点关注和投入资源，保持其优势地位。"
                )

            if len(sorted_idx) >= 2:
                bottom_idx = sorted_idx[-1]
                bottom_name = data[bottom_idx].get(x_field, '')
                bottom_ratio = (values[bottom_idx] / total) * 100

                if bottom_ratio < 5 and len(values) > 5:
                    implications.append(
                        f"{bottom_name}表现相对较弱，占比仅 {bottom_ratio:.1f}%，"
                        f"建议分析原因，考虑优化策略或资源调整。"
                    )

        if is_time_series and len(values) >= 6:
            recent_growth = self._calculate_recent_growth(values)
            if recent_growth is not None:
                if recent_growth > 10:
                    implications.append(
                        f"近期呈现加速增长态势（近3期增长{recent_growth:.1f}%），"
                        f"建议抓住增长机遇，扩大市场投入。"
                    )
                elif recent_growth < -10:
                    implications.append(
                        f"近期出现明显下滑（近3期下降{abs(recent_growth):.1f}%），"
                        f"需警惕市场风险，建议及时调整策略。"
                    )

        return implications

    def _calculate_recent_growth(self, values: List[float]) -> Optional[float]:
        """计算近期增长率"""
        if len(values) < 6:
            return None

        prev_avg = sum(values[-6:-3]) / 3
        recent_avg = sum(values[-3:]) / 3

        if prev_avg == 0:
            return None

        return (recent_avg - prev_avg) / prev_avg * 100

    def _generate_yoy_insights(self, yoy_data: Dict, metric_field: str,
                               metric_name: str, metric_unit: str) -> List[str]:
        """生成同比洞察"""
        insights = []

        current_data = yoy_data.get('current', {}).get('data', [])
        prev_data = yoy_data.get('previous', {}).get('data', [])

        if not current_data or not prev_data:
            return insights

        current_total = sum(
            self._safe_float(row.get(metric_field, 0)) for row in current_data
        )
        prev_total = sum(
            self._safe_float(row.get(metric_field, 0)) for row in prev_data
        )

        if prev_total > 0:
            yoy_rate = (current_total - prev_total) / prev_total * 100
            formatted_current = self._format_number(current_total, metric_unit)
            direction = "增长" if yoy_rate >= 0 else "下降"

            insights.append(
                f"同比分析：本期{metric_name}合计 {formatted_current}，"
                f"较上年同期{direction} {abs(yoy_rate):.1f}%。"
            )

        return insights

    def _safe_float(self, value) -> float:
        """安全转换为float"""
        try:
            return float(value) if value is not None else 0.0
        except (ValueError, TypeError):
            return 0.0

    def _format_number(self, value: float, unit: str = '') -> str:
        """格式化数字显示"""
        abs_val = abs(value)

        if abs_val >= 100000000:
            formatted = f"{value / 100000000:.2f}亿"
        elif abs_val >= 10000:
            formatted = f"{value / 10000:.2f}万"
        elif abs_val >= 1000:
            formatted = f"{value:,.2f}"
        else:
            formatted = f"{value:.2f}"

        if unit:
            formatted += unit

        return formatted

    def generate_narrative(self, insights: Dict) -> str:
        """生成完整的自然语言叙述"""
        parts = []

        if insights.get('summary'):
            parts.append(insights['summary'])

        if insights.get('key_findings'):
            parts.append("\n🔍 关键发现：")
            for i, finding in enumerate(insights['key_findings'], 1):
                parts.append(f"  {i}. {finding}")

        if insights.get('trend_analysis'):
            parts.append(f"\n📈 趋势分析：{insights['trend_analysis']}")

        if insights.get('rankings'):
            parts.append("\n🏆 排名情况：")
            for ranking in insights['rankings']:
                parts.append(f"  • {ranking}")

        if insights.get('outliers'):
            parts.append("\n⚠️ 异常提示：")
            for outlier in insights['outliers']:
                parts.append(f"  • {outlier}")

        if insights.get('business_implications'):
            parts.append("\n💡 业务启示：")
            for i, implication in enumerate(insights['business_implications'], 1):
                parts.append(f"  {i}. {implication}")

        return '\n'.join(parts)


insight_generator = InsightGenerator()
