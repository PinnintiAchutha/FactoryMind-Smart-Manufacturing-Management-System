"""Tests for Energy & Sustainability meter telemetry, CO2 footprint, and intensity metrics."""


def test_energy_readings_summary_and_intensity(client, auth_headers):
    headers = auth_headers("admin")

    factories = client.get("/api/v1/organizations/factories", headers=headers).json()
    assert len(factories) >= 1
    fac_id = factories[0]["id"]

    machines = client.get("/api/v1/machines", headers=headers).json()
    mach_id = machines[0]["id"] if machines else None

    post_res = client.post(
        "/api/v1/energy/readings",
        headers=headers,
        json={
            "factory_id": fac_id,
            "machine_id": mach_id,
            "meter_code": "MTR-SUB1",
            "kwh_consumed": 500.0,
            "peak_kw": 74.5,
            "power_factor": 0.96,
            "tariff_usd_per_kwh": 0.14,
            "emission_factor_kg_per_kwh": 0.4,
            "shift_label": "day",
        },
    )
    assert post_res.status_code == 201
    body = post_res.json()
    assert body["carbon_kg_co2"] == 200.0
    assert body["energy_cost_usd"] == 70.0

    readings_res = client.get(f"/api/v1/energy/readings?factory_id={fac_id}", headers=headers)
    assert readings_res.status_code == 200
    assert len(readings_res.json()) >= 1

    summary_res = client.get(f"/api/v1/energy/summary?factory_id={fac_id}", headers=headers)
    assert summary_res.status_code == 200
    assert summary_res.json()["total_kwh"] >= 500.0
    assert summary_res.json()["total_carbon_kg_co2"] >= 200.0

    intensity_res = client.get("/api/v1/energy/intensity", headers=headers)
    assert intensity_res.status_code == 200
    assert len(intensity_res.json()["items"]) >= 1
