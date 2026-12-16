import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, MapPin, Plus, Truck } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { ShipmentRecord, Warehouse } from "../types";

export const LogisticsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("inventory:write");

  const [shipments, setShipments] = useState<ShipmentRecord[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [analytics, setAnalytics] = useState<{
    total_shipments: number;
    delivered_count: number;
    in_transit_count: number;
    delayed_count: number;
    on_time_rate_pct: number;
    total_freight_usd: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [eventTarget, setEventTarget] = useState<ShipmentRecord | null>(null);

  const [form, setForm] = useState({
    direction: "outbound",
    warehouse_id: 1,
    carrier: "BlueDart Freight",
    tracking_code: "",
    freight_cost_usd: 350,
    weight_kg: 120,
    expected_arrival: new Date(Date.now() + 3 * 86400 * 1000).toISOString().slice(0, 16),
    notes: "",
  });

  const [eventForm, setEventForm] = useState({
    location: "",
    event_status: "in_transit",
    details: "",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, a, w] = await Promise.all([
        apiRequest<ShipmentRecord[]>("/shipments"),
        apiRequest<any>("/shipments/analytics/on-time"),
        apiRequest<Warehouse[]>("/inventory/warehouses"),
      ]);
      setShipments(s);
      setAnalytics(a);
      setWarehouses(w);
      if (w.length > 0) setForm((f) => ({ ...f, warehouse_id: w[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const createShipment = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/shipments", {
      method: "POST",
      body: JSON.stringify({
        ...form,
        expected_arrival: new Date(form.expected_arrival).toISOString(),
      }),
    });
    setShowCreate(false);
    setForm((f) => ({ ...f, tracking_code: "", notes: "" }));
    loadAll();
  };

  const addTrackingEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!eventTarget) return;
    await apiRequest(`/shipments/${eventTarget.id}/events`, {
      method: "POST",
      body: JSON.stringify(eventForm),
    });
    setEventTarget(null);
    setEventForm({ location: "", event_status: "in_transit", details: "" });
    loadAll();
  };

  const markDelivered = async (id: number) => {
    await apiRequest(`/shipments/${id}/deliver`, { method: "PATCH" });
    loadAll();
  };

  if (loading && !analytics) return <LoadingState label="Loading logistics & shipment tracking..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Truck className="w-6 h-6 text-blue-600" />
            Supply Chain Logistics & ASN Tracking
          </h1>
          <p className="text-sm text-slate-500">Outbound/inbound freight tracking, carrier SLAs, checkpoint events, and freight cost analytics</p>
        </div>
        {canWrite && (
          <button onClick={() => setShowCreate(true)} className="btn-primary">
            <Plus className="w-4 h-4" /> Dispatch Shipment
          </button>
        )}
      </div>

      {analytics && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <KpiCard label="Total Shipments" value={analytics.total_shipments} accent="blue" />
          <KpiCard label="In Transit" value={analytics.in_transit_count} accent="amber" />
          <KpiCard label="On-Time Delivery Rate" value={`${analytics.on_time_rate_pct}%`} accent="emerald" />
          <KpiCard label="Total Freight Cost" value={`$${analytics.total_freight_usd.toLocaleString()}`} accent="blue" />
        </div>
      )}

      <DataTable
        data={shipments}
        searchPlaceholder="Search shipment #, carrier, or tracking..."
        searchFilter={(s, q) =>
          s.shipment_number.toLowerCase().includes(q) ||
          s.carrier.toLowerCase().includes(q) ||
          s.tracking_code.toLowerCase().includes(q)
        }
        columns={[
          { key: "num", header: "Shipment #", render: (s) => <span className="font-semibold">{s.shipment_number}</span> },
          { key: "dir", header: "Direction", render: (s) => <StatusBadge value={s.direction} /> },
          { key: "car", header: "Carrier / Tracking", render: (s) => `${s.carrier} (${s.tracking_code})` },
          { key: "fr", header: "Freight", render: (s) => `$${s.freight_cost_usd.toLocaleString()}` },
          { key: "ev", header: "Checkpoints", render: (s) => `${s.events?.length || 0} events` },
          { key: "st", header: "Status", render: (s) => <StatusBadge value={s.status} /> },
          { key: "eta", header: "Expected Arrival", render: (s) => new Date(s.expected_arrival).toLocaleDateString() },
          {
            key: "act",
            header: "Actions",
            render: (s) =>
              canWrite && s.status !== "delivered" ? (
                <div className="flex gap-1.5">
                  <button
                    onClick={() => setEventTarget(s)}
                    className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded bg-blue-50 text-blue-700"
                  >
                    <MapPin className="w-3 h-3" /> Track
                  </button>
                  <button
                    onClick={() => markDelivered(s.id)}
                    className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded bg-emerald-50 text-emerald-700"
                  >
                    <CheckCircle2 className="w-3 h-3" /> Deliver
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-400">—</span>
              ),
          },
        ]}
      />

      <Modal open={showCreate} title="Dispatch Logistics Shipment" onClose={() => setShowCreate(false)}>
        <form onSubmit={createShipment} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Direction</label>
              <select className="input-field" value={form.direction} onChange={(e) => setForm({ ...form, direction: e.target.value })}>
                <option value="outbound">Outbound</option>
                <option value="inbound">Inbound</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Warehouse</label>
              <select className="input-field" value={form.warehouse_id} onChange={(e) => setForm({ ...form, warehouse_id: Number(e.target.value) })}>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>{w.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Carrier</label>
              <input required className="input-field" value={form.carrier} onChange={(e) => setForm({ ...form, carrier: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Tracking Code</label>
              <input required className="input-field" value={form.tracking_code} onChange={(e) => setForm({ ...form, tracking_code: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Freight ($)</label>
              <input type="number" min={0} step="10" className="input-field" value={form.freight_cost_usd} onChange={(e) => setForm({ ...form, freight_cost_usd: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Weight (kg)</label>
              <input type="number" min={0} step="1" className="input-field" value={form.weight_kg} onChange={(e) => setForm({ ...form, weight_kg: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">ETA</label>
              <input type="datetime-local" required className="input-field" value={form.expected_arrival} onChange={(e) => setForm({ ...form, expected_arrival: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Create Shipment & ASN</button>
        </form>
      </Modal>

      <Modal open={!!eventTarget} title={`Log Transit Event (${eventTarget?.shipment_number || ""})`} onClose={() => setEventTarget(null)}>
        <form onSubmit={addTrackingEvent} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Checkpoint Location</label>
            <input required className="input-field" value={eventForm.location} onChange={(e) => setEventForm({ ...eventForm, location: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Status</label>
            <select className="input-field" value={eventForm.event_status} onChange={(e) => setEventForm({ ...eventForm, event_status: e.target.value })}>
              <option value="in_transit">In Transit</option>
              <option value="departed">Departed Hub</option>
              <option value="out_for_delivery">Out for Delivery</option>
              <option value="delayed">Delayed</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Details</label>
            <input className="input-field" value={eventForm.details} onChange={(e) => setEventForm({ ...eventForm, details: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Record Checkpoint</button>
        </form>
      </Modal>
    </div>
  );
};
