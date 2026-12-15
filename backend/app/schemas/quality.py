"""Quality management schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseModel


class QualityInspectionCreate(BaseModel):
    inspection_code: Optional[str] = None
    batch_id: int
    inspector_name: str
    sample_size: int = Field(gt=0)
    passed_count: int = Field(ge=0)
    rejected_count: int = Field(default=0, ge=0)
    notes: Optional[str] = None


class QualityInspectionOut(ORMBaseModel):
    id: int
    inspection_code: str
    batch_id: int
    inspector_name: str
    sample_size: int
    passed_count: int
    rejected_count: int
    quality_score: float
    result: str
    inspected_at: datetime
    notes: Optional[str] = None


class DefectRecordCreate(BaseModel):
    inspection_id: int
    defect_type: str = Field(pattern="^(dimensional|surface|structural|assembly|electrical)$")
    severity: str = Field(default="minor", pattern="^(minor|major|critical)$")
    quantity: int = Field(default=1, gt=0)
    root_cause: str = ""
    disposition: str = Field(default="rework", pattern="^(rework|scrap|return_to_vendor)$")


class DefectRecordOut(ORMBaseModel):
    id: int
    inspection_id: int
    defect_type: str
    severity: str
    quantity: int
    root_cause: str
    disposition: str
    created_at: datetime


class CorrectiveActionCreate(BaseModel):
    defect_id: int
    action_title: str = Field(min_length=3, max_length=180)
    owner_name: str
    due_date: datetime


class CorrectiveActionUpdate(BaseModel):
    status: str = Field(pattern="^(open|in_progress|verified|closed)$")
    verification_notes: Optional[str] = None


class CorrectiveActionOut(ORMBaseModel):
    id: int
    defect_id: int
    action_title: str
    owner_name: str
    status: str
    due_date: datetime
    completed_at: Optional[datetime] = None
    verification_notes: Optional[str] = None


class SamplingPlanCreate(BaseModel):
    plan_code: str = Field(min_length=2, max_length=40)
    product_category: str = Field(min_length=2, max_length=80)
    inspection_level: str = Field(default="Level-II", pattern="^(Level-I|Level-II|Level-III|Tightened)$")
    aql_limit_pct: float = Field(default=1.5, gt=0.0, le=20.0)
    sample_ratio_pct: float = Field(default=5.0, gt=0.0, le=100.0)
    min_sample_size: int = Field(default=10, ge=1)
    notes: Optional[str] = None


class SamplingPlanOut(ORMBaseModel):
    id: int
    plan_code: str
    product_category: str
    inspection_level: str
    aql_limit_pct: float
    sample_ratio_pct: float
    min_sample_size: int
    is_active: bool
    notes: Optional[str] = None
    created_at: datetime
