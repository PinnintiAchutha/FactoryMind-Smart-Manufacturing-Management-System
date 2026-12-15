"""Export all ORM models so Alembic and SQLAlchemy metadata register every table."""

from app.models.auth import AuditLog, Permission, Role, SystemConfig, User, role_permissions
from app.models.customers import Customer, CustomerOrder, CustomerOrderItem
from app.models.energy import EnergyMeterReading
from app.models.finance import CostCenter, CustomerInvoice, ManufacturingCostEntry, ProductionBudget
from app.models.intelligence import MLModelRecord, Notification, NotificationPreference
from app.models.inventory import (
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    RawMaterial,
    StockMovement,
    StockTransfer,
    Supplier,
    SupplierQuote,
    Warehouse,
)
from app.models.logistics import Shipment, ShipmentEvent
from app.models.machines import (
    CalibrationRecord,
    DowntimeRecord,
    Machine,
    MachineSensorReading,
    MaintenanceRecord,
    SparePart,
    SparePartUsage,
)
from app.models.mrp import BOMItem, BillOfMaterials, MRPRecommendation, MRPRun
from app.models.organization import (
    AttendanceRecord,
    Department,
    Employee,
    Factory,
    OperatorCertification,
    ShiftSchedule,
    TrainingSession,
)
from app.models.production import ProductionBatch, ProductionOrder, ProductionSchedule, Product, RoutingStep
from app.models.quality import CorrectiveAction, DefectRecord, QualityInspection, QualitySamplingPlan

__all__ = [
    "AuditLog",
    "Permission",
    "Role",
    "SystemConfig",
    "User",
    "role_permissions",
    "Customer",
    "CustomerOrder",
    "CustomerOrderItem",
    "EnergyMeterReading",
    "CostCenter",
    "CustomerInvoice",
    "ManufacturingCostEntry",
    "ProductionBudget",
    "MLModelRecord",
    "Notification",
    "NotificationPreference",
    "InventoryItem",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "RawMaterial",
    "StockMovement",
    "StockTransfer",
    "Supplier",
    "SupplierQuote",
    "Warehouse",
    "Shipment",
    "ShipmentEvent",
    "CalibrationRecord",
    "DowntimeRecord",
    "Machine",
    "MachineSensorReading",
    "MaintenanceRecord",
    "SparePart",
    "SparePartUsage",
    "BillOfMaterials",
    "BOMItem",
    "MRPRun",
    "MRPRecommendation",
    "AttendanceRecord",
    "Department",
    "Employee",
    "Factory",
    "OperatorCertification",
    "ShiftSchedule",
    "TrainingSession",
    "ProductionBatch",
    "ProductionOrder",
    "ProductionSchedule",
    "Product",
    "RoutingStep",
    "CorrectiveAction",
    "DefectRecord",
    "QualityInspection",
    "QualitySamplingPlan",
]
