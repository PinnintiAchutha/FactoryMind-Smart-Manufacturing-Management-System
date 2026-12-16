import React, { useCallback, useEffect, useState } from "react";
import { Calculator, GitBranch, Play, Plus, ShoppingBag } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { BillOfMaterials, Factory, MRPRun, Product, RawMaterial, Warehouse } from "../types";

export const MrpPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canPlan = hasPermission("production:write");
  const canProcure = hasPermission("inventory:write");

  const [boms, setBoms] = useState<BillOfMaterials[]>([]);
  const [runs, setRuns] = useState<MRPRun[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [materials, setMaterials] = useState<RawMaterial[]>([]);
  const [factories, setFactories] = useState<Factory[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [selectedRun, setSelectedRun] = useState<MRPRun | null>(null);

  const [horizonDays, setHorizonDays] = useState(14);
  const [factoryId, setFactoryId] = useState("");
  const [loading, setLoading] = useState(true);
  const [runningMrp, setRunningMrp] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showBomModal, setShowBomModal] = useState(false);
  const [bomCosting, setBomCosting] = useState<{
    bom_id: number;
    product_name: string | null;
    unit_material_cost: number;
    selling_price: number;
    material_gross_margin_pct: number;
  } | null>(null);

  const [bomForm, setBomForm] = useState({
    product_id: 1,
    version: "v1.1",
    yield_pct: 98,
    notes: "",
    raw_material_id: 1,
    quantity_per_unit: 2.0,
    scrap_allowance_pct: 2.5,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [bomRes, runRes, prodRes, matRes, facRes, whRes] = await Promise.all([
        apiRequest<BillOfMaterials[]>("/mrp/boms"),
        apiRequest<MRPRun[]>("/mrp/runs"),
        apiRequest<Product[]>("/production/products"),
        apiRequest<RawMaterial[]>("/inventory/materials"),
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<Warehouse[]>("/inventory/warehouses"),
      ]);
      setBoms(bomRes);
      setRuns(runRes);
      setProducts(prodRes);
      setMaterials(matRes);
      setFactories(facRes);
      setWarehouses(whRes);
      if (runRes.length > 0) setSelectedRun(runRes[0]);
      if (prodRes.length > 0) setBomForm((f) => ({ ...f, product_id: prodRes[0].id }));
      if (matRes.length > 0) setBomForm((f) => ({ ...f, raw_material_id: matRes[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const executeMrp = async () => {
    setRunningMrp(true);
    try {
      const created = await apiRequest<MRPRun>("/mrp/runs", {
        method: "POST",
        body: JSON.stringify({
          factory_id: factoryId ? Number(factoryId) : null,
          horizon_days: horizonDays,
        }),
      });
      setSelectedRun(created);
      await loadAll();
    } finally {
      setRunningMrp(false);
    }
  };

  const createBom = async (e: React.FormEvent) => {
    e.preventDefault();
    const mat = materials.find((m) => m.id === bomForm.raw_material_id);
    await apiRequest("/mrp/boms", {
      method: "POST",
      body: JSON.stringify({
        product_id: bomForm.product_id,
        version: bomForm.version,
        yield_pct: bomForm.yield_pct,
        notes: bomForm.notes,
        items: [
          {
            raw_material_id: bomForm.raw_material_id,
            quantity_per_unit: bomForm.quantity_per_unit,
            scrap_allowance_pct: bomForm.scrap_allowance_pct,
            unit: mat?.unit || "kg",
          },
        ],
      }),
    });
    setShowBomModal(false);
    loadAll();
  };

  const convertToPo = async (recId: number) => {
    const whId = warehouses[0]?.id;
    if (!whId) return;
    await apiRequest(`/mrp/recommendations/${recId}/convert-po`, {
      method: "POST",
      body: JSON.stringify({ warehouse_id: whId }),
    });
    loadAll();
  };

  const inspectBomCosting = async (bomId: number) => {
    const res = await apiRequest<{
      bom_id: number;
      product_name: string | null;
      unit_material_cost: number;
      selling_price: number;
      material_gross_margin_pct: number;
    }>(`/mrp/boms/${bomId}/costing`);
    setBomCosting(res);
  };

  if (loading && boms.length === 0) return <LoadingState label="Loading BOM & MRP planning engine..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  const activeRecs = selectedRun?.recommendations || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <GitBranch className="w-6 h-6 text-blue-600" />
            Bill of Materials & MRP Planning
          </h1>
          <p className="text-sm text-slate-500">
            Product component recipes, gross-to-net material explosion, shortage costing, and automated PO conversion
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={factoryId}
            onChange={(e) => setFactoryId(e.target.value)}
            className="input-field w-44 text-xs"
            aria-label="MRP factory scope"
          >
            <option value="">All Factories</option>
            {factories.map((f) => (
              <option key={f.id} value={f.id}>{f.name}</option>
            ))}
          </select>
          <input
            type="number"
            min={1}
            max={180}
            value={horizonDays}
            onChange={(e) => setHorizonDays(Number(e.target.value))}
            className="input-field w-24 text-xs"
            aria-label="Planning horizon days"
          />
          {canPlan && (
            <>
              <button onClick={() => setShowBomModal(true)} className="btn-secondary">
                <Plus className="w-4 h-4" /> New BOM
              </button>
              <button onClick={executeMrp} disabled={runningMrp} className="btn-primary">
                <Play className="w-4 h-4" /> {runningMrp ? "Exploding MRP..." : "Run MRP Explosion"}
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <KpiCard label="Active BOMs" value={boms.filter((b) => b.is_active).length} accent="blue" />
        <KpiCard label="MRP Runs" value={runs.length} sublabel={selectedRun ? `Latest: ${selectedRun.run_code}` : "None"} accent="blue" />
        <KpiCard label="Material Shortages" value={selectedRun?.total_shortages || 0} accent={selectedRun && selectedRun.total_shortages > 0 ? "rose" : "emerald"} />
        <KpiCard label="Est. Procurement Cost" value={`$${(selectedRun?.estimated_procurement_cost || 0).toLocaleString()}`} accent="amber" />
      </div>

      {activeRecs.length > 0 && (
        <HorizontalBarChart
          title={`MRP Net Requirement Coverage (${selectedRun?.run_code})`}
          data={activeRecs.map((r) => ({
            label: `${r.material_sku} — ${r.material_name}`,
            value: Math.round(r.net_shortage),
            max: Math.max(Math.round(r.gross_requirement), 1),
            suffix: ` ${r.unit || ""} short`,
            color: r.net_shortage > 0 ? "bg-rose-600" : "bg-emerald-600",
          }))}
        />
      )}

      <div>
        <h2 className="text-lg font-semibold mb-3">
          MRP Material Shortage & Procurement Recommendations {selectedRun ? `(${selectedRun.run_code})` : ""}
        </h2>
        <DataTable
          data={activeRecs}
          pageSize={8}
          columns={[
            { key: "mat", header: "Material", render: (r) => <span className="font-semibold">{r.material_sku} — {r.material_name}</span> },
            { key: "gr", header: "Gross Req", render: (r) => `${r.gross_requirement} ${r.unit || ""}` },
            { key: "av", header: "Available + PO", render: (r) => `${(r.available_stock + r.on_order_qty).toFixed(1)}` },
            { key: "sh", header: "Net Shortage", render: (r) => <span className={r.net_shortage > 0 ? "text-rose-600 font-semibold" : ""}>{r.net_shortage}</span> },
            { key: "sug", header: "Suggested Order", render: (r) => `${r.suggested_order_qty} ($${r.estimated_cost.toLocaleString()})` },
            { key: "st", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
            {
              key: "act",
              header: "Procurement",
              render: (r) =>
                canProcure && r.status === "open" && r.suggested_order_qty > 0 ? (
                  <button
                    onClick={() => convertToPo(r.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded bg-blue-50 text-blue-700 hover:bg-blue-100"
                  >
                    <ShoppingBag className="w-3.5 h-3.5" /> Create PO
                  </button>
                ) : (
                  <span className="text-xs text-slate-400">—</span>
                ),
            },
          ]}
        />
      </div>

      <div>
        <h2 className="text-lg font-semibold mb-3">Registered Bills of Materials (BOM)</h2>
        <DataTable
          data={boms}
          pageSize={6}
          columns={[
            { key: "p", header: "Product", render: (b) => <span className="font-semibold">{b.product_sku} — {b.product_name}</span> },
            { key: "v", header: "Version", render: (b) => b.version },
            { key: "y", header: "Yield %", render: (b) => `${b.yield_pct}%` },
            {
              key: "c",
              header: "Components",
              render: (b) => b.items.map((i) => `${i.material_sku} (${i.quantity_per_unit} ${i.unit})`).join(", "),
            },
            { key: "s", header: "Status", render: (b) => <StatusBadge value={b.is_active ? "active" : "idle"} /> },
            {
              key: "cost",
              header: "Unit Costing",
              render: (b) => (
                <button
                  onClick={() => inspectBomCosting(b.id)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700"
                >
                  <Calculator className="w-3.5 h-3.5" /> View Costing
                </button>
              ),
            },
          ]}
        />
      </div>

      <Modal open={!!bomCosting} title={`BOM Costing Breakdown${bomCosting?.product_name ? ` — ${bomCosting.product_name}` : ""}`} onClose={() => setBomCosting(null)}>
        {bomCosting && (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              <KpiCard label="Unit Material Cost" value={`$${bomCosting.unit_material_cost.toLocaleString()}`} accent="amber" />
              <KpiCard label="Selling Price" value={`$${bomCosting.selling_price.toLocaleString()}`} accent="blue" />
              <KpiCard
                label="Material Gross Margin"
                value={`${bomCosting.material_gross_margin_pct}%`}
                accent={bomCosting.material_gross_margin_pct >= 30 ? "emerald" : "rose"}
              />
            </div>
            <p className="text-xs text-slate-500">
              Computed from active BOM component quantities, raw material unit prices, and configured scrap allowances.
            </p>
          </div>
        )}
      </Modal>

      <Modal open={showBomModal} title="Create Bill of Materials" onClose={() => setShowBomModal(false)}>
        <form onSubmit={createBom} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Finished Product</label>
              <select className="input-field" value={bomForm.product_id} onChange={(e) => setBomForm({ ...bomForm, product_id: Number(e.target.value) })}>
                {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Version</label>
              <input required className="input-field" value={bomForm.version} onChange={(e) => setBomForm({ ...bomForm, version: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Primary Raw Material</label>
            <select className="input-field" value={bomForm.raw_material_id} onChange={(e) => setBomForm({ ...bomForm, raw_material_id: Number(e.target.value) })}>
              {materials.map((m) => <option key={m.id} value={m.id}>{m.sku} — {m.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Qty / Unit</label>
              <input type="number" step="0.1" min={0.1} required className="input-field" value={bomForm.quantity_per_unit} onChange={(e) => setBomForm({ ...bomForm, quantity_per_unit: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Scrap %</label>
              <input type="number" step="0.5" min={0} className="input-field" value={bomForm.scrap_allowance_pct} onChange={(e) => setBomForm({ ...bomForm, scrap_allowance_pct: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Yield %</label>
              <input type="number" step="0.5" min={10} max={100} className="input-field" value={bomForm.yield_pct} onChange={(e) => setBomForm({ ...bomForm, yield_pct: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Bill of Materials</button>
        </form>
      </Modal>
    </div>
  );
};
