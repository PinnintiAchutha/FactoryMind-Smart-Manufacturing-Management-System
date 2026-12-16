import React, { useCallback, useEffect, useState } from "react";
import { ArrowDownUp, Check, PackagePlus, ShoppingBag } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { InventoryItem, PurchaseOrder, RawMaterial, Supplier, Warehouse } from "../types";

export const InventoryPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("inventory:write");

  const [items, setItems] = useState<InventoryItem[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [materials, setMaterials] = useState<RawMaterial[]>([]);
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>([]);
  const [movements, setMovements] = useState<any[]>([]);
  const [scorecards, setScorecards] = useState<any[]>([]);
  const [transfers, setTransfers] = useState<any[]>([]);
  const [quotes, setQuotes] = useState<any[]>([]);
  const [whSummary, setWhSummary] = useState<any[]>([]);
  const [valuation, setValuation] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showMoveModal, setShowMoveModal] = useState(false);
  const [showPOModal, setShowPOModal] = useState(false);
  const [showMatModal, setShowMatModal] = useState(false);

  const [matForm, setMatForm] = useState({
    sku: "",
    name: "",
    category: "Metals",
    unit: "kg",
    unit_cost: 12.5,
    reorder_point: 200,
    safety_stock: 100,
    supplier_id: 1,
  });

  const [moveForm, setMoveForm] = useState({
    inventory_item_id: 1,
    movement_type: "inbound",
    quantity: 100,
    reference_number: "GRN-MANUAL",
    notes: "",
  });

  const [poForm, setPoForm] = useState({
    supplier_id: 1,
    warehouse_id: 1,
    raw_material_id: 1,
    quantity: 500,
    unit_cost: 6.4,
    expected_delivery: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 16),
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [invRes, whRes, supRes, matRes, poRes, valRes, movRes, scRes, trRes, qtRes, whSum] = await Promise.all([
        apiRequest<InventoryItem[]>("/inventory/items"),
        apiRequest<Warehouse[]>("/inventory/warehouses"),
        apiRequest<Supplier[]>("/inventory/suppliers"),
        apiRequest<RawMaterial[]>("/inventory/materials"),
        apiRequest<PurchaseOrder[]>("/inventory/purchase-orders"),
        apiRequest<any>("/inventory/valuation"),
        apiRequest<any[]>("/inventory/movements?limit=50"),
        apiRequest<{ items: any[] }>("/inventory/suppliers/scorecards"),
        apiRequest<any[]>("/inventory/transfers").catch(() => []),
        apiRequest<any[]>("/inventory/quotes").catch(() => []),
        apiRequest<{ items: any[] }>("/inventory/warehouses/summary").catch(() => ({ items: [] })),
      ]);
      setItems(invRes);
      setWarehouses(whRes);
      setSuppliers(supRes);
      setMaterials(matRes);
      setPurchaseOrders(poRes);
      setValuation(valRes);
      setMovements(movRes);
      setScorecards(scRes.items || []);
      setTransfers(trRes || []);
      setQuotes(qtRes || []);
      setWhSummary(whSum?.items || []);
      if (invRes.length) setMoveForm((m) => ({ ...m, inventory_item_id: invRes[0].id }));
      if (supRes.length) setPoForm((p) => ({ ...p, supplier_id: supRes[0].id }));
      if (whRes.length) setPoForm((p) => ({ ...p, warehouse_id: whRes[0].id }));
      if (matRes.length) setPoForm((p) => ({ ...p, raw_material_id: matRes[0].id, unit_cost: matRes[0].unit_cost }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const submitMovement = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/inventory/movements", { method: "POST", body: JSON.stringify(moveForm) });
    setShowMoveModal(false);
    loadAll();
  };

  const completeTransfer = async (id: number) => {
    await apiRequest(`/inventory/transfers/${id}/complete`, { method: "POST" });
    loadAll();
  };

  const submitPO = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/inventory/purchase-orders", {
      method: "POST",
      body: JSON.stringify({
        supplier_id: poForm.supplier_id,
        warehouse_id: poForm.warehouse_id,
        expected_delivery: new Date(poForm.expected_delivery).toISOString(),
        items: [{ raw_material_id: poForm.raw_material_id, quantity: poForm.quantity, unit_cost: poForm.unit_cost }],
      }),
    });
    setShowPOModal(false);
    loadAll();
  };

  const receivePO = async (id: number) => {
    await apiRequest(`/inventory/purchase-orders/${id}/receive`, { method: "POST" });
    loadAll();
  };

  const createMaterial = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/inventory/materials", { method: "POST", body: JSON.stringify(matForm) });
    setShowMatModal(false);
    setMatForm({ ...matForm, sku: "", name: "" });
    loadAll();
  };

  if (loading && items.length === 0) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  const lowCount = items.filter((i) => i.is_low_stock).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Inventory & Warehouse Management</h1>
          <p className="text-sm text-slate-500">Multi-warehouse stock tracking, procurement orders, and material valuation</p>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <button onClick={() => setShowMatModal(true)} className="btn-secondary">
              <PackagePlus className="w-4 h-4" /> New Material
            </button>
            <button onClick={() => setShowMoveModal(true)} className="btn-secondary">
              <ArrowDownUp className="w-4 h-4" /> Record Stock Movement
            </button>
            <button onClick={() => setShowPOModal(true)} className="btn-primary">
              <ShoppingBag className="w-4 h-4" /> Create Purchase Order
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KpiCard label="Total Valuation" value={`$${(valuation?.total_valuation_usd || 0).toLocaleString()}`} accent="blue" />
        <KpiCard label="Active Warehouses" value={warehouses.length} sublabel={`${suppliers.length} verified suppliers`} accent="emerald" />
        <KpiCard label="Low-Stock Alerts" value={lowCount} sublabel="Below reorder threshold" accent={lowCount > 0 ? "rose" : "emerald"} />
      </div>

      {valuation && (
        <HorizontalBarChart
          title="Inventory Valuation by Warehouse ($ USD)"
          data={Object.entries(valuation.by_warehouse || {}).map(([name, val]: any) => ({
            label: name,
            value: Math.round(val),
            suffix: " USD",
            color: "bg-indigo-600",
          }))}
        />
      )}

      <DataTable
        data={items}
        searchPlaceholder="Search SKU, material, or warehouse..."
        searchFilter={(i, q) =>
          (i.material_sku || "").toLowerCase().includes(q) ||
          (i.material_name || "").toLowerCase().includes(q) ||
          (i.warehouse_name || "").toLowerCase().includes(q)
        }
        columns={[
          { key: "sku", header: "SKU", render: (i) => <span className="font-semibold">{i.material_sku}</span> },
          { key: "mat", header: "Material", render: (i) => i.material_name },
          { key: "wh", header: "Warehouse", render: (i) => i.warehouse_name },
          { key: "bin", header: "Bin", render: (i) => i.bin_location },
          { key: "qty", header: "On Hand", render: (i) => `${i.quantity_on_hand.toFixed(1)}` },
          { key: "rop", header: "Reorder Pt", render: (i) => `${i.reorder_point ?? 0}` },
          {
            key: "st",
            header: "Stock Status",
            render: (i) => <StatusBadge value={i.is_low_stock ? "critical" : "active"} />,
          },
        ]}
      />

      <div>
        <h2 className="text-lg font-semibold mb-3">Procurement Purchase Orders</h2>
        <DataTable
          data={purchaseOrders}
          pageSize={6}
          columns={[
            { key: "po", header: "PO #", render: (p) => <span className="font-semibold">{p.po_number}</span> },
            { key: "sup", header: "Supplier ID", render: (p) => `#${p.supplier_id}` },
            { key: "wh", header: "Warehouse ID", render: (p) => `#${p.warehouse_id}` },
            { key: "amt", header: "Total Amount", render: (p) => `$${p.total_amount.toLocaleString()}` },
            { key: "st", header: "Status", render: (p) => <StatusBadge value={p.status} /> },
            { key: "due", header: "Expected", render: (p) => new Date(p.expected_delivery).toLocaleDateString() },
            {
              key: "act",
              header: "Action",
              render: (p) =>
                canWrite && p.status === "ordered" ? (
                  <button
                    onClick={() => receivePO(p.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                  >
                    <Check className="w-3.5 h-3.5" /> Receive Stock
                  </button>
                ) : (
                  <span className="text-xs text-slate-400">—</span>
                ),
            },
          ]}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <h2 className="text-lg font-semibold mb-3">Stock Movement Ledger</h2>
          <DataTable
            data={movements}
            pageSize={6}
            columns={[
              { key: "t", header: "Type", render: (m) => <StatusBadge value={m.movement_type} /> },
              { key: "i", header: "Item ID", render: (m) => `#${m.inventory_item_id}` },
              { key: "q", header: "Qty", render: (m) => m.quantity },
              { key: "ref", header: "Reference", render: (m) => m.reference_number || "-" },
              { key: "by", header: "Performed By", render: (m) => m.performed_by },
              { key: "dt", header: "Timestamp", render: (m) => new Date(m.created_at).toLocaleString() },
            ]}
          />
        </div>
        <div>
          <h2 className="text-lg font-semibold mb-3">Supplier Reliability Scorecards</h2>
          <DataTable
            data={scorecards}
            pageSize={6}
            columns={[
              { key: "n", header: "Supplier", render: (s) => <span className="font-semibold">{s.name}</span> },
              { key: "t", header: "Tier", render: (s) => <StatusBadge value={s.tier === "preferred" ? "active" : "warning"} /> },
              { key: "r", header: "Reliability", render: (s) => `${s.reliability_score}%` },
              { key: "l", header: "Lead Time", render: (s) => `${s.lead_time_days}d` },
              { key: "sp", header: "Spend", render: (s) => `$${s.total_spend_usd.toLocaleString()}` },
            ]}
          />
        </div>
      </div>

      {(transfers.length > 0 || quotes.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <h2 className="text-lg font-semibold mb-3">Inter-Warehouse Stock Transfers</h2>
            <DataTable
              data={transfers}
              pageSize={5}
              columns={[
                { key: "tr", header: "Transfer #", render: (t) => <span className="font-semibold">{t.transfer_number}</span> },
                { key: "rt", header: "Route", render: (t) => `WH#${t.source_warehouse_id} → WH#${t.destination_warehouse_id}` },
                { key: "q", header: "Qty", render: (t) => t.quantity },
                { key: "st", header: "Status", render: (t) => <StatusBadge value={t.status} /> },
                {
                  key: "act",
                  header: "Action",
                  render: (t) =>
                    canWrite && t.status === "pending" ? (
                      <button onClick={() => completeTransfer(t.id)} className="px-2 py-1 text-xs rounded bg-emerald-50 text-emerald-700">
                        Complete
                      </button>
                    ) : (
                      "—"
                    ),
                },
              ]}
            />
          </div>
          <div>
            <h2 className="text-lg font-semibold mb-3">Active Supplier RFQ Quotes</h2>
            <DataTable
              data={quotes}
              pageSize={5}
              columns={[
                { key: "qc", header: "Quote #", render: (q) => <span className="font-semibold">{q.quote_code}</span> },
                { key: "up", header: "Unit Price", render: (q) => `$${q.unit_price_usd}` },
                { key: "lt", header: "Lead Time", render: (q) => `${q.lead_time_days}d` },
                { key: "moq", header: "MOQ", render: (q) => q.min_order_qty },
                { key: "st", header: "Status", render: (q) => <StatusBadge value={q.status} /> },
              ]}
            />
          </div>
        </div>
      )}

      {whSummary.length > 0 && (
        <HorizontalBarChart
          title="Warehouse Inventory Valuation ($ USD)"
          data={whSummary.map((w) => ({
            label: `${w.code} — ${w.name} (${w.sku_count} SKUs)`,
            value: Math.round(w.valuation_usd),
            max: Math.max(...whSummary.map((x) => Math.round(x.valuation_usd)), 1),
            suffix: " USD",
            color: w.low_stock_skus > 0 ? "bg-amber-500" : "bg-blue-600",
          }))}
        />
      )}

      <Modal open={showMoveModal} title="Record Stock Movement" onClose={() => setShowMoveModal(false)}>
        <form onSubmit={submitMovement} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Inventory Item</label>
            <select className="input-field" value={moveForm.inventory_item_id} onChange={(e) => setMoveForm({ ...moveForm, inventory_item_id: Number(e.target.value) })}>
              {items.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.material_sku} — {i.material_name} ({i.warehouse_name}: {i.quantity_on_hand})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Movement Type</label>
              <select className="input-field" value={moveForm.movement_type} onChange={(e) => setMoveForm({ ...moveForm, movement_type: e.target.value })}>
                <option value="inbound">Inbound Receipt</option>
                <option value="consumption">Production Consumption</option>
                <option value="outbound">Outbound Dispatch</option>
                <option value="adjustment">Cycle Count Adjustment</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Quantity</label>
              <input type="number" step="0.1" min={0.1} required className="input-field" value={moveForm.quantity} onChange={(e) => setMoveForm({ ...moveForm, quantity: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Reference #</label>
            <input className="input-field" value={moveForm.reference_number} onChange={(e) => setMoveForm({ ...moveForm, reference_number: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Post Movement</button>
        </form>
      </Modal>

      <Modal open={showPOModal} title="Create Supplier Purchase Order" onClose={() => setShowPOModal(false)}>
        <form onSubmit={submitPO} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Supplier</label>
              <select className="input-field" value={poForm.supplier_id} onChange={(e) => setPoForm({ ...poForm, supplier_id: Number(e.target.value) })}>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Destination Warehouse</label>
              <select className="input-field" value={poForm.warehouse_id} onChange={(e) => setPoForm({ ...poForm, warehouse_id: Number(e.target.value) })}>
                {warehouses.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Raw Material</label>
            <select
              className="input-field"
              value={poForm.raw_material_id}
              onChange={(e) => {
                const mat = materials.find((m) => m.id === Number(e.target.value));
                setPoForm({ ...poForm, raw_material_id: Number(e.target.value), unit_cost: mat?.unit_cost ?? 10 });
              }}
            >
              {materials.map((m) => <option key={m.id} value={m.id}>{m.sku} — {m.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Quantity</label>
              <input type="number" min={1} className="input-field" value={poForm.quantity} onChange={(e) => setPoForm({ ...poForm, quantity: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Unit Cost ($)</label>
              <input type="number" step="0.01" className="input-field" value={poForm.unit_cost} onChange={(e) => setPoForm({ ...poForm, unit_cost: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">
            <PackagePlus className="w-4 h-4" /> Submit Purchase Order
          </button>
        </form>
      </Modal>

      <Modal open={showMatModal} title="Register Raw Material SKU" onClose={() => setShowMatModal(false)}>
        <form onSubmit={createMaterial} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">SKU</label>
              <input required className="input-field" value={matForm.sku} onChange={(e) => setMatForm({ ...matForm, sku: e.target.value })} placeholder="RM-TIT-09" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <input required className="input-field" value={matForm.category} onChange={(e) => setMatForm({ ...matForm, category: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Material Name</label>
            <input required className="input-field" value={matForm.name} onChange={(e) => setMatForm({ ...matForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Unit</label>
              <input required className="input-field" value={matForm.unit} onChange={(e) => setMatForm({ ...matForm, unit: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Unit Cost ($)</label>
              <input type="number" step="0.01" className="input-field" value={matForm.unit_cost} onChange={(e) => setMatForm({ ...matForm, unit_cost: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Reorder Pt</label>
              <input type="number" className="input-field" value={matForm.reorder_point} onChange={(e) => setMatForm({ ...matForm, reorder_point: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Raw Material</button>
        </form>
      </Modal>
    </div>
  );
};
