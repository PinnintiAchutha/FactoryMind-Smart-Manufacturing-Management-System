import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { Layout } from "../components/Layout";
import { DataTable, KpiCard, StatusBadge } from "../components/UI";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider, useTheme } from "../context/ThemeContext";
import { AdminPage } from "../pages/AdminPage";
import { CustomersPage } from "../pages/CustomersPage";
import { DashboardPage } from "../pages/DashboardPage";
import { EnergyPage } from "../pages/EnergyPage";
import { FinancePage } from "../pages/FinancePage";
import { InventoryPage } from "../pages/InventoryPage";
import { LogisticsPage } from "../pages/LogisticsPage";
import { MachinesPage } from "../pages/MachinesPage";
import { ProductionPage } from "../pages/ProductionPage";
import { IntelligencePage } from "../pages/IntelligencePage";
import { MrpPage } from "../pages/MrpPage";
import { NotificationsPage } from "../pages/NotificationsPage";
import { QualityPage } from "../pages/QualityPage";
import { ReportsPage } from "../pages/ReportsPage";
import { WorkforcePage } from "../pages/WorkforcePage";

const ThemeProbe = () => {
  const { theme, toggleTheme } = useTheme();
  return (
    <button onClick={toggleTheme} data-testid="theme-btn">
      {theme}
    </button>
  );
};

