"""Real-time manufacturing KPI, OEE, capacity, and bottleneck analytics service."""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.customers import CustomerOrder
from app.models.inventory import InventoryItem, RawMaterial
from app.models.machines import DowntimeRecord, Machine, MaintenanceRecord
from app.models.organization import Department, Employee, Factory
from app.models.production import ProductionBatch, ProductionOrder, ProductionSchedule
from app.models.quality import DefectRecord, QualityInspection


def compute_dashboard_summary(db: Session, factory_id: Optional[int] = None) -> Dict[str, Any]:
    """Aggregate manufacturing KPIs, OEE components, capacity, quality, and inventory health."""
    prod_q = db.query(ProductionOrder)
    mach_q = db.query(Machine)
    if factory_id:
        prod_q = prod_q.filter(ProductionOrder.factory_id == factory_id)
        mach_q = mach_q.filter(Machine.factory_id == factory_id)

    orders = prod_q.all()
    machines = mach_q.all()
    batches = db.query(ProductionBatch).all()
    inspections = db.query(QualityInspection).all()
    downtimes = db.query(DowntimeRecord).all()
    inv_items = db.query(InventoryItem).all()
    cust_orders = db.query(CustomerOrder).all()

    total_target = sum(o.target_quantity for o in orders)
    total_completed = sum(o.completed_quantity for o in orders)
    total_scrap = sum(o.scrap_quantity for o in orders)

    active_orders = sum(1 for o in orders if o.status in ("planned", "scheduled", "in_progress"))
    completed_orders = sum(1 for o in orders if o.status == "completed")

    running_machines = sum(1 for m in machines if m.status == "running")
    down_machines = sum(1 for m in machines if m.status == "down")
    maintenance_machines = sum(1 for m in machines if m.status == "maintenance")
    avg_utilization = round(sum(m.utilization_pct for m in machines) / len(machines), 2) if machines else 0.0
    avg_health = round(sum(m.health_score for m in machines) / len(machines), 2) if machines else 0.0

    # OEE = Availability * Performance * Quality
    total_downtime_min = sum(d.duration_minutes for d in downtimes)
    planned_minutes = max(len(machines) * 480.0 * 7, 1.0)
    availability = max(0.5, min(1.0, (planned_minutes - total_downtime_min) / planned_minutes))
    performance = max(0.5, min(1.0, avg_utilization / 100.0 if machines else 0.85))

    total_sampled = sum(i.sample_size for i in inspections)
    total_passed = sum(i.passed_count for i in inspections)
    quality_rate = (total_passed / total_sampled) if total_sampled > 0 else 0.96
    oee_pct = round(availability * performance * quality_rate * 100.0, 2)

    low_stock_count = 0
    inventory_valuation = 0.0
    for item in inv_items:
        mat: Optional[RawMaterial] = item.raw_material
        if mat:
            inventory_valuation += item.quantity_on_hand * mat.unit_cost
            if item.quantity_on_hand <= mat.reorder_point:
                low_stock_count += 1

    open_customer_orders = sum(1 for c in cust_orders if c.status in ("pending", "confirmed", "in_production"))
    customer_revenue = sum(c.total_amount for c in cust_orders if c.status != "cancelled")

    # Machine status breakdown
    status_breakdown = {}
    for st in ("running", "idle", "maintenance", "down"):
        status_breakdown[st] = sum(1 for m in machines if m.status == st)

    # Order status breakdown
    order_breakdown = {}
    for st in ("planned", "scheduled", "in_progress", "completed", "on_hold"):
        order_breakdown[st] = sum(1 for o in orders if o.status == st)

    # Factory breakdown
    factories = db.query(Factory).all()
    factory_metrics = []
    for f in factories:
        f_machines = [m for m in machines if m.factory_id == f.id]
        f_orders = [o for o in orders if o.factory_id == f.id]
        factory_metrics.append(
            {
                "factory_id": f.id,
                "code": f.code,
                "name": f.name,
                "location": f.location,
                "machine_count": len(f_machines),
                "avg_utilization_pct": round(
                    sum(m.utilization_pct for m in f_machines) / len(f_machines), 1
                )
                if f_machines
                else 0.0,
                "active_orders": sum(1 for o in f_orders if o.status in ("planned", "scheduled", "in_progress")),
                "units_completed": sum(o.completed_quantity for o in f_orders),
                "daily_capacity_units": f.daily_capacity_units,
            }
        )

    return {
        "kpis": {
            "oee_pct": oee_pct,
            "availability_pct": round(availability * 100.0, 2),
            "performance_pct": round(performance * 100.0, 2),
            "quality_pass_rate_pct": round(quality_rate * 100.0, 2),
            "total_target_units": total_target,
            "total_completed_units": total_completed,
            "total_scrap_units": total_scrap,
            "attainment_pct": round((total_completed / total_target) * 100.0, 1) if total_target else 0.0,
            "active_production_orders": active_orders,
            "completed_production_orders": completed_orders,
            "total_machines": len(machines),
            "running_machines": running_machines,
            "down_machines": down_machines,
            "maintenance_machines": maintenance_machines,
            "avg_machine_utilization_pct": avg_utilization,
            "avg_machine_health_score": avg_health,
            "total_downtime_minutes": round(total_downtime_min, 1),
            "low_stock_items": low_stock_count,
            "inventory_valuation_usd": round(inventory_valuation, 2),
            "open_customer_orders": open_customer_orders,
            "customer_order_value_usd": round(customer_revenue, 2),
            "total_batches": len(batches),
        },
        "machine_status_breakdown": status_breakdown,
        "order_status_breakdown": order_breakdown,
        "factory_metrics": factory_metrics,
    }


def identify_bottlenecks(db: Session) -> Dict[str, Any]:
    """Identify production capacity bottlenecks, high-downtime machines, and high-defect areas."""
    machines = db.query(Machine).all()
    schedules = db.query(ProductionSchedule).all()
    defects = db.query(DefectRecord).all()
    maintenance = db.query(MaintenanceRecord).all()

    bottlenecks: List[Dict[str, Any]] = []
    for m in machines:
        m_sched = [s for s in schedules if s.machine_id == m.id and s.status != "completed"]
        allocated_units = sum(s.allocated_units for s in m_sched)
        if m.utilization_pct >= 88.0 or m.health_score < 70.0 or m.status in ("down", "maintenance"):
            severity = "critical" if m.status == "down" or m.health_score < 60.0 else "high"
            bottlenecks.append(
                {
                    "machine_id": m.id,
                    "machine_code": m.machine_code,
                    "machine_name": m.name,
                    "status": m.status,
                    "utilization_pct": m.utilization_pct,
                    "health_score": m.health_score,
                    "queued_units": allocated_units,
                    "severity": severity,
                    "recommendation": (
                        f"Rebalance {allocated_units} scheduled units or expedite maintenance for {m.machine_code}."
                        if allocated_units > 0
                        else f"Inspect {m.machine_code} ({m.failure_risk_level} risk) to restore throughput."
                    ),
                }
            )

    defect_by_type: Dict[str, int] = {}
    for d in defects:
        defect_by_type[d.defect_type] = defect_by_type.get(d.defect_type, 0) + d.quantity

    open_maintenance = sum(1 for mr in maintenance if mr.status in ("scheduled", "in_progress"))
    employees = db.query(Employee).filter(Employee.status == "active").count()
    departments = db.query(Department).count()

    return {
        "bottleneck_count": len(bottlenecks),
        "bottlenecks": sorted(bottlenecks, key=lambda x: x["utilization_pct"], reverse=True),
        "defect_hotspots": defect_by_type,
        "open_maintenance_tickets": open_maintenance,
        "active_workforce_count": employees,
        "department_count": departments,
    }


def compute_plant_health_matrix(db: Session) -> Dict[str, Any]:
    """Compute per-factory operational readiness score combining machine health, downtime, and order fulfillment."""
    factories = db.query(Factory).order_by(Factory.id.asc()).all()
    machines = db.query(Machine).all()
    orders = db.query(ProductionOrder).all()
    maint = db.query(MaintenanceRecord).all()

    matrix = []
    for f in factories:
        f_machines = [m for m in machines if m.factory_id == f.id]
        f_machine_ids = {m.id for m in f_machines}
        f_orders = [o for o in orders if o.factory_id == f.id]
        open_maint = sum(1 for r in maint if r.machine_id in f_machine_ids and r.status in ("scheduled", "in_progress"))

        avg_health = round(sum(m.health_score for m in f_machines) / len(f_machines), 2) if f_machines else 100.0
        running_ratio = (
            round((sum(1 for m in f_machines if m.status == "running") / len(f_machines)) * 100.0, 1)
            if f_machines
            else 100.0
        )
        readiness_score = round(max(0.0, min(100.0, avg_health * 0.6 + running_ratio * 0.4 - open_maint * 2.5)), 2)
        matrix.append(
            {
                "factory_id": f.id,
                "code": f.code,
                "name": f.name,
                "machine_count": len(f_machines),
                "avg_machine_health": avg_health,
                "running_pct": running_ratio,
                "open_maintenance_tickets": open_maint,
                "active_orders": sum(1 for o in f_orders if o.status in ("planned", "scheduled", "in_progress")),
                "readiness_score": readiness_score,
            }
        )
    return {"factories": matrix}


def compute_oee_shift_breakdown(db: Session) -> Dict[str, Any]:
    """Summarize scheduled workload and utilization impact across morning, afternoon, and night shifts."""
    schedules = db.query(ProductionSchedule).all()
    shifts = {}
    for sname in ("morning", "afternoon", "night"):
        rows = [s for s in schedules if s.shift_name == sname]
        avg_impact = round(sum(s.utilization_impact_pct for s in rows) / len(rows), 2) if rows else 0.0
        shifts[sname] = {
            "scheduled_runs": len(rows),
            "allocated_units": sum(s.allocated_units for s in rows),
            "avg_utilization_impact_pct": avg_impact,
        }
    return {"total_schedules": len(schedules), "by_shift": shifts}
