import React, { useCallback, useEffect, useState } from "react";
import { Calendar, Clock, Download, Layers, Plus, Trash2, Upload } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Factory, Machine, PaginatedResponse, Product, ProductionBatch, ProductionOrder } from "../types";

export const ProductionPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("production:write");

  const [orders, setOrders] = useState<ProductionOrder[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [factories, setFactories] = useState<Factory[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [batches, setBatches] = useState<ProductionBatch[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [capacity, setCapacity] = useState<any[]>([]);
  const [scrapStats, setScrapStats] = useState<any>(null);
  const [cycleEstimate, setCycleEstimate] = useState<{
    order_number: string;
    target_quantity: number;
    routing_step_count: number;
    source: string;
    total_setup_minutes: number;
    run_minutes_per_unit: number;
    total_estimated_hours: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [importMessage, setImportMessage] = useState<string | null>(null);

  const [showOrderModal, setShowOrderModal] = useState(false);
  const [showBatchModal, setShowBatchModal] = useState(false);
  const [showSchedModal, setShowSchedModal] = useState(false);
  const [showProductModal, setShowProductModal] = useState(false);

  const [prodForm, setProdForm] = useState({
    sku: "",
    name: "",
    category: "Precision Assemblies",
    unit: "pcs",
    standard_cycle_time_min: 12,
    unit_price: 180,
    unit_cost: 95,
    stock_quantity: 0,
    reorder_level: 50,
  });

  const [orderForm, setOrderForm] = useState({
    product_id: 1,
    factory_id: 1,
    target_quantity: 250,
    priority: "normal",
    due_date: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 16),
    notes: "",
  });

  const [batchForm, setBatchForm] = useState({
    production_order_id: 1,
    quantity_produced: 100,
    quantity_rejected: 2,
    raw_material_lot: "LOT-NEW-01",
  });

  const [schedForm, setSchedForm] = useState({
    production_order_id: 1,
    machine_id: 1,
    shift_name: "morning",
    allocated_units: 120,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ordRes, prodRes, facRes, machRes, batRes, capRes, schedRes, scrapRes] = await Promise.all([
        apiRequest<PaginatedResponse<ProductionOrder>>("/production/orders?page_size=100"),
        apiRequest<Product[]>("/production/products"),
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<Machine[]>("/machines"),
        apiRequest<ProductionBatch[]>("/production/batches"),
        apiRequest<{ items: any[] }>("/production/capacity"),
        apiRequest<any[]>("/production/schedules"),
        apiRequest<any>("/production/analytics/scrap"),
      ]);
      setOrders(ordRes.items);
      setProducts(prodRes);
      setFactories(facRes);
      setMachines(machRes);
      setBatches(batRes);
      setCapacity(capRes.items);
      setSchedules(schedRes);
      setScrapStats(scrapRes);
      if (prodRes.length) setOrderForm((f) => ({ ...f, product_id: prodRes[0].id }));
      if (facRes.length) setOrderForm((f) => ({ ...f, factory_id: facRes[0].id }));
      if (ordRes.items.length) {
        setBatchForm((b) => ({ ...b, production_order_id: ordRes.items[0].id }));
        setSchedForm((s) => ({ ...s, production_order_id: ordRes.items[0].id }));
      }
      if (machRes.length) setSchedForm((s) => ({ ...s, machine_id: machRes[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const createOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/production/orders", {
      method: "POST",
      body: JSON.stringify({
        ...orderForm,
        planned_start: new Date().toISOString(),
        due_date: new Date(orderForm.due_date).toISOString(),
      }),
    });
    setShowOrderModal(false);
    loadAll();
  };

  const advanceOrderStatus = async (order: ProductionOrder, status: string) => {
    await apiRequest(`/production/orders/${order.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    loadAll();
  };

  const createBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/production/batches", {
      method: "POST",
      body: JSON.stringify(batchForm),
    });
    setShowBatchModal(false);
    loadAll();
  };

  const createSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    const start = new Date();
    const end = new Date(start.getTime() + 8 * 3600000);
    await apiRequest("/production/schedules", {
      method: "POST",
      body: JSON.stringify({
        ...schedForm,
        scheduled_start: start.toISOString(),
        scheduled_end: end.toISOString(),
      }),
    });
    setShowSchedModal(false);
    loadAll();
  };

  const createProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/production/products", { method: "POST", body: JSON.stringify(prodForm) });
    setShowProductModal(false);
    setProdForm({ ...prodForm, sku: "", name: "" });
    loadAll();
  };

  const deleteOrder = async (id: number) => {
    await apiRequest(`/production/orders/${id}`, { method: "DELETE" });
    loadAll();
  };

  const inspectCycleEstimate = async (orderId: number) => {
    const res = await apiRequest<any>(`/production/orders/${orderId}/cycle-estimate`);
    setCycleEstimate(res);
  };

  const handleCsvImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiRequest<{ imported_count: number; errors: string[] }>("/production/orders/import/csv", {
      method: "POST",
      body: fd,
    });
    setImportMessage(`Imported ${res.imported_count} production order(s)${res.errors.length ? ` (${res.errors.length} row errors)` : ""}.`);
    e.target.value = "";
    loadAll();
  };

  if (loading && orders.length === 0) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Production Planning & Scheduling</h1>
          <p className="text-sm text-slate-500">Orders, machine allocations, capacity load, and batch tracking</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadFile("/production/orders/export/csv", "production_orders.csv")}
            className="btn-secondary"
          >
            <Download className="w-4 h-4" /> Export CSV
          </button>
          {canWrite && (
            <>
              <label className="btn-secondary cursor-pointer">
                <Upload className="w-4 h-4" /> Import CSV
                <input type="file" accept=".csv" className="hidden" onChange={handleCsvImport} />
              </label>
              <button onClick={() => setShowProductModal(true)} className="btn-secondary">
                <Plus className="w-4 h-4" /> New Product
              </button>
              <button onClick={() => setShowSchedModal(true)} className="btn-secondary">
                <Calendar className="w-4 h-4" /> Schedule Machine
              </button>
              <button onClick={() => setShowBatchModal(true)} className="btn-secondary">
                <Layers className="w-4 h-4" /> Record Batch
              </button>
              <button onClick={() => setShowOrderModal(true)} className="btn-primary">
                <Plus className="w-4 h-4" /> New Order
              </button>
            </>
          )}
        </div>
      </div>

      {importMessage && (
        <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-700 dark:text-emerald-300">
          {importMessage}
        </div>
      )}

      {scrapStats && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <KpiCard label="Completed Units" value={scrapStats.total_completed_units.toLocaleString()} accent="emerald" />
          <KpiCard label="Scrap Units" value={scrapStats.total_scrap_units.toLocaleString()} accent="amber" />
          <KpiCard label="Scrap Rate" value={`${scrapStats.scrap_rate_pct}%`} accent={scrapStats.scrap_rate_pct > 5 ? "rose" : "blue"} />
          <KpiCard label="Scrap Cost Impact" value={`$${scrapStats.total_scrap_cost_usd.toLocaleString()}`} accent="rose" />
        </div>
      )}

      {/* Capacity Planning */}
      <HorizontalBarChart
        title="Plant Capacity Utilization vs Remaining Backlog"
        data={capacity.map((c) => ({
          label: `${c.factory_name} (${c.remaining_backlog_units} units · ~${c.estimated_days_to_clear}d)`,
          value: c.capacity_utilization_pct,
          max: 100,
          suffix: "%",
          color: c.capacity_utilization_pct > 85 ? "bg-amber-500" : "bg-blue-600",
        }))}
      />

      {/* Orders Table */}
      <DataTable
        data={orders}
        searchPlaceholder="Search order # or product..."
        searchFilter={(o, q) =>
          o.order_number.toLowerCase().includes(q) || (o.product_name || "").toLowerCase().includes(q)
        }
        columns={[
          { key: "num", header: "Order #", render: (o) => <span className="font-semibold">{o.order_number}</span> },
          { key: "prod", header: "Product", render: (o) => o.product_name || `#${o.product_id}` },
          { key: "fac", header: "Factory", render: (o) => o.factory_name || `#${o.factory_id}` },
          {
            key: "qty",
            header: "Progress",
            render: (o) => `${o.completed_quantity} / ${o.target_quantity} (${o.scrap_quantity} scrap)`,
          },
          { key: "prio", header: "Priority", render: (o) => <StatusBadge value={o.priority} /> },
          { key: "stat", header: "Status", render: (o) => <StatusBadge value={o.status} /> },
          { key: "due", header: "Due Date", render: (o) => new Date(o.due_date).toLocaleDateString() },
          {
            key: "est",
            header: "Cycle Est.",
            render: (o) => (
              <button
                onClick={() => inspectCycleEstimate(o.id)}
                className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700"
              >
                <Clock className="w-3 h-3" /> Estimate
              </button>
            ),
          },
          {
            key: "act",
            header: "Actions",
            render: (o) =>
              canWrite ? (
                <div className="flex gap-1">
                  {o.status !== "completed" && o.status !== "in_progress" && (
                    <button
                      onClick={() => advanceOrderStatus(o, "in_progress")}
                      className="px-2 py-1 text-xs rounded bg-blue-50 text-blue-700 hover:bg-blue-100"
                    >
                      Start
                    </button>
                  )}
                  {o.status !== "completed" && (
                    <button
                      onClick={() => advanceOrderStatus(o, "completed")}
                      className="px-2 py-1 text-xs rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    >
                      Complete
                    </button>
                  )}
                  <button
                    onClick={() => deleteOrder(o.id)}
                    className="p-1 text-xs rounded bg-rose-50 text-rose-700 hover:bg-rose-100"
                    title="Delete order"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-400">—</span>
              ),
          },
        ]}
      />

      {/* Batches & Schedules */}
      <Modal
        open={!!cycleEstimate}
        title={`Order Cycle Estimate${cycleEstimate ? ` — ${cycleEstimate.order_number}` : ""}`}
        onClose={() => setCycleEstimate(null)}
      >
        {cycleEstimate && (
          <div className="grid grid-cols-2 gap-3 text-xs">
            <KpiCard label="Total Est. Runtime" value={`${cycleEstimate.total_estimated_hours} h`} accent="blue" />
            <KpiCard label="Total Setup Time" value={`${cycleEstimate.total_setup_minutes} min`} accent="amber" />
            <KpiCard label="Run Min / Unit" value={`${cycleEstimate.run_minutes_per_unit} min`} accent="emerald" />
            <KpiCard label="Routing Steps" value={cycleEstimate.routing_step_count} sublabel={cycleEstimate.source} accent="blue" />
          </div>
        )}
      </Modal>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <h2 className="text-lg font-semibold mb-3">Production Batches</h2>
          <DataTable
            data={batches}
            pageSize={5}
            columns={[
              { key: "b", header: "Batch #", render: (b) => <span className="font-semibold">{b.batch_number}</span> },
              { key: "o", header: "Order ID", render: (b) => `#${b.production_order_id}` },
              { key: "p", header: "Produced", render: (b) => b.quantity_produced },
              { key: "r", header: "Rejected", render: (b) => b.quantity_rejected },
              { key: "l", header: "Lot", render: (b) => b.raw_material_lot || "-" },
              { key: "s", header: "Status", render: (b) => <StatusBadge value={b.status} /> },
            ]}
          />
        </div>
        <div>
          <h2 className="text-lg font-semibold mb-3">Machine Shift Schedules</h2>
          <DataTable
            data={schedules}
            pageSize={5}
            columns={[
              { key: "o", header: "Order ID", render: (s) => `#${s.production_order_id}` },
              { key: "m", header: "Machine ID", render: (s) => `#${s.machine_id}` },
              { key: "sh", header: "Shift", render: (s) => <span className="capitalize">{s.shift_name}</span> },
              { key: "u", header: "Units", render: (s) => s.allocated_units },
              { key: "im", header: "Load", render: (s) => `${s.utilization_impact_pct}%` },
              { key: "st", header: "Status", render: (s) => <StatusBadge value={s.status} /> },
            ]}
          />
        </div>
      </div>

      {/* Product Catalog */}
      <div>
        <h2 className="text-lg font-semibold mb-3">Product Catalog & Finished Goods</h2>
        <DataTable
          data={products}
          pageSize={5}
          columns={[
            { key: "sku", header: "SKU", render: (p) => <span className="font-semibold">{p.sku}</span> },
            { key: "nm", header: "Name", render: (p) => p.name },
            { key: "cat", header: "Category", render: (p) => p.category },
            { key: "pr", header: "Price / Cost", render: (p) => `$${p.unit_price} / $${p.unit_cost}` },
            { key: "st", header: "Finished Stock", render: (p) => `${p.stock_quantity} ${p.unit}` },
          ]}
        />
      </div>

      {/* Modals */}
      <Modal open={showOrderModal} title="Create Production Order" onClose={() => setShowOrderModal(false)}>
        <form onSubmit={createOrder} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Product</label>
            <select
              className="input-field"
              value={orderForm.product_id}
              onChange={(e) => setOrderForm({ ...orderForm, product_id: Number(e.target.value) })}
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} — {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Factory</label>
            <select
              className="input-field"
              value={orderForm.factory_id}
              onChange={(e) => setOrderForm({ ...orderForm, factory_id: Number(e.target.value) })}
            >
              {factories.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Target Quantity</label>
              <input
                type="number"
                min={1}
                required
                className="input-field"
                value={orderForm.target_quantity}
                onChange={(e) => setOrderForm({ ...orderForm, target_quantity: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Priority</label>
              <select
                className="input-field"
                value={orderForm.priority}
                onChange={(e) => setOrderForm({ ...orderForm, priority: e.target.value })}
              >
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Due Date</label>
            <input
              type="datetime-local"
              required
              className="input-field"
              value={orderForm.due_date}
              onChange={(e) => setOrderForm({ ...orderForm, due_date: e.target.value })}
            />
          </div>
          <button type="submit" className="btn-primary w-full">
            Create Order
          </button>
        </form>
      </Modal>

      <Modal open={showBatchModal} title="Record Production Batch" onClose={() => setShowBatchModal(false)}>
        <form onSubmit={createBatch} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Production Order</label>
            <select
              className="input-field"
              value={batchForm.production_order_id}
              onChange={(e) => setBatchForm({ ...batchForm, production_order_id: Number(e.target.value) })}
            >
              {orders.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.order_number} ({o.product_name})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Units Produced</label>
              <input
                type="number"
                min={1}
                required
                className="input-field"
                value={batchForm.quantity_produced}
                onChange={(e) => setBatchForm({ ...batchForm, quantity_produced: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Rejected Units</label>
              <input
                type="number"
                min={0}
                className="input-field"
                value={batchForm.quantity_rejected}
                onChange={(e) => setBatchForm({ ...batchForm, quantity_rejected: Number(e.target.value) })}
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Raw Material Lot</label>
            <input
              className="input-field"
              value={batchForm.raw_material_lot}
              onChange={(e) => setBatchForm({ ...batchForm, raw_material_lot: e.target.value })}
            />
          </div>
          <button type="submit" className="btn-primary w-full">
            Save Batch
          </button>
        </form>
      </Modal>

      <Modal open={showSchedModal} title="Allocate Machine Schedule" onClose={() => setShowSchedModal(false)}>
        <form onSubmit={createSchedule} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Order</label>
            <select
              className="input-field"
              value={schedForm.production_order_id}
              onChange={(e) => setSchedForm({ ...schedForm, production_order_id: Number(e.target.value) })}
            >
              {orders.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.order_number}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Machine</label>
            <select
              className="input-field"
              value={schedForm.machine_id}
              onChange={(e) => setSchedForm({ ...schedForm, machine_id: Number(e.target.value) })}
            >
              {machines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.machine_code} — {m.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Shift</label>
              <select
                className="input-field"
                value={schedForm.shift_name}
                onChange={(e) => setSchedForm({ ...schedForm, shift_name: e.target.value })}
              >
                <option value="morning">Morning</option>
                <option value="afternoon">Afternoon</option>
                <option value="night">Night</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Allocated Units</label>
              <input
                type="number"
                min={1}
                className="input-field"
                value={schedForm.allocated_units}
                onChange={(e) => setSchedForm({ ...schedForm, allocated_units: Number(e.target.value) })}
              />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">
            Schedule Allocation
          </button>
        </form>
      </Modal>

      <Modal open={showProductModal} title="Register Manufacturing Product SKU" onClose={() => setShowProductModal(false)}>
        <form onSubmit={createProduct} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">SKU</label>
              <input required className="input-field" value={prodForm.sku} onChange={(e) => setProdForm({ ...prodForm, sku: e.target.value })} placeholder="PRD-NEW-01" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <input required className="input-field" value={prodForm.category} onChange={(e) => setProdForm({ ...prodForm, category: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Product Name</label>
            <input required className="input-field" value={prodForm.name} onChange={(e) => setProdForm({ ...prodForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Unit Price ($)</label>
              <input type="number" step="0.01" min={0} className="input-field" value={prodForm.unit_price} onChange={(e) => setProdForm({ ...prodForm, unit_price: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Unit Cost ($)</label>
              <input type="number" step="0.01" min={0} className="input-field" value={prodForm.unit_cost} onChange={(e) => setProdForm({ ...prodForm, unit_cost: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Product</button>
        </form>
      </Modal>
    </div>
  );
};
