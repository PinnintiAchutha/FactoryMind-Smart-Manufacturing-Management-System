"""Pydantic schemas for factory energy consumption and carbon intensity."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EnergyReadingCreate(BaseModel):
    factory_id: int
    machine_id: Optional[int] = None
    meter_code: str = Field(min_length=2, max_length=40)
    kwh_consumed: float = Field(gt=0.0)
    peak_kw: float = Field(gt=0.0)
    power_factor: float = Field(default=0.95, gt=0.0, le=1.0)
    tariff_usd_per_kwh: float = Field(default=0.12, ge=0.0)
    emission_factor_kg_per_kwh: float = Field(default=0.42, ge=0.0)
    shift_label: str = Field(default="day", max_length=24)


class EnergyReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    factory_id: int
    machine_id: Optional[int]
    meter_code: str
    kwh_consumed: float
    peak_kw: float
    power_factor: float
    carbon_kg_co2: float
    tariff_usd_per_kwh: float
    energy_cost_usd: float
    shift_label: str
    recorded_at: datetime


class EnergySummaryOut(BaseModel):
    total_readings: int
    total_kwh: float
    max_peak_kw: float
    avg_power_factor: float
    total_carbon_kg_co2: float
    total_energy_cost_usd: float


class PlantEnergyIntensity(BaseModel):
    factory_id: int
    factory_name: str
    total_kwh: float
    completed_units: int
    kwh_per_unit: float
    carbon_kg_co2: float
    energy_cost_usd: float


class EnergyIntensityResponse(BaseModel):
    items: List[PlantEnergyIntensity]
