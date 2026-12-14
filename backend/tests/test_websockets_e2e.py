"""Dashboard, WebSocket telemetry, health check, and end-to-end manufacturing workflow tests."""


def test_health_and_dashboard_endpoints(client, auth_headers):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["database"] == "connected"

    headers = auth_headers("admin")
    dash = client.get("/api/v1/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    assert "kpis" in body
    assert "oee_pct" in body["kpis"]
    assert len(body["factory_metrics"]) >= 2

    btl = client.get("/api/v1/dashboard/bottlenecks", headers=headers)
    assert btl.status_code == 200

    matrix = client.get("/api/v1/dashboard/health-matrix", headers=headers)
    assert matrix.status_code == 200
    assert len(matrix.json()["factories"]) >= 2
    assert "readiness_score" in matrix.json()["factories"][0]


def test_websocket_dashboard_stream(client):
    with client.websocket_connect("/api/v1/ws/dashboard") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["event"] == "pong"
