"""Tests for machine-level energy consumption and CO2 ranking endpoint."""


def test_machine_energy_consumption_ranking(client, auth_headers):
    headers = auth_headers("admin")
    machines = client.get("/api/v1/machines", headers=headers).json()
    assert len(machines) >= 1
    m = machines[0]

    post = client.post(
        "/api/v1/energy/readings",
        headers=headers,
        json={
            "factory_id": m["factory_id"],
            "machine_id": m["id"],
            "meter_code": "MTR-RANK-1",
            "kwh_consumed": 920.0,
            "peak_kw": 88.0,
            "tariff_usd_per_kwh": 0.15,
        },
    )
    assert post.status_code == 201

    rank = client.get("/api/v1/energy/machines/ranking", headers=headers)
    assert rank.status_code == 200
    items = rank.json()["items"]
    assert len(items) >= 1
    target = next(i for i in items if i["machine_id"] == m["id"])
    assert target["total_kwh"] >= 920.0
