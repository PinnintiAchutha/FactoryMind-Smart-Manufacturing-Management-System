"""Schema & SQLAlchemy ORM metadata consistency tests."""

from sqlalchemy import inspect

import app.models  # noqa: F401
from app.core.database import Base

EXPECTED_DOMAIN_TABLES = {
    "users",
    "roles",
    "permissions",
    "role_permissions",
    "factories",
    "departments",
    "employees",
    "machines",
    "machine_sensor_readings",
    "maintenance_records",
    "downtime_records",
    "spare_parts",
    "spare_part_usages",
    "calibration_records",
    "products",
    "production_orders",
    "production_schedules",
    "production_batches",
    "routing_steps",
    "raw_materials",
    "warehouses",
    "inventory_items",
    "suppliers",
    "purchase_orders",
    "stock_transfers",
    "supplier_quotes",
    "quality_inspections",
    "defect_records",
    "corrective_actions",
    "quality_sampling_plans",
    "customers",
    "customer_orders",
    "customer_invoices",
    "cost_centers",
    "production_budgets",
    "manufacturing_cost_entries",
    "bills_of_materials",
    "bom_items",
    "mrp_runs",
    "mrp_recommendations",
    "shipments",
    "shipment_events",
    "energy_meter_readings",
    "notifications",
    "audit_logs",
    "ml_model_records",
}


def test_orm_metadata_primary_keys_foreign_keys_and_live_tables(test_engine):
    registered_tables = set(Base.metadata.tables.keys())
    missing = EXPECTED_DOMAIN_TABLES - registered_tables
    assert not missing, f"Missing expected domain tables in Base.metadata: {sorted(missing)}"

    for table_name, table in Base.metadata.tables.items():
        assert len(table.columns) > 0, f"Table {table_name} has no columns"
        assert len(table.primary_key.columns) >= 1, f"Table {table_name} defines no primary key"
        for fk in table.foreign_keys:
            assert fk.column.table.name in registered_tables, (
                f"Foreign key {table_name}.{fk.parent.name} references unknown table {fk.column.table.name}"
            )

    live_tables = set(inspect(test_engine).get_table_names())
    missing_live = EXPECTED_DOMAIN_TABLES - live_tables
    assert not missing_live, f"Missing expected tables in migrated database: {sorted(missing_live)}"
