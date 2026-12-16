# Changelog — FactoryMind

## [1.1.0] - 2026-12-16

### Added
- **Supply Chain & Energy Modules**: Added ASN `Shipment`/`ShipmentEvent` tracking (`/api/v1/shipments*`, including `/delayed` alerts and `/analytics/on-time`) and `EnergyMeterReading` telemetry (`/api/v1/energy/*` and `/machines/ranking`), plus dedicated React pages (`LogisticsPage.tsx`, `EnergyPage.tsx`).
- **Manufacturing Execution & Maintenance**: Added product `RoutingStep` cycle-time estimation (`/production/products/{id}/routing`, `/orders/{id}/cycle-estimate`), validated batch QC status transitions (`PATCH /production/batches/{id}/status`), MRO `SparePart`/`SparePartUsage` & reorder alerts (`/maintenance/spare-parts/alerts`), MTBF/MTTR analytics, and `CalibrationRecord` tracking (`/machines/{id}/calibrations`, `/analytics/maintenance-due`).
- **Inventory, Quality, Workforce, Customers & Finance**: Added inter-warehouse `StockTransfer`, supplier RFQ `SupplierQuote`, PO cancellation (`POST /inventory/purchase-orders/{id}/cancel`), AQL `QualitySamplingPlan`, employee attendance/certification summaries & training tracking, customer SLA/credit alerts & order cancellation guards, AR `CustomerInvoice` aging, and cost center utilization.
- **Security, ML & UI Resilience**: Added `GET /admin/users/{id}`, audit log CSV export, security response headers, ML fleet batch failure scoring & sensor drift diagnostics, `ErrorBoundary.tsx` recovery fallback, and `Layout.tsx` ARIA accessibility attributes.
- **Verification**: Full backend `pytest` (`82 passed`), frontend `vitest` (`30 passed`), and production `tsc -b && vite build` green across 100+ merged & closed GitHub pull requests.

## [1.0.0] - 2026-12-14

### Added
- Complete FastAPI backend with 15 API modules (`auth`, `admin`, `dashboard`, `organizations`, `production`, `machines`, `maintenance`, `inventory`, `quality`, `workforce`, `customers`, `ml`, `reports`, `notifications`, `ws`).
- Normalized 32-table SQLAlchemy 2.0 schema with Alembic migrations (`795c87e145ef_initial_schema.py`) supporting PostgreSQL and SQLite.
- Six locally trained Scikit-learn ML pipelines (`machine_failure`, `demand_forecast`, `inventory_requirement`, `defect_classification`, `efficiency_prediction`, `anomaly_detection`) with `joblib` persistence.
- React 18 + TypeScript + Tailwind CSS enterprise dashboard covering all manufacturing modules with light/dark themes and live WebSocket updates.
- Downloadable CSV and ReportLab PDF reports across 6 operational categories.
- Dockerfiles, Nginx SPA proxy config, `docker-compose.yml`, automated pytest + Vitest test suites, and complete project documentation.

### Fixed & Enhanced
- Fixed `restore_json_backup` in `backend/app/services/backup_service.py` to handle composite primary keys (such as `role_permissions`) without duplicate-key integrity errors.
- Added date-range filtering & summary charts to Reports, target-machine ML scoring & benchmark chart to AI/ML Hub, CSV bulk order import & product catalog to Production, sensor/downtime inspection & logging to Machines, stock ledger & raw material creation to Inventory, defect/CAPA creation to Quality, shift/attendance/skills workflows to Workforce, customer registration to Customers, and plant registration/config editing/user toggle to Admin.
- Expanded backend (`test_enterprise_workflows.py`) and frontend (`App.test.tsx`) test suites.