describe("FactoryMind Frontend Components & Pages", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders LoginPage and supports demo credential quick-fill", () => {
    render(<App />);
    expect(screen.getByText("FactoryMind")).toBeInTheDocument();
    expect(screen.getByText(/Sign In to Plant Console/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Super Admin"));
    const userInput = screen.getByPlaceholderText("admin") as HTMLInputElement;
    expect(userInput.value).toBe("admin");
  });

  it("renders KpiCard, StatusBadge, and DataTable with live search filtering", () => {
    const rows = [
      { code: "MC-01", name: "CNC Alpha" },
      { code: "MC-02", name: "Laser Welder" },
    ];
    render(
      <div>
        <KpiCard label="Enterprise OEE" value="88.4%" sublabel="Nominal" />
        <StatusBadge value="in_progress" />
        <DataTable
          data={rows}
          searchFilter={(r, q) => r.name.toLowerCase().includes(q)}
          columns={[
            { key: "code", header: "Code", render: (r) => r.code },
            { key: "name", header: "Name", render: (r) => r.name },
          ]}
        />
      </div>
    );
    expect(screen.getByText("Enterprise OEE")).toBeInTheDocument();
    expect(screen.getByText("88.4%")).toBeInTheDocument();
    expect(screen.getByText("in progress")).toBeInTheDocument();

    const search = screen.getByPlaceholderText("Search records...");
    fireEvent.change(search, { target: { value: "Laser" } });
    expect(screen.queryByText("CNC Alpha")).not.toBeInTheDocument();
    expect(screen.getByText("Laser Welder")).toBeInTheDocument();
  });

  it("toggles light and dark theme via ThemeProvider", () => {
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    );
    const btn = screen.getByTestId("theme-btn");
    expect(btn.textContent).toBe("light");
    fireEvent.click(btn);
    expect(btn.textContent).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("renders ReportsPage with date filters and preview table", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/organizations/factories")) {
        return new Response(JSON.stringify([{ id: 1, code: "FAC-1", name: "Pune Plant", location: "Pune", country: "India", timezone: "UTC", daily_capacity_units: 5000, is_active: true }]), { status: 200 });
      }
      if (u.endsWith("/reports")) {
        return new Response(
          JSON.stringify({ reports: [{ report_type: "production", title: "Production Orders", description: "Throughput and scrap compliance" }] }),
          { status: 200 }
        );
      }
      return new Response(
        JSON.stringify({
          title: "Production Performance Report",
          headers: ["Order #", "Product", "Factory", "Target", "Completed", "Scrap", "Priority", "Status", "Due Date"],
          rows: [["PO-101", "Hydraulic Valve", "Pune Plant", 500, 420, 4, "high", "in_progress", "2026-12-20"]],
          row_count: 1,
        }),
        { status: 200 }
      );
    });

    render(<ReportsPage />);
    await waitFor(() => expect(screen.getByText("Production Performance Report")).toBeInTheDocument());
    expect(screen.getByText(/Throughput and scrap compliance/i)).toBeInTheDocument();
    expect(screen.getByLabelText("Start date")).toBeInTheDocument();
    expect(screen.getByLabelText("End date")).toBeInTheDocument();
    expect(screen.getAllByText("PO-101").length).toBeGreaterThanOrEqual(1);
  });

  it("renders IntelligencePage and runs a local ML prediction", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/ml/models/machine_failure/features")) {
        return new Response(JSON.stringify({ model_key: "machine_failure", features: [{ feature: "temperature_c", importance: 0.42 }] }), { status: 200 });
      }
      if (u.includes("/ml/models")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              model_key: "machine_failure",
              display_name: "Machine Failure Predictor",
              algorithm: "RandomForestClassifier",
              task_type: "classification",
              version: "1.0.0",
              training_rows: 1200,
              validation_metrics: { accuracy: 0.94 },
              feature_names: ["temperature_c"],
              trained_at: new Date().toISOString(),
              is_active: true,
            },
          ]),
          { status: 200 }
        );
      }
      if (u.includes("/ml/insights")) {
        return new Response(JSON.stringify({ recommendations: ["Inspect CNC-02 spindle."] }), { status: 200 });
      }
      if (u.includes("/machines")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (u.includes("/ml/predict/machine-failure")) {
        return new Response(
          JSON.stringify({
            prediction_source: "local_sklearn_inference",
            prediction: { failure_probability: 0.81, risk_level: "high", estimated_health_score: 42.0 },
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(
      <AuthProvider>
        <IntelligencePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getAllByText("Machine Failure Predictor").length).toBeGreaterThanOrEqual(1));
    fireEvent.click(screen.getByText(/Run Local ML Prediction/i));
    await waitFor(() => expect(screen.getByText(/local_sklearn_inference/i)).toBeInTheDocument());
  });

  it("renders MrpPage with BOMs and MRP recommendations", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/mrp/boms")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              product_id: 1,
              product_sku: "PRD-01",
              product_name: "Hydraulic Spindle",
              version: "v1.0",
              is_active: true,
              yield_pct: 98,
              notes: null,
              created_at: new Date().toISOString(),
              items: [{ id: 1, raw_material_id: 1, quantity_per_unit: 2.5, scrap_allowance_pct: 3, unit: "kg", material_sku: "MAT-AL6061", material_name: "Aluminum", unit_cost: 6.4 }],
            },
          ]),
          { status: 200 }
        );
      }
      if (u.includes("/mrp/runs")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              run_code: "MRP-261214-ABC",
              factory_id: null,
              horizon_days: 14,
              status: "completed",
              orders_analyzed: 2,
              total_shortages: 1,
              estimated_procurement_cost: 3200,
              created_by: "system",
              created_at: new Date().toISOString(),
              recommendations: [
                {
                  id: 1,
                  mrp_run_id: 1,
                  raw_material_id: 1,
                  material_sku: "MAT-AL6061",
                  material_name: "Aluminum",
                  unit: "kg",
                  gross_requirement: 800,
                  available_stock: 300,
                  on_order_qty: 0,
                  net_shortage: 500,
                  suggested_order_qty: 500,
                  recommended_supplier_id: 1,
                  supplier_name: "Apex Alloys",
                  estimated_cost: 3200,
                  status: "open",
                  purchase_order_id: null,
                },
              ],
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <MrpPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Bill of Materials & MRP Planning/i)).toBeInTheDocument());
    expect(screen.getAllByText(/MRP-261214-ABC/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/MAT-AL6061/i).length).toBeGreaterThanOrEqual(1);
  });

  it("renders FinancePage with cost summary and budget variance", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/finance/summary")) {
        return new Response(
          JSON.stringify({
            recognized_revenue_usd: 164000,
            procurement_spend_usd: 4800,
            labor_cost_usd: 12000,
            maintenance_spend_usd: 1500,
            scrap_loss_usd: 800,
            ledger_cost_usd: 28290,
            total_operating_cost_usd: 47390,
            gross_profit_usd: 116610,
            gross_margin_pct: 71.1,
            budget_variance: [
              { budget_id: 1, fiscal_period: "2026-12", cost_center: "Pune Precision Machining", category: "energy", allocated_usd: 12000, actual_usd: 7840, variance_usd: 4160, status: "on_track" },
            ],
          }),
          { status: 200 }
        );
      }
      if (u.includes("/finance/profitability")) {
        return new Response(JSON.stringify({ items: [{ order_id: 1, order_number: "PO-2026-001", product_name: "Hydraulic Spindle", status: "in_progress", units: 420, scrap_units: 8, estimated_revenue_usd: 102900, total_cost_usd: 54000, estimated_profit_usd: 48900, margin_pct: 47.5 }] }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <FinancePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Financial Management & Cost Accounting/i)).toBeInTheDocument());
    expect(screen.getByText(/PO-2026-001/i)).toBeInTheDocument();
  });

  it("renders QualityPage with SPC capability and Pareto chart", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/quality/summary")) {
        return new Response(JSON.stringify({ total_inspections: 2, overall_pass_rate_pct: 94.5, avg_quality_score: 90.0, total_rejected_units: 11 }), { status: 200 });
      }
      if (u.includes("/quality/spc")) {
        return new Response(
          JSON.stringify({
            sample_count: 2,
            mean_score_pct: 90.0,
            ucl_pct: 100.0,
            lcl_pct: 66.0,
            cpk_estimate: 0.417,
            out_of_control_count: 0,
            pareto_defects: [{ defect_type: "dimensional", quantity: 9, share_pct: 100 }],
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <QualityPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Statistical Process Control \(SPC\) Capability/i)).toBeInTheDocument());
    expect(screen.getByText(/Pareto Defect Breakdown/i)).toBeInTheDocument();
  });

  it("renders WorkforcePage with skill coverage and department productivity", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/workforce/analytics/departments")) {
        return new Response(JSON.stringify({ items: [{ department_id: 1, code: "CNC", name: "CNC Machining", headcount: 2, avg_productivity_score: 94, target_efficiency_pct: 90, meets_target: true }] }), { status: 200 });
      }
      if (u.includes("/workforce/analytics")) {
        return new Response(JSON.stringify({ total_employees: 2, avg_productivity_score: 94, attendance_rate_pct: 100, total_overtime_hours: 1, skill_distribution: { PLC: 2 } }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <WorkforcePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Department Productivity vs Target/i)).toBeInTheDocument());
  });

  it("renders AdminPage with plant registry and governance shell", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).includes("/organizations/factories")) {
        return new Response(JSON.stringify([{ id: 1, code: "FAC-1", name: "Pune Plant", location: "Pune", country: "India", timezone: "UTC", daily_capacity_units: 5000, is_active: true }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <AdminPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Registered Manufacturing Plants/i)).toBeInTheDocument());
    expect(screen.getByText("FAC-1")).toBeInTheDocument();
  });

  it("renders InventoryPage with valuation and supplier scorecards", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/inventory/valuation")) {
        return new Response(JSON.stringify({ total_valuation_usd: 42500, by_warehouse: { Pune: 42500 } }), { status: 200 });
      }
      if (u.includes("/inventory/suppliers/scorecards")) {
        return new Response(JSON.stringify({ items: [{ supplier_id: 1, code: "SUP-1", name: "Apex Alloys", reliability_score: 96.5, lead_time_days: 5, tier: "preferred", total_spend_usd: 4800 }] }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <InventoryPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Supplier Reliability Scorecards/i)).toBeInTheDocument());
    expect(screen.getByText("Apex Alloys")).toBeInTheDocument();
  });

  it("renders MachinesPage with maintenance cost KPIs and anomaly count", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/machines/sensors/anomalies")) {
        return new Response(JSON.stringify([{ id: 1, machine_id: 1, temperature_c: 98, vibration_mm_s: 7.5, pressure_bar: 9, rpm: 1500, power_kw: 25, anomaly_flag: true, recorded_at: new Date().toISOString() }]), { status: 200 });
      }
      if (u.includes("/maintenance/analytics/costs")) {
        return new Response(JSON.stringify({ total_tickets: 3, open_tickets: 1, total_cost_usd: 1450, by_type: {} }), { status: 200 });
      }
      if (u.includes("/maintenance/recommendations")) {
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (u.includes("/machines") && !u.includes("/sensors") && !u.includes("/downtime")) {
        return new Response(JSON.stringify([{ id: 1, machine_code: "MC-01", name: "CNC 5-Axis", machine_type: "CNC", status: "running", utilization_pct: 85, health_score: 91, failure_risk_level: "low", operating_hours: 1200, factory_id: 1, department_id: 1 }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <MachinesPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Maintenance Spend/i)).toBeInTheDocument());
    expect(screen.getByText("$1,450")).toBeInTheDocument();
  });

  it("renders ProductionPage with scrap analytics KPI strip", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/production/orders")) {
        return new Response(JSON.stringify({ items: [{ id: 1, order_number: "PO-001", product_id: 1, factory_id: 1, target_quantity: 500, completed_quantity: 420, scrap_quantity: 8, priority: "high", status: "in_progress", due_date: new Date().toISOString(), product_name: "Hydraulic Spindle", factory_name: "Pune" }], total: 1, page: 1, page_size: 100, total_pages: 1 }), { status: 200 });
      }
      if (u.includes("/production/analytics/scrap")) {
        return new Response(JSON.stringify({ total_completed_units: 1200, total_scrap_units: 24, scrap_rate_pct: 1.96, total_scrap_cost_usd: 1560, top_scrap_orders: [] }), { status: 200 });
      }
      if (u.includes("/production/capacity")) {
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <ProductionPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Scrap Cost Impact/i)).toBeInTheDocument());
    expect(screen.getByText("$1,560")).toBeInTheDocument();
  });

  it("renders CustomersPage with revenue by customer tier chart", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/customers/reports/summary")) {
        return new Response(JSON.stringify({ total_customers: 4, total_orders: 9, total_revenue_usd: 82000, on_time_delivery_pct: 96.5 }), { status: 200 });
      }
      if (u.includes("/customers/reports/by-tier")) {
        return new Response(JSON.stringify({ items: [{ tier: "enterprise", customer_count: 2, order_count: 5, revenue_usd: 58000 }, { tier: "standard", customer_count: 2, order_count: 4, revenue_usd: 24000 }] }), { status: 200 });
      }
      if (u.includes("/customers/orders")) {
        return new Response(JSON.stringify([{ id: 1, order_number: "CO-101", customer_id: 1, product_id: 1, quantity: 20, total_amount: 12000, priority: "high", status: "confirmed", delivery_due_date: new Date().toISOString() }]), { status: 200 });
      }
      if (u.includes("/customers")) {
        return new Response(JSON.stringify([{ id: 1, customer_code: "CUS-01", name: "OmniMech Industries", industry: "Automotive", contact_name: "A. Rao", email: "arao@omnimech.example", tier: "enterprise" }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <CustomersPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Revenue by Customer Tier/i)).toBeInTheDocument());
    expect(screen.getByText("OmniMech Industries")).toBeInTheDocument();
  });

  it("renders NotificationsPage with alert summary KPI cards", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/notifications/summary")) {
        return new Response(
          JSON.stringify({
            total: 12,
            unread: 4,
            by_category: { low_stock: 5, machine_risk: 4, quality_failure: 3 },
            by_severity: { critical: 2, warning: 6, info: 4 },
          }),
          { status: 200 }
        );
      }
      if (u.includes("/notifications/preferences")) {
        return new Response(JSON.stringify({ low_stock_alerts: true, maintenance_alerts: true, quality_alerts: true, delay_alerts: true }), { status: 200 });
      }
      if (u.includes("/notifications")) {
        return new Response(JSON.stringify([{ id: 1, title: "Low Aluminum Stock", message: "MAT-AL6061 below safety threshold", category: "low_stock", severity: "critical", is_read: false, created_at: new Date().toISOString() }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <NotificationsPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Total Alerts/i)).toBeInTheDocument());
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText(/Low Aluminum Stock/i)).toBeInTheDocument();
  });

  it("inspects BOM unit costing breakdown modal on MrpPage", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/mrp/boms/1/costing")) {
        return new Response(
          JSON.stringify({
            bom_id: 1,
            product_name: "Hydraulic Spindle",
            unit_material_cost: 24.5,
            selling_price: 120.0,
            material_gross_margin_pct: 79.58,
          }),
          { status: 200 }
        );
      }
      if (u.includes("/mrp/boms")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              product_id: 1,
              product_sku: "PRD-01",
              product_name: "Hydraulic Spindle",
              version: "v1.0",
              is_active: true,
              yield_pct: 98,
              notes: null,
              created_at: new Date().toISOString(),
              items: [{ id: 1, raw_material_id: 1, quantity_per_unit: 2.5, scrap_allowance_pct: 3, unit: "kg", material_sku: "MAT-AL6061", material_name: "Aluminum", unit_cost: 6.4 }],
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <MrpPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/View Costing/i)).toBeInTheDocument());
    fireEvent.click(screen.getByText(/View Costing/i));
    await waitFor(() => expect(screen.getByText(/BOM Costing Breakdown/i)).toBeInTheDocument());
    expect(screen.getByText("79.58%")).toBeInTheDocument();
  });

  it("renders LogisticsPage with SLA KPI cards and shipment table", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/shipments/analytics/on-time")) {
        return new Response(
          JSON.stringify({ total_shipments: 6, delivered_count: 4, in_transit_count: 2, delayed_count: 0, on_time_rate_pct: 97.5, total_freight_usd: 3200 }),
          { status: 200 }
        );
      }
      if (u.includes("/shipments")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              shipment_number: "SHP-2612-AA1",
              direction: "outbound",
              customer_order_id: 1,
              purchase_order_id: null,
              warehouse_id: 1,
              carrier: "Maersk Ground",
              tracking_code: "MSK-4455",
              status: "in_transit",
              freight_cost_usd: 650,
              weight_kg: 310,
              dispatched_at: null,
              expected_arrival: new Date().toISOString(),
              delivered_at: null,
              notes: null,
              created_at: new Date().toISOString(),
              events: [{ id: 1, shipment_id: 1, location: "Hub A", event_status: "in_transit", details: null, occurred_at: new Date().toISOString() }],
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <LogisticsPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Supply Chain Logistics & ASN Tracking/i)).toBeInTheDocument());
    expect(screen.getByText("SHP-2612-AA1")).toBeInTheDocument();
    expect(screen.getByText("97.5%")).toBeInTheDocument();
  });

  it("renders EnergyPage with sustainability KPIs and carbon intensity chart", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/energy/summary")) {
        return new Response(
          JSON.stringify({ total_readings: 4, total_kwh: 2400, max_peak_kw: 82, avg_power_factor: 0.96, total_carbon_kg_co2: 1008, total_energy_cost_usd: 288 }),
          { status: 200 }
        );
      }
      if (u.includes("/energy/intensity")) {
        return new Response(
          JSON.stringify({ items: [{ factory_id: 1, factory_name: "Pune Plant", total_kwh: 2400, completed_units: 1200, kwh_per_unit: 2.0, carbon_kg_co2: 1008, energy_cost_usd: 288 }] }),
          { status: 200 }
        );
      }
      if (u.includes("/energy/readings")) {
        return new Response(
          JSON.stringify([{ id: 1, factory_id: 1, machine_id: 1, meter_code: "MTR-CNC-01", kwh_consumed: 620, peak_kw: 78, power_factor: 0.97, carbon_kg_co2: 260.4, tariff_usd_per_kwh: 0.12, energy_cost_usd: 74.4, shift_label: "day", recorded_at: new Date().toISOString() }]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <EnergyPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Energy & Sustainability Telemetry/i)).toBeInTheDocument());
    expect(screen.getByText("MTR-CNC-01")).toBeInTheDocument();
    expect(screen.getByText(/Plant Carbon Emissions/i)).toBeInTheDocument();
  });

  it("renders DashboardPage with multi-factory operational readiness matrix", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/dashboard/health-matrix")) {
        return new Response(
          JSON.stringify({
            factories: [
              { factory_id: 1, code: "FAC-PNQ", name: "Pune Smart Hub", machine_count: 6, avg_machine_health: 91.5, running_pct: 83.3, open_maintenance_tickets: 1, active_orders: 4, readiness_score: 85.7 },
            ],
          }),
          { status: 200 }
        );
      }
      if (u.includes("/dashboard/bottlenecks")) {
        return new Response(JSON.stringify({ bottlenecks: [] }), { status: 200 });
      }
      if (u.includes("/dashboard/summary")) {
        return new Response(
          JSON.stringify({
            kpis: { oee_pct: 84.2, availability_pct: 91, performance_pct: 94, quality_pass_rate_pct: 98.5, total_machines: 6, active_production_orders: 4, total_units_produced: 2400, total_units_target: 3000, open_maintenance_tickets: 1, low_stock_items: 0, inventory_valuation_usd: 120000, open_customer_orders: 3, customer_order_value_usd: 45000 },
            machine_status_breakdown: { running: 5, idle: 1, maintenance: 0, down: 0 },
            factory_metrics: [],
            recent_orders: [],
            unread_alerts: 2,
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <DashboardPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Multi-Factory Operational Readiness Matrix/i)).toBeInTheDocument());
    expect(screen.getByText(/FAC-PNQ — Pune Smart Hub/i)).toBeInTheDocument();
    expect(screen.getByText("85.7%")).toBeInTheDocument();
  });

  it("renders FinancePage AR aging summary and customer invoices", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/finance/summary")) {
        return new Response(
          JSON.stringify({ recognized_revenue_usd: 50000, total_operating_cost_usd: 30000, scrap_loss_usd: 500, gross_profit_usd: 20000, gross_margin_pct: 40, procurement_spend_usd: 15000, labor_cost_usd: 8000, ledger_cost_usd: 5000, maintenance_spend_usd: 1500, budget_variance: [] }),
          { status: 200 }
        );
      }
      if (u.includes("/finance/profitability")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/finance/aging")) {
        return new Response(
          JSON.stringify({ open_invoice_count: 1, total_receivable_usd: 4200, buckets: { current: 0, "1_30_days": 0, "31_60_days": 4200, over_60_days: 0 } }),
          { status: 200 }
        );
      }
      if (u.includes("/finance/invoices")) {
        return new Response(
          JSON.stringify([{ id: 1, invoice_number: "INV-2612-8811", customer_id: 1, amount_usd: 4200, paid_amount_usd: 0, issued_at: new Date().toISOString(), due_date: new Date().toISOString(), status: "open" }]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <FinancePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Accounts Receivable Aging & Customer Invoices/i)).toBeInTheDocument());
    expect(screen.getByText("INV-2612-8811")).toBeInTheDocument();
    expect(screen.getAllByText(/4,200/).length).toBeGreaterThanOrEqual(1);
  });

  it("renders IntelligencePage drift monitor and executes fleet batch risk scan", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const u = String(url);
      if (u.includes("/ml/models") && !u.includes("/features")) {
        return new Response(JSON.stringify([{ id: 1, model_key: "machine_failure", display_name: "Failure Classifier", algorithm: "RandomForest", task_type: "classification", version: "1.0.0", training_rows: 1500, validation_metrics: { accuracy: 0.94 }, feature_names: ["temperature_c"], trained_at: new Date().toISOString() }]), { status: 200 });
      }
      if (u.includes("/ml/insights")) return new Response(JSON.stringify({ recommendations: ["Nominal"] }), { status: 200 });
      if (u.includes("/ml/drift")) {
        return new Response(JSON.stringify({ live_sample_count: 10, drift_alert_count: 0, overall_status: "stable", features: [{ feature: "temperature_c", z_shift: 0.24, drift_detected: false }] }), { status: 200 });
      }
      if (u.includes("/ml/predict/batch-machine-failure") && init?.method === "POST") {
        return new Response(JSON.stringify({ model_key: "machine_failure", machines_scored: 2, high_risk_count: 1, predictions: [{ machine_code: "MC-09", machine_name: "Laser Press", failure_probability: 0.81, risk_level: "high" }] }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <IntelligencePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Telemetry Drift Monitor/i)).toBeInTheDocument());
    fireEvent.click(screen.getByText(/Scan Fleet Risk/i));
    await waitFor(() => expect(screen.getByText(/Fleet Failure Scan/i)).toBeInTheDocument());
    expect(screen.getByText(/MC-09 — Laser Press/i)).toBeInTheDocument();
  });

  it("renders WorkforcePage operator certifications and training sessions", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/workforce/analytics/departments")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/workforce/shifts/coverage")) return new Response(JSON.stringify({ total_assignments: 6, unique_operators_by_shift: { morning: 3, afternoon: 2, night: 1 } }), { status: 200 });
      if (u.includes("/workforce/analytics")) return new Response(JSON.stringify({ total_employees: 3, avg_productivity_score: 91, attendance_rate_pct: 98, total_overtime_hours: 4, skill_distribution: {} }), { status: 200 });
      if (u.includes("/workforce/certifications")) {
        return new Response(JSON.stringify([{ id: 1, employee_id: 1, certification_name: "CNC-5Axis L2", machine_category: "CNC", issued_on: "2026-01-01", expires_on: "2027-01-01", status: "active" }]), { status: 200 });
      }
      if (u.includes("/workforce/training")) {
        return new Response(JSON.stringify([{ id: 1, employee_id: 1, course_title: "ISO Safety LOTO", instructor: "K. Nair", session_date: "2026-12-01", duration_hours: 3, passed: true }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <WorkforcePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Operator Certifications & Expiry/i)).toBeInTheDocument());
    expect(screen.getByText("CNC-5Axis L2")).toBeInTheDocument();
    expect(screen.getByText("ISO Safety LOTO")).toBeInTheDocument();
    expect(screen.getByText("AM: 3")).toBeInTheDocument();
  });

  it("renders MachinesPage spare parts stock and MTBF reliability table", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/machines/sensors/anomalies")) return new Response(JSON.stringify([]), { status: 200 });
      if (u.includes("/machines/calibrations/overdue")) return new Response(JSON.stringify([{ id: 1, machine_id: 1, standard_reference: "ISO-230", passed: false }]), { status: 200 });
      if (u.includes("/maintenance/spare-parts")) {
        return new Response(JSON.stringify([{ id: 1, part_number: "SP-BRG-6205", name: "Spindle Bearing", compatible_machine_type: "CNC", quantity_on_hand: 8, reorder_point: 3, unit_cost_usd: 45 }]), { status: 200 });
      }
      if (u.includes("/maintenance/analytics/mtbf")) {
        return new Response(JSON.stringify({ items: [{ machine_id: 1, machine_code: "MC-01", machine_name: "CNC", operating_hours: 1200, failure_events: 1, mtbf_hours: 1200, mttr_hours: 2.5 }] }), { status: 200 });
      }
      if (u.includes("/maintenance/analytics/costs")) return new Response(JSON.stringify({ total_tickets: 1, open_tickets: 0, total_cost_usd: 450, by_type: {} }), { status: 200 });
      if (u.includes("/maintenance/recommendations")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/machines") && !u.includes("/sensors") && !u.includes("/downtime")) {
        return new Response(JSON.stringify([{ id: 1, machine_code: "MC-01", name: "CNC 5-Axis", machine_type: "CNC", status: "running", utilization_pct: 85, health_score: 91, failure_risk_level: "low", operating_hours: 1200, factory_id: 1, department_id: 1 }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <MachinesPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/MRO Spare Parts Stock/i)).toBeInTheDocument());
    expect(screen.getByText("SP-BRG-6205")).toBeInTheDocument();
    expect(screen.getByText(/Overdue Calibrations \(1\)/i)).toBeInTheDocument();
  });

  it("renders QualityPage AQL sampling plans and calculates lot sample", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/quality/sampling-plans/calculate")) {
        return new Response(JSON.stringify({ lot_size: 500, aql_pct: 1.5, recommended_sample_size: 25, accept_number: 0, reject_number: 1 }), { status: 200 });
      }
      if (u.includes("/quality/sampling-plans")) {
        return new Response(JSON.stringify([{ id: 1, plan_code: "AQL-STD-15", product_category: "Hydraulic", inspection_level: "Level-II", aql_limit_pct: 1.5, sample_ratio_pct: 5, min_sample_size: 10, is_active: true }]), { status: 200 });
      }
      if (u.includes("/quality/defects/root-causes")) {
        return new Response(JSON.stringify({ total_defect_records: 3, total_defective_units: 12, by_severity: { critical: 2, major: 6, minor: 4 }, by_disposition: {}, open_capa_count: 1, closed_capa_count: 4 }), { status: 200 });
      }
      if (u.includes("/quality/summary")) return new Response(JSON.stringify({ total_inspections: 4, overall_pass_rate_pct: 98, total_rejected_units: 2, avg_quality_score: 97 }), { status: 200 });
      if (u.includes("/quality/spc")) return new Response(JSON.stringify({ sample_count: 4, mean_score_pct: 97, lcl_pct: 90, ucl_pct: 100, cpk_estimate: 1.6, out_of_control_count: 0, pareto_defects: [] }), { status: 200 });
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <QualityPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText("AQL-STD-15")).toBeInTheDocument());
    expect(screen.getByText("Closed CAPA: 4")).toBeInTheDocument();
    fireEvent.click(screen.getByText(/Calculate Sample/i));
    await waitFor(() => expect(screen.getByText(/Recommended Sample:/i)).toBeInTheDocument());
  });

  it("renders InventoryPage inter-warehouse transfers and supplier RFQ quotes", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/inventory/suppliers/scorecards")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/inventory/warehouses/summary")) return new Response(JSON.stringify({ items: [{ warehouse_id: 1, code: "WH-PNQ", name: "Pune Central", sku_count: 8, low_stock_skus: 0, valuation_usd: 38000 }] }), { status: 200 });
      if (u.includes("/inventory/valuation")) return new Response(JSON.stringify({ total_valuation_usd: 45000, low_stock_count: 1 }), { status: 200 });
      if (u.includes("/inventory/transfers")) {
        return new Response(JSON.stringify([{ id: 1, transfer_number: "TRF-2612-01", source_warehouse_id: 1, destination_warehouse_id: 2, raw_material_id: 1, quantity: 50, status: "pending" }]), { status: 200 });
      }
      if (u.includes("/inventory/quotes")) {
        return new Response(JSON.stringify([{ id: 1, quote_code: "RFQ-AL6061", supplier_id: 1, raw_material_id: 1, unit_price_usd: 6.2, lead_time_days: 5, min_order_qty: 100, status: "active" }]), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <InventoryPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Inter-Warehouse Stock Transfers/i)).toBeInTheDocument());
    expect(screen.getByText("TRF-2612-01")).toBeInTheDocument();
    expect(screen.getByText("RFQ-AL6061")).toBeInTheDocument();
    expect(screen.getByText(/Warehouse Inventory Valuation/i)).toBeInTheDocument();
  });

  it("renders CustomersPage SLA and credit utilization alerts", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/customers/reports/summary")) return new Response(JSON.stringify({ total_customers: 2, total_orders: 3, total_revenue_usd: 35000, on_time_delivery_pct: 92 }), { status: 200 });
      if (u.includes("/customers/reports/by-tier")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/customers/reports/sla-risk")) {
        return new Response(
          JSON.stringify({
            overdue_order_count: 1,
            at_risk_48h_count: 2,
            credit_alert_count: 1,
            credit_alerts: [{ customer_id: 9, customer_name: "Titan Aero", open_exposure_usd: 9500, credit_limit_usd: 10000, utilization_pct: 95 }],
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <CustomersPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Order SLA & Customer Credit Risk Monitor/i)).toBeInTheDocument());
    expect(screen.getByText("Titan Aero")).toBeInTheDocument();
  });

  it("renders AdminPage Export Audit CSV action button", async () => {
    localStorage.setItem("fm_access_token", "test-token");
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/auth/me")) {
        return new Response(JSON.stringify({ id: 1, username: "admin", full_name: "Admin", permissions: ["admin:read", "admin:write"] }), { status: 200 });
      }
      if (u.includes("/admin/audit-logs") && !u.includes("summary")) return new Response(JSON.stringify({ items: [], total: 0, page: 1, page_size: 25, total_pages: 1 }), { status: 200 });
      if (u.includes("/admin/users")) return new Response(JSON.stringify({ items: [], total: 0, page: 1, page_size: 25, total_pages: 1 }), { status: 200 });
      if (u.includes("/admin/backups")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (u.includes("/admin/database/stats")) return new Response(JSON.stringify({ dialect: "sqlite", table_count: 30, total_rows: 200, tables: {} }), { status: 200 });
      if (u.includes("/admin/audit-logs/summary")) return new Response(JSON.stringify({ total_events: 10 }), { status: 200 });
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <AdminPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText(/Export Audit CSV/i)).toBeInTheDocument());
  });

  it("inspects order cycle time estimate modal on ProductionPage", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/production/orders/1/cycle-estimate")) {
        return new Response(
          JSON.stringify({
            order_id: 1,
            order_number: "PO-001",
            target_quantity: 500,
            routing_step_count: 2,
            source: "routing_steps",
            total_setup_minutes: 40,
            run_minutes_per_unit: 3.0,
            total_estimated_hours: 25.67,
          }),
          { status: 200 }
        );
      }
      if (u.includes("/production/orders")) {
        return new Response(JSON.stringify({ items: [{ id: 1, order_number: "PO-001", product_id: 1, factory_id: 1, target_quantity: 500, completed_quantity: 420, scrap_quantity: 8, priority: "high", status: "in_progress", due_date: new Date().toISOString(), product_name: "Hydraulic Spindle", factory_name: "Pune" }], total: 1, page: 1, page_size: 100, total_pages: 1 }), { status: 200 });
      }
      if (u.includes("/production/analytics/scrap")) return new Response(JSON.stringify({ total_completed_units: 420, total_scrap_units: 8, scrap_rate_pct: 1.87, total_scrap_cost_usd: 520, top_scrap_orders: [] }), { status: 200 });
      if (u.includes("/production/capacity")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <AuthProvider>
        <ProductionPage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getByText("Estimate")).toBeInTheDocument());
    fireEvent.click(screen.getByText("Estimate"));
    await waitFor(() => expect(screen.getByText(/Order Cycle Estimate/i)).toBeInTheDocument());
    expect(screen.getByText("25.67 h")).toBeInTheDocument();
  });

  it("catches render exceptions inside ErrorBoundary and recovers on retry", () => {
    const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    let shouldThrow = true;
    const FaultyWidget = () => {
      if (shouldThrow) {
        throw new Error("Simulated telemetry crash");
      }
      return <div>Recovered Telemetry</div>;
    };

    render(
      <ErrorBoundary>
        <FaultyWidget />
      </ErrorBoundary>
    );

    expect(screen.getByText("Workspace View Interrupted")).toBeInTheDocument();
    expect(screen.getByText("Simulated telemetry crash")).toBeInTheDocument();

    shouldThrow = false;
    fireEvent.click(screen.getByRole("button", { name: /Retry Workspace Render/i }));
    expect(screen.getByText("Recovered Telemetry")).toBeInTheDocument();
    consoleSpy.mockRestore();
  });

  it("exposes accessible ARIA controls in Layout navigation shell", async () => {
    localStorage.setItem("fm_access_token", "test-token");
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/auth/me")) {
        return new Response(JSON.stringify({ id: 1, username: "admin", email: "admin@factorymind.io", full_name: "Admin", permissions: ["admin:read"] }), { status: 200 });
      }
      if (u.includes("/notifications")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <Layout />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    const openBtn = await screen.findByRole("button", { name: /Open navigation menu/i });
    expect(openBtn).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(openBtn);
    expect(openBtn).toHaveAttribute("aria-expanded", "true");

    expect(screen.getByRole("button", { name: /Close navigation menu/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sign out of FactoryMind/i })).toBeInTheDocument();

    const themeBtn = screen.getByRole("button", { name: /Switch to dark theme/i });
    expect(themeBtn).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(themeBtn);
    expect(screen.getByRole("button", { name: /Switch to light theme/i })).toHaveAttribute("aria-pressed", "true");
  });
});
