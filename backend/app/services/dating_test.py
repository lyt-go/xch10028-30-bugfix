"""测年鉴定 -- 样品年代测定与管理。上游依赖土样采集，结果用于地层年代标注。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store


class DatingTestService(BaseModuleService):
    MODULE = "dating_test"
    ENTITY = "测年记录"
    LIST_FIELDS = ["送检样品", "测年方法", "测年结果", "误差范围", "置信区间", "检测机构", "检测日期", "备注说明"]
    REQUIRED_FIELDS = ["送检样品", "测年方法", "测年结果"]
    STATUS_ORDER = ["待送检", "已送检", "已出结果", "已确认"]
    ACTION_RULES = {"送检测试": "已送检", "记录结果": "已出结果", "确认年代": "已确认"}
    NEGATIVE_ACTIONS = []
    STRICT_FLOW = True
    LINK_FIELD = "送检样品"
    LINK_TARGET = "soil_sample_tag"
    LINK_TARGET_FIELD = "样品编号"
    # 年代确认凭据只能领用一次：同一送检样品已有确认结论后，
    # 其他记录（即使写着同一标签的另一只样袋）不得共用该年代
    ACTION_HOLD = {
        "action": "确认年代",
        "source": "dating_test",
        "match_field": "送检样品",
        "source_status": "已确认",
        "message": "该送检样品已凭留样确认过年代，同一凭据不能重复用于其他校核",
    }
    # 实验室与土样共用同一份年代确认凭据：
    # 送检测试核土样已取样/已送检，记录结果核实验室实际收样（土样已送检），
    # 确认年代核土样侧已备案出具结果（土样已分析）
    CROSS_CHECK = [
        {"actions": ["送检测试"], "module": "soil_sample_tag",
         "link_field": "送检样品", "target_field": "样品编号",
         "require_statuses": ["已取样", "已送检"], "require_exists": True},
        {"actions": ["记录结果"], "module": "soil_sample_tag",
         "link_field": "送检样品", "target_field": "样品编号",
         "require_statuses": ["已送检"], "require_exists": True},
        {"actions": ["确认年代"], "module": "soil_sample_tag",
         "link_field": "送检样品", "target_field": "样品编号",
         "require_statuses": ["已分析"], "require_exists": True},
    ]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        # 同一送检样品只保留一份测年记录：交接办完后重新提交同一收样号
        # 不会重复产生测年结果，预填的结果文本也不能另立凭证
        code = str(values.get("送检样品") or "").strip()
        if code:
            for row in store.rows(self.MODULE):
                if str(row.get("送检样品", "")) == code:
                    return None, [
                        f"送检样品{code}已存在测年记录"
                        f"（id={row['id']}，状态：{row.get('status')}），"
                        "重新提交不会重复产生测年结果"
                    ]
        return super()._create_entry(values)

    def dating_summary(self) -> dict[str, Any]:
        """测年汇总：按方法和结果状态统计。"""
        rows = store.rows(self.MODULE)
        by_method = {}
        for r in rows:
            m = r.get("测年方法", "未知")
            by_method[m] = by_method.get(m, 0) + 1
        return {
            "ok": True, "total": len(rows),
            "confirmed": sum(1 for r in rows if r.get("status") == "已确认"),
            "by_method": by_method,
            "method_distribution": [{"method": k, "count": v} for k, v in by_method.items()],
        }