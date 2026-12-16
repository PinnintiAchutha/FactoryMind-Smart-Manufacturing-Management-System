import React, { useCallback, useEffect, useState } from "react";
import { Plus, Zap } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Factory, Machine } from "../types";

interface EnergyReading {
  id: number;
  factory_id: number;
  machine_id: number | null;
  meter_code: string;
  kwh_consumed: number;
  peak_kw: number;
  power_factor: number;
  carbon_kg_co2: number;
  tariff_usd_per_kwh: number;
  energy_cost_usd: number;
  shift_label: string;
  recorded_at: string;
}

interface PlantIntensity {
  factory_id: number;
  factory_name: string;
  total_kwh: number;
  completed_units: number;
  kwh_per_unit: number;
  carbon_kg_co2: number;
  energy_cost_usd: number;
}

export const EnergyPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("machines:write");

  const [readings, setReadings] = useState<EnergyReading[]>([]);
  const [summary, setSummary] = useState<{
    total_readings: number;
    total_kwh: number;
    max_peak_kw: number;
    avg_power_factor: number;
    total_carbon_kg_co2: number;
    total_energy_cost_usd: number;
  } | null>(null);
  const [intensity, setIntensity] = useState<PlantIntensity[]>([]);
  const [factories, setFactories] = useState<Factory[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);

  const [form, setForm] = useState({
    factory_id: 1,
    machine_id: "",
    meter_code: "MTR-MAIN-01",
    kwh_consumed: 450,
    peak_kw: 68,
    power_factor: 0.96,
    tariff_usd_per_kwh: 0.12,
    emission_factor_kg_per_kwh: 0.42,
    shift_label: "day",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [r, s, i, f, m] = await Promise.all([
        apiRequest<EnergyReading[]>("/energy/readings"),
        apiRequest<any>("/energy/summary"),
        apiRequest<{ items: PlantIntensity[] }>("/energy/intensity"),
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<Machine[]>("/machines"),
      ]);
      setReadings(r);
      setSummary(s);
      setIntensity(i.items || []);
      setFactories(f);
      setMachines(m);
      if (f.length > 0) setForm((prev) => ({ ...prev, factory_id: f[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const submitReading = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/energy/readings", {
      method: "POST",
      body: JSON.stringify({
        ...form,
        machine_id: form.machine_id ? Number(form.machine_id) : null,
      }),
    });
    setShowModal(false);
    loadAll();
  };

  if (loading && !summary) return <LoadingState label="Loading plant energy & carbon telemetry..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Zap className="w-6 h-6 text-amber-500" />
            Energy & Sustainability Telemetry
          </h1>
          <p className="text-sm text-slate-500">Power meter kWh consumption, peak load, carbon CO2 intensity per unit, and energy spend</p>
        </div>
        {canWrite && (
          <button onClick={() => setShowModal(true)} className="btn-primary">
            <Plus className="w-4 h-4" /> Log Meter Reading
          </button>
        )}
      </div>

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Total Energy (kWh)" value={summary.total_kwh.toLocaleString()} accent="blue" />
          <KpiCard label="Carbon Footprint (kg CO2)" value={summary.total_carbon_kg_co2.toLocaleString()} accent="amber" />
          <KpiCard label="Avg Power Factor" value={summary.avg_power_factor.toFixed(2)} accent={summary.avg_power_factor >= 0.9 ? "emerald" : "rose"} />
          <KpiCard label="Energy Spend" value={`$${summary.total_energy_cost_usd.toLocaleString()}`} accent="blue" />
        </div>
      )}

      {intensity.length > 0 && (
        <HorizontalBarChart
          title="Plant Carbon Emissions (kg CO2)"
          data={intensity.map((p) => ({
            label: `${p.factory_name} (${p.kwh_per_unit} kWh/unit)`,
            value: Math.round(p.carbon_kg_co2),
            max: Math.max(...intensity.map((x) => Math.round(x.carbon_kg_co2)), 1),
            suffix: " kg",
            color: "bg-emerald-600",
          }))}
        />
      )}

      <DataTable
        data={readings}
        searchPlaceholder="Search meter code or shift..."
        searchFilter={(r, q) => r.meter_code.toLowerCase().includes(q) || r.shift_label.toLowerCase().includes(q)}
        columns={[
          { key: "mtr", header: "Meter Code", render: (r) => <span className="font-semibold">{r.meter_code}</span> },
          { key: "fac", header: "Factory", render: (r) => `#${r.factory_id}` },
          { key: "kwh", header: "Energy (kWh)", render: (r) => r.kwh_consumed.toFixed(1) },
          { key: "pk", header: "Peak (kW)", render: (r) => r.peak_kw.toFixed(1) },
          { key: "pf", header: "Power Factor", render: (r) => r.power_factor.toFixed(2) },
          { key: "co2", header: "CO2 (kg)", render: (r) => r.carbon_kg_co2.toFixed(1) },
          { key: "cost", header: "Cost ($)", render: (r) => `$${r.energy_cost_usd.toFixed(2)}` },
          { key: "dt", header: "Recorded", render: (r) => new Date(r.recorded_at).toLocaleString() },
        ]}
      />

      <Modal open={showModal} title="Log Factory Energy Meter Reading" onClose={() => setShowModal(false)}>
        <form onSubmit={submitReading} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Factory</label>
              <select className="input-field" value={form.factory_id} onChange={(e) => setForm({ ...form, factory_id: Number(e.target.value) })}>
                {factories.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Machine (Optional)</label>
              <select className="input-field" value={form.machine_id} onChange={(e) => setForm({ ...form, machine_id: e.target.value })}>
                <option value="">Plant Main Feeder</option>
                {machines.map((m) => <option key={m.id} value={m.id}>{m.machine_code} — {m.name}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Meter Code</label>
              <input required className="input-field" value={form.meter_code} onChange={(e) => setForm({ ...form, meter_code: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Shift</label>
              <select className="input-field" value={form.shift_label} onChange={(e) => setForm({ ...form, shift_label: e.target.value })}>
                <option value="day">Day</option>
                <option value="afternoon">Afternoon</option>
                <option value="night">Night</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">kWh Consumed</label>
              <input type="number" step="0.1" min={0.1} required className="input-field" value={form.kwh_consumed} onChange={(e) => setForm({ ...form, kwh_consumed: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Peak kW</label>
              <input type="number" step="0.1" min={0.1} required className="input-field" value={form.peak_kw} onChange={(e) => setForm({ ...form, peak_kw: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Tariff ($/kWh)</label>
              <input type="number" step="0.01" min={0} required className="input-field" value={form.tariff_usd_per_kwh} onChange={(e) => setForm({ ...form, tariff_usd_per_kwh: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Meter Reading</button>
        </form>
      </Modal>
    </div>
  );
};
