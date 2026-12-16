# API Documentation — FactoryMind

Interactive OpenAPI documentation is automatically served at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

All endpoints (except `/health`, `/api/v1/auth/login`, `/api/v1/auth/register`, `/api/v1/auth/refresh`, and `/api/v1/ws/dashboard`) require `Authorization: Bearer <access_token>`.

## Endpoint Summary (`/api/v1`)

- **Authentication (`/auth`)**: `POST /login`, `POST /register`, `POST /refresh`, `GET /me`, `GET /permissions`, `POST /change-password`
- **Administration (`/admin`)**: `GET/POST /users`, `GET/PATCH /users/{id}`, `GET /roles`, `GET /permissions`, `PUT /roles/{id}/permissions`, `GET /audit-logs`, `GET /audit-logs/summary`, `GET /audit-logs/export/csv`, `GET /configs`, `PUT /configs/{key}`, `GET/POST /backups`, `POST /backups/{filename}/restore`, `GET /activity/summary`, `GET /database/stats`
- **Dashboard (`/dashboard`)**: `GET /summary`, `GET /bottlenecks`, `GET /health-matrix`, `GET /oee-breakdown`
- **Organizations (`/organizations`)**: `GET/POST /factories`, `PATCH /factories/{id}`, `GET /factories/{id}/summary`, `GET/POST /departments`, `PATCH /departments/{id}`, `GET /departments/{id}/summary`
- **Production (`/production`)**: `GET/POST /products`, `PATCH /products/{id}`, `GET/POST /products/{id}/routing`, `GET/POST /orders`, `PATCH/DELETE /orders/{id}`, `GET /orders/{id}/timeline`, `GET /orders/{id}/cycle-estimate`, `GET/POST /schedules` (overlap-checked), `GET/POST /batches`, `PATCH /batches/{id}/status`, `GET /capacity`, `GET /analytics/scrap`, `GET /orders/export/csv`, `POST /orders/import/csv`
- **Machines (`/machines`)**: `GET/POST ""`, `GET/PATCH /{id}`, `GET /{id}/sensors`, `POST /sensors`, `GET /sensors/anomalies`, `GET /{id}/downtime`, `POST /downtime`, `GET/POST /{id}/calibrations`, `GET /calibrations/overdue`, `GET /analytics/utilization`, `GET /analytics/health-ranking`, `GET /analytics/maintenance-due`
- **Maintenance (`/maintenance`)**: `GET/POST ""`, `PATCH /{id}`, `GET /recommendations`, `GET /analytics/costs`, `GET /analytics/mtbf`, `GET/POST /spare-parts`, `GET /spare-parts/alerts`, `POST /{id}/parts-used`
- **Inventory (`/inventory`)**: `GET/POST /warehouses`, `GET /warehouses/summary`, `GET/POST /suppliers`, `GET /suppliers/scorecards`, `GET/POST /quotes`, `GET /quotes/compare/{raw_material_id}`, `GET/POST /materials`, `GET/POST /items`, `GET /alerts/low-stock`, `GET/POST /movements`, `GET/POST /transfers`, `POST /transfers/{id}/complete`, `GET/POST /purchase-orders`, `POST /purchase-orders/{id}/receive`, `POST /purchase-orders/{id}/cancel`, `GET /valuation`
- **Logistics (`/shipments`)**: `GET/POST ""`, `GET /delayed`, `POST /{id}/events`, `PATCH /{id}/deliver`, `GET /analytics/on-time`
- **Energy & Sustainability (`/energy`)**: `GET/POST /readings`, `GET /summary`, `GET /intensity`, `GET /machines/ranking`
- **Quality (`/quality`)**: `GET/POST /inspections`, `GET /inspections/{id}`, `GET/POST /defects`, `GET /defects/root-causes`, `GET/POST /capa`, `PATCH /capa/{id}`, `GET /traceability/{batch_number}`, `GET /summary`, `GET /spc`, `GET/POST /sampling-plans`, `GET /sampling-plans/calculate`
- **Workforce (`/workforce`)**: `GET/POST /employees`, `PATCH /employees/{id}`, `GET /employees/{id}/summary`, `GET/POST /shifts`, `GET /shifts/coverage`, `GET/POST /attendance`, `GET/POST /certifications`, `GET /certifications/expiring`, `GET/POST /training`, `GET /analytics`, `GET /analytics/departments`
- **Customers (`/customers`)**: `GET/POST ""`, `PATCH /{id}`, `GET/POST /orders`, `PATCH /orders/{id}`, `POST /orders/{id}/cancel`, `GET /reports/summary`, `GET /reports/by-tier`, `GET /reports/sla-risk`
- **BOM & MRP (`/mrp`)**: `GET/POST /boms`, `PATCH /boms/{id}`, `POST /boms/{id}/activate`, `GET /boms/{id}/costing`, `GET/POST /runs`, `GET /runs/{id}`, `POST /recommendations/{id}/convert-po`
- **Financial Management (`/finance`)**: `GET/POST /cost-centers`, `GET /cost-centers/{id}/utilization`, `GET/POST /entries`, `GET/POST /budgets`, `GET /budgets/alerts`, `GET/POST /invoices`, `POST /invoices/{id}/pay`, `GET /aging`, `GET /summary`, `GET /profitability`
- **AI/ML (`/ml`)**: `GET /models`, `GET /models/{model_key}/features`, `GET /drift`, `POST /train`, `POST /predict/machine-failure`, `POST /predict/batch-machine-failure`, `POST /predict/demand`, `POST /predict/inventory`, `POST /predict/defect`, `POST /predict/efficiency`, `POST /predict/anomaly`, `GET /insights`
- **Reports (`/reports`)**: `GET ""`, `GET /{report_type}`, `GET /{report_type}/export/csv`, `GET /{report_type}/export/pdf`
- **Notifications (`/notifications`)**: `GET ""` (category/severity/unread filters), `GET /summary`, `POST /evaluate`, `PATCH /{id}/read`, `DELETE /{id}`, `POST /mark-all-read`, `GET/PUT /preferences`
- **WebSocket (`/ws/dashboard`)**: Streams `connected`, `notification`, `production_order_updated`, `machine_status`, `sensor_telemetry`.
