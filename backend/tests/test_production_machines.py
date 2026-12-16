"""Production planning, scheduling, machines, sensors, and maintenance tests."""

from datetime import datetime, timedelta, timezone


def test_production_order_schedule_batch_and_capacity(client, auth_headers):
    headers = auth_headers("prod_mgr")
    products = client.get("/api/v1/production/products", headers=headers).json()
    factories = client.get("/api/v1/organizations/factories", headers=headers).json()
    machines = client.get("/api/v1/machines", headers=headers).json()

    now = datetime.now(timezone.utc)
    slot_start = now + timedelta(days=90)
    order = client.post(
        "/api/v1/production/orders",
        headers=headers,
        json={
            "product_id": products[0]["id"],
            "factory_id": factories[0]["id"],
            "target_quantity": 200,
            "priority": "high",
            "planned_start": slot_start.isoformat(),
            "due_date": (slot_start + timedelta(days=4)).isoformat(),
        },
    )
    assert order.status_code == 201
    oid = order.json()["id"]

    sched = client.post(
        "/api/v1/production/schedules",
        headers=headers,
        json={
            "production_order_id": oid,
            "machine_id": machines[0]["id"],
            "shift_name": "morning",
            "allocated_units": 200,
            "scheduled_start": slot_start.isoformat(),
            "scheduled_end": (slot_start + timedelta(hours=8)).isoformat(),
        },
    )
    assert sched.status_code == 201

    batch = client.post(
        "/api/v1/production/batches",
        headers=headers,
        json={
            "production_order_id": oid,
            "quantity_produced": 200,
            "quantity_rejected": 3,
            "raw_material_lot": "LOT-TEST-01",
        },
    )
    assert batch.status_code == 201

    # Verify order auto-completed once produced >= target
    orders = client.get("/api/v1/production/orders?page_size=50", headers=headers).json()["items"]
    matched = next(o for o in orders if o["id"] == oid)
    assert matched["status"] == "completed"

    cap = client.get("/api/v1/production/capacity", headers=headers)
    assert cap.status_code == 200
    assert len(cap.json()["items"]) >= 1

    csv_exp = client.get("/api/v1/production/orders/export/csv", headers=headers)
    assert csv_exp.status_code == 200
    assert "Order Number" in csv_exp.text

    timeline = client.get(f"/api/v1/production/orders/{oid}/timeline", headers=headers)
    assert timeline.status_code == 200
    assert timeline.json()["attainment_pct"] == 100.0
    assert len(timeline.json()["schedules"]) == 1
    assert len(timeline.json()["batches"]) == 1

    scrap = client.get("/api/v1/production/analytics/scrap", headers=headers)
    assert scrap.status_code == 200
    assert scrap.json()["total_scrap_units"] >= 3
    assert scrap.json()["total_scrap_cost_usd"] >= 0


def test_machine_telemetry_downtime_and_maintenance_cycle(client, auth_headers):
    headers = auth_headers("maint_eng")
    factories = client.get("/api/v1/organizations/factories", headers=headers).json()
    depts = client.get("/api/v1/organizations/departments", headers=headers).json()

    mach = client.post(
        "/api/v1/machines",
        headers=headers,
        json={
            "machine_code": "MC-TST-99",
            "name": "Test Laser Cutter",
            "machine_type": "Laser Cutter",
            "serial_number": "SN-TST-99",
            "factory_id": factories[0]["id"],
            "department_id": depts[0]["id"],
        },
    )
    assert mach.status_code == 201
    mid = mach.json()["id"]

    # Anomalous sensor telemetry drops machine health and elevates risk
    sensor = client.post(
        "/api/v1/machines/sensors",
        headers=headers,
        json={
            "machine_id": mid,
            "temperature_c": 98.5,
            "vibration_mm_s": 7.8,
            "pressure_bar": 6.5,
            "rpm": 1450,
            "power_kw": 25.0,
        },
    )
    assert sensor.status_code == 201
    assert sensor.json()["anomaly_flag"] is True

    dt = client.post(
        "/api/v1/machines/downtime",
        headers=headers,
        json={
            "machine_id": mid,
            "category": "mechanical",
            "reason": "Thermal spike check",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "duration_minutes": 40,
            "production_loss_units": 50,
        },
    )
    assert dt.status_code == 201

    maint = client.post(
        "/api/v1/maintenance",
        headers=headers,
        json={
            "machine_id": mid,
            "maintenance_type": "predictive",
            "priority": "critical",
            "title": "Resolve thermal spike",
            "scheduled_date": datetime.now(timezone.utc).isoformat(),
            "cost": 300.0,
        },
    )
    assert maint.status_code == 201
    mrid = maint.json()["id"]

    done = client.patch(f"/api/v1/maintenance/{mrid}", headers=headers, json={"status": "completed"})
    assert done.status_code == 200
    assert done.json()["status"] == "completed"

    m_after = client.get(f"/api/v1/machines/{mid}", headers=headers).json()
    assert m_after["status"] == "running"
    assert m_after["failure_risk_level"] == "low"

    ranking = client.get("/api/v1/machines/analytics/health-ranking", headers=headers)
    assert ranking.status_code == 200
    items = ranking.json()["items"]
    assert len(items) >= 2
    assert items[0]["health_score"] <= items[-1]["health_score"]

    mcosts = client.get("/api/v1/maintenance/analytics/costs", headers=headers)
    assert mcosts.status_code == 200
    assert mcosts.json()["total_tickets"] >= 1
    assert "predictive" in mcosts.json()["by_type"]

    anomalies = client.get("/api/v1/machines/sensors/anomalies", headers=headers)
    assert anomalies.status_code == 200
    assert len(anomalies.json()) >= 1
    assert all(r["anomaly_flag"] is True for r in anomalies.json())
