"""土样采集 -- 发掘过程中的土壤样品采集与管理。上游依赖地层记录，下游供测年鉴定引用。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store


class SoilSampleTagService(BaseModuleService):
    MODULE = "soil_sample_tag"
    ENTITY = "土样档案"
    LIST_FIELDS = ["样品编号", "取样探方", "取样层位", "取样目的", "取样方法", "取样人", "取样日期", "备注说明"]
    REQUIRED_FIELDS = ["样品编号", "取样探方", "取样层位"]
    STATUS_ORDER = ["待取样", "已取样", "已送检", "已分析"]
    ACTION_RULES = {"登记样品": "已取样", "送检分析": "已送检", "记录结果": "已分析"}
    NEGATIVE_ACTIONS = []
    STRICT_FLOW = True
    LINK_FIELD = "取样层位"
    LINK_TARGET = "stratum_record"
    LINK_TARGET_FIELD = "层位编号"
    # 土样送检与测年确认关联同一份年代确认凭据：
    # 送检分析需存在该样品的测年送检凭据，记录结果需实验室已出具结果
    CROSS_CHECK = [
        {"actions": ["登记样品"], "module": "stratum_record",
         "link_field": "取样层位", "target_field": "层位编号",
         "require_statuses": ["已记录", "已复核"], "require_exists": True},
        {"actions": ["送检分析"], "module": "dating_test",
         "link_field": "样品编号", "target_field": "送检样品",
         "require_statuses": ["待送检", "已送检"], "require_exists": True},
        {"actions": ["记录结果"], "module": "dating_test",
         "link_field": "样品编号", "target_field": "送检样品",
         "require_statuses": ["已出结果", "已确认"], "require_exists": True},
    ]

    def sample_dating_pipeline(self, sample_id: int) -> dict[str, Any]:
        """土样到测年的完整链路追踪。"""
        entry = store.find(self.MODULE, sample_id)
        if entry is None:
            return {"ok": False, "message": f"土样 {sample_id} 不存在"}
        sample_code = entry.get("样品编号", "")
        dating_tests = [r for r in store.rows("dating_test")
                        if str(r.get("送检样品", "")) == sample_code]
        confirmed = [d for d in dating_tests if d.get("status") == "已确认"]
        in_flight = [d for d in dating_tests
                     if d.get("status") in ("待送检", "已送检", "已出结果")]
        return {
            "ok": True, "sample": entry,
            "dating_tests": [
                {"id": d["id"], "method": d.get("测年方法"),
                 # 预填的测年结果文本不能当作实验室已收样并出具结果的凭证，
                 # 只有已出结果/已确认的记录才展示结论
                 "result": d.get("测年结果") if d.get("status") in ("已出结果", "已确认") else None,
                 "error": d.get("误差范围") if d.get("status") in ("已出结果", "已确认") else None,
                 "status": d.get("status")}
                for d in dating_tests
            ],
            "has_result": bool(confirmed),
            "occupancy": {
                # 留样占用情况：凭据已被哪条测年记录领用、哪些送检申请在途预留，
                # 供下一次复测送检前核对，同一留样不能扣两次
                "confirmed_by": confirmed[0]["id"] if confirmed else None,
                "in_flight": [d["id"] for d in in_flight],
                "available_for_retest": not confirmed and not in_flight,
            },
        }