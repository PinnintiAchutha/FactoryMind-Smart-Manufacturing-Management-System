"""Energy Telemetry, Carbon Footprint & Plant Energy Intensity APIs."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_permissions
from app.models.auth import User
from app.models.energy import EnergyMeterReading
from app.models.machines import Machine
from app.models.organization import Factory
from app.models.production import ProductionOrder
from app.schemas.energy import (
    EnergyIntensityResponse,
    EnergyReadingCreate,
    EnergyReadingOut,
    EnergySummaryOut,
    PlantEnergyIntensity,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/energy", tags=["Energy & Sustainability"])


@router.get("/readings", response_model=List[EnergyReadingOut])
def list_energy_readings(
    factory_id: Optional[int] = None,
    machine_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(EnergyMeterReading)
    if factory_id is not None:
        query = query.filter(EnergyMeterReading.factory_id == factory_id)
    if machine_id is not None:
        query = query.filter(EnergyMeterReading.machine_id == machine_id)
    return query.order_by(EnergyMeterReading.recorded_at.desc()).all()


@router.post("/readings", response_model=EnergyReadingOut, status_code=status.HTTP_201_CREATED)
def record_energy_reading(
    payload: EnergyReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("machines:write")),
):
    if not db.query(Factory).filter(Factory.id == payload.factory_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factory not found")
    if payload.machine_id is not None and not db.query(Machine).filter(Machine.id == payload.machine_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found")

    carbon_kg = round(payload.kwh_consumed * payload.emission_factor_kg_per_kwh, 3)
    cost_usd = round(payload.kwh_consumed * payload.tariff_usd_per_kwh, 2)
    reading = EnergyMeterReading(
        factory_id=payload.factory_id,
        machine_id=payload.machine_id,
        meter_code=payload.meter_code,
        kwh_consumed=payload.kwh_consumed,
        peak_kw=payload.peak_kw,
        power_factor=payload.power_factor,
        carbon_kg_co2=carbon_kg,
        tariff_usd_per_kwh=payload.tariff_usd_per_kwh,
        energy_cost_usd=cost_usd,
        shift_label=payload.shift_label,
    )
    db.add(reading)
    log_audit(
        db,
        action="energy_reading_logged",
        entity_type="energy_reading",
        user_id=current_user.id,
        username=current_user.username,
        details={"meter_code": payload.meter_code, "kwh": payload.kwh_consumed, "carbon_kg": carbon_kg},
    )
    db.commit()
    db.refresh(reading)
    return reading


@router.get("/summary", response_model=EnergySummaryOut)
def energy_summary(
    factory_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(EnergyMeterReading)
    if factory_id is not None:
        query = query.filter(EnergyMeterReading.factory_id == factory_id)
    rows = query.all()
    if not rows:
        return EnergySummaryOut(
            total_readings=0,
            total_kwh=0.0,
            max_peak_kw=0.0,
            avg_power_factor=0.95,
            total_carbon_kg_co2=0.0,
            total_energy_cost_usd=0.0,
        )
    return EnergySummaryOut(
        total_readings=len(rows),
        total_kwh=round(sum(r.kwh_consumed for r in rows), 2),
        max_peak_kw=round(max(r.peak_kw for r in rows), 2),
        avg_power_factor=round(sum(r.power_factor for r in rows) / len(rows), 3),
        total_carbon_kg_co2=round(sum(r.carbon_kg_co2 for r in rows), 2),
        total_energy_cost_usd=round(sum(r.energy_cost_usd for r in rows), 2),
    )


@router.get("/intensity", response_model=EnergyIntensityResponse)
def factory_energy_intensity(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Compute energy kWh and CO2 footprint per completed manufacturing unit across factories."""
    factories = db.query(Factory).order_by(Factory.id.asc()).all()
    items: List[PlantEnergyIntensity] = []
    for fac in factories:
        readings = db.query(EnergyMeterReading).filter(EnergyMeterReading.factory_id == fac.id).all()
        orders = db.query(ProductionOrder).filter(ProductionOrder.factory_id == fac.id).all()
        total_kwh = round(sum(r.kwh_consumed for r in readings), 2)
        completed_units = sum(o.completed_quantity for o in orders)
        kwh_per_unit = round(total_kwh / completed_units, 4) if completed_units > 0 else 0.0
        items.append(
            PlantEnergyIntensity(
                factory_id=fac.id,
                factory_name=fac.name,
                total_kwh=total_kwh,
                completed_units=completed_units,
                kwh_per_unit=kwh_per_unit,
                carbon_kg_co2=round(sum(r.carbon_kg_co2 for r in readings), 2),
                energy_cost_usd=round(sum(r.energy_cost_usd for r in readings), 2),
            )
        )
    return EnergyIntensityResponse(items=items)


@router.get("/machines/ranking")
def machine_energy_ranking(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Rank machines by cumulative energy consumption (kWh), carbon footprint, and electricity cost."""
    machines = db.query(Machine).all()
    readings = db.query(EnergyMeterReading).filter(EnergyMeterReading.machine_id.is_not(None)).all()
    grouped: dict[int, list[EnergyMeterReading]] = {}
    for r in readings:
        if r.machine_id is not None:
            grouped.setdefault(r.machine_id, []).append(r)

    ranked = []
    for m in machines:
        m_rows = grouped.get(m.id, [])
        ranked.append(
            {
                "machine_id": m.id,
                "machine_code": m.machine_code,
                "machine_name": m.name,
                "reading_count": len(m_rows),
                "total_kwh": round(sum(r.kwh_consumed for r in m_rows), 2),
                "total_carbon_kg_co2": round(sum(r.carbon_kg_co2 for r in m_rows), 2),
                "total_energy_cost_usd": round(sum(r.energy_cost_usd for r in m_rows), 2),
            }
        )
    ranked.sort(key=lambda item: -item["total_kwh"])
    return {"items": ranked}
