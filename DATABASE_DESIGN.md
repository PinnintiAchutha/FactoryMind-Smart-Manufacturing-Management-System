# Database Design — FactoryMind

FactoryMind uses **SQLAlchemy 2.0** with **Alembic** migrations, supporting **PostgreSQL** in production and **SQLite** as a zero-config local fallback.

## Entity Groups & Tables

### 1. Security & Governance (`app/models/auth.py`)
- `roles` — Enterprise RBAC roles (`super_admin`, `factory_admin`, `production_manager`, `inventory_manager`, `quality_manager`, `maintenance_engineer`, `employee`)
- `permissions` — Granular capability codes (`production:write`, `admin:read`, etc.)
- `role_permissions` — Many-to-many association table
- `users` — Accounts with `bcrypt` hashed passwords, `role_id`, optional `factory_id`
- `audit_logs` — Immutable event log indexed by `(entity_type, entity_id)` and `created_at`
- `system_configs` — Editable system thresholds and operational parameters

### 2. Multi-Factory & Workforce (`app/models/organization.py`)
- `factories` — Manufacturing plants (`code`, `location`, `daily_capacity_units`)
- `departments` — Unique `(factory_id, code)` constraint, target efficiency
- `employees` — Skills JSON array, hourly rate, productivity score
- `shift_schedules` — Morning/afternoon/night shift allocations
- `attendance_records` — Unique `(employee_id, work_date)` constraint, hours & units produced
- `operator_certifications`, `training_sessions` — Operator qualifications, expiration tracking, and safety training logs

### 3. Machines & Maintenance (`app/models/machines.py`)
- `machines` — Status (`running`, `idle`, `maintenance`, `down`), `health_score`, `failure_risk_level`, `rated_capacity_per_hour`
- `machine_sensor_readings` — Time-series telemetry (`temperature_c`, `vibration_mm_s`, `pressure_bar`, `rpm`, `power_kw`, `anomaly_flag`) indexed on `(machine_id, recorded_at)`
- `maintenance_records` — Preventive, predictive, corrective, emergency tickets
- `downtime_records` — Category, duration minutes, production loss units
- `spare_parts`, `spare_part_usages` — MRO spare part stock & ticket consumption ledger
- `calibration_records` — ISO calibration history, deviation %, pass/fail, and due dates

### 4. Production Planning (`app/models/production.py`)
- `products`, `routing_steps` — Finished goods SKUs, sequential operation routings, setup & runtime norms
- `production_orders` — Target/completed/scrap quantities, priority, status, indexed on `(status, due_date)`
- `production_schedules` — Machine & shift capacity allocation
- `production_batches` — Traceable batches (`batch_number`, `raw_material_lot`, QC status)

### 5. Inventory & Procurement (`app/models/inventory.py`)
- `warehouses`, `suppliers`, `raw_materials`
- `inventory_items` — Unique `(warehouse_id, raw_material_id)` stock level per bin
- `stock_movements` — Immutable ledger (`inbound`, `outbound`, `consumption`, `adjustment`)
- `stock_transfers` — Inter-warehouse & inter-factory replenishment transfer requests
- `supplier_quotes` — Multi-vendor RFQ pricing and lead-time bids
- `purchase_orders` & `purchase_order_items`

### 6. Quality Management (`app/models/quality.py`)
- `quality_inspections` — Sample size, passed/rejected counts, score, result (`passed`, `conditional`, `failed`)
- `defect_records` — Defect type, severity, root cause, disposition
- `corrective_actions` — CAPA ownership, due date, verification closure
- `quality_sampling_plans` — AQL inspection sampling thresholds per product category

### 7. Customers & Intelligence (`app/models/customers.py`, `app/models/intelligence.py`)
- `customers` (with `credit_limit_usd`), `customer_orders`, `customer_order_items`
- `notifications`, `notification_preferences`
- `ml_model_records` — Model version, artifact path, training row count, validated test metrics JSON

### 8. Logistics, BOM/MRP, Finance & Energy (`app/models/logistics.py`, `mrp.py`, `finance.py`, `energy.py`)
- `shipments`, `shipment_events` — Outbound/inbound ASN tracking, carrier SLA, freight cost
- `bills_of_materials`, `bom_items`, `mrp_runs`, `mrp_recommendations` — Product recipes and gross-to-net MRP shortages
- `cost_centers`, `manufacturing_cost_entries`, `production_budgets` — Cost accounting and budget variance tracking
- `customer_invoices` — Accounts receivable billing, partial/full settlement, and aging buckets
- `energy_meter_readings` — Power meter kWh, peak kW, carbon CO2 emissions, and energy cost telemetry
