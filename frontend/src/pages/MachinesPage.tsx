import React, { useCallback, useEffect, useState } from "react";
import { Activity, AlertOctagon, Plus, Wrench } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Department, Factory, Machine, MaintenanceRecord, SensorReading } from "../types";

export const MachinesPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWriteMachine = hasPermission("machines:write");
  const canWriteMaint = hasPermission("maintenance:write");

  const [machines, setMachines] = useState<Machine[]>([]);
  const [maintenance, setMaintenance] = useState<MaintenanceRecord[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [fleetAnomalies, setFleetAnomalies] = useState<SensorReading[]>([]);
  const [maintCosts, setMaintCosts] = useState<any>(null);
  const [spareParts, setSpareParts] = useState<any[]>([]);
  const [mtbfList, setMtbfList] = useState<any[]>([]);
  const [overdueCals, setOverdueCals] = useState<any[]>([]);
  const [factories, setFactories] = useState<Factory[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selectedMachine, setSelectedMachine] = useState<Machine | null>(null);
  const [sensorHistory, setSensorHistory] = useState<SensorReading[]>([]);
  const [downtimeHistory, setDowntimeHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showMachineModal, setShowMachineModal] = useState(false);
  const [showSensorModal, setShowSensorModal] = useState(false);
  const [showMaintModal, setShowMaintModal] = useState(false);
  const [showDowntimeModal, setShowDowntimeModal] = useState(false);

  const [downtimeForm, setDowntimeForm] = useState({
    machine_id: 1,
    category: "mechanical",
    reason: "",
    duration_minutes: 30,
    production_loss_units: 45,
  });

  const [machForm, setMachForm] = useState({
    machine_code: "",
    name: "",
    machine_type: "CNC Milling",
    serial_number: "",
    factory_id: 1,
    department_id: 1,
    rated_capacity_per_hour: 120,
  });

  const [sensorForm, setSensorForm] = useState({
    machine_id: 1,
    temperature_c: 74.0,
    vibration_mm_s: 3.1,
    pressure_bar: 6.4,
    rpm: 1480,
    power_kw: 18.2,
  });

  const [maintForm, setMaintForm] = useState({
    machine_id: 1,
    maintenance_type: "predictive",
    priority: "high",
    title: "",
    description: "",
    assigned_to: "Vikram Singh",
    scheduled_date: new Date().toISOString().slice(0, 16),
    cost: 450,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [mRes, mrRes, recRes, fRes, dRes, anomRes, costRes, spRes, mtbfRes, calRes] = await Promise.all([
        apiRequest<Machine[]>("/machines"),
        apiRequest<MaintenanceRecord[]>("/maintenance"),
        apiRequest<{ items: any[] }>("/maintenance/recommendations"),
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<Department[]>("/organizations/departments"),
        apiRequest<SensorReading[]>("/machines/sensors/anomalies?limit=12"),
        apiRequest<any>("/maintenance/analytics/costs"),
        apiRequest<any[]>("/maintenance/spare-parts").catch(() => []),
        apiRequest<{ items: any[] }>("/maintenance/analytics/mtbf").catch(() => ({ items: [] })),
        apiRequest<any[]>("/machines/calibrations/overdue").catch(() => []),
      ]);
      setMachines(mRes);
      setMaintenance(mrRes);
      setRecommendations(recRes.items);
      setFactories(fRes);
      setDepartments(dRes);
      setFleetAnomalies(anomRes);
      setMaintCosts(costRes);
      setSpareParts(spRes || []);
      setMtbfList(mtbfRes?.items || []);
      setOverdueCals(calRes || []);
      if (mRes.length) {
        setSensorForm((s) => ({ ...s, machine_id: mRes[0].id }));
        setMaintForm((m) => ({ ...m, machine_id: mRes[0].id }));
        setDowntimeForm((d) => ({ ...d, machine_id: mRes[0].id }));
        if (!selectedMachine) {
          setSelectedMachine(mRes[0]);
        }
      }
      if (fRes.length) setMachForm((f) => ({ ...f, factory_id: fRes[0].id }));
      if (dRes.length) setMachForm((f) => ({ ...f, department_id: dRes[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!selectedMachine) return;
    Promise.all([
      apiRequest<SensorReading[]>(`/machines/${selectedMachine.id}/sensors?limit=10`),
      apiRequest<any[]>(`/machines/${selectedMachine.id}/downtime`),
    ])
      .then(([s, d]) => {
        setSensorHistory(s);
        setDowntimeHistory(d);
      })
      .catch(() => {});
  }, [selectedMachine]);

  const registerMachine = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/machines", { method: "POST", body: JSON.stringify(machForm) });
    setShowMachineModal(false);
    loadAll();
  };

  const ingestSensor = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/machines/sensors", { method: "POST", body: JSON.stringify(sensorForm) });
    setShowSensorModal(false);
    loadAll();
  };

  const createMaint = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/maintenance", {
      method: "POST",
      body: JSON.stringify({ ...maintForm, scheduled_date: new Date(maintForm.scheduled_date).toISOString() }),
    });
    setShowMaintModal(false);
    loadAll();
  };

  const completeMaint = async (id: number) => {
    await apiRequest(`/maintenance/${id}`, { method: "PATCH", body: JSON.stringify({ status: "completed" }) });
    loadAll();
  };

  const logDowntime = async (e: React.FormEvent) => {
    e.preventDefault();
    const now = new Date();
    await apiRequest("/machines/downtime", {
      method: "POST",
      body: JSON.stringify({
        ...downtimeForm,
        started_at: now.toISOString(),
        ended_at: new Date(now.getTime() + downtimeForm.duration_minutes * 60000).toISOString(),
      }),
    });
    setShowDowntimeModal(false);
    setDowntimeForm({ ...downtimeForm, reason: "" });
    loadAll();
  };

  if (loading && machines.length === 0) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Machines & Predictive Maintenance</h1>
          <p className="text-sm text-slate-500">Equipment health scores, IoT sensor telemetry, utilization, and maintenance scheduling</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canWriteMachine && (
            <>
              <button onClick={() => setShowDowntimeModal(true)} className="btn-secondary">
                <AlertOctagon className="w-4 h-4 text-rose-600" /> Log Downtime
              </button>
              <button onClick={() => setShowSensorModal(true)} className="btn-secondary">
                <Activity className="w-4 h-4" /> Log Sensor Reading
              </button>
              <button onClick={() => setShowMachineModal(true)} className="btn-primary">
                <Plus className="w-4 h-4" /> Register Machine
              </button>
            </>
          )}
          {canWriteMaint && (
            <button onClick={() => setShowMaintModal(true)} className="btn-secondary">
              <Wrench className="w-4 h-4" /> Schedule Maintenance
            </button>
          )}
        </div>
      </div>

      {maintCosts && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <KpiCard label="Registered Machines" value={machines.length} accent="blue" />
          <KpiCard label="Open Maintenance" value={maintCosts.open_tickets} sublabel={`${maintCosts.total_tickets} total tickets`} accent="amber" />
          <KpiCard label="Maintenance Spend" value={`$${maintCosts.total_cost_usd.toLocaleString()}`} accent="blue" />
          <KpiCard label="Sensor Anomalies" value={fleetAnomalies.length} accent={fleetAnomalies.length > 0 ? "rose" : "emerald"} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <HorizontalBarChart
          title="Machine Utilization (%)"
          data={machines.map((m) => ({
            label: `${m.machine_code} (${m.name})`,
            value: m.utilization_pct,
            max: 100,
            suffix: "%",
            color: m.status === "down" ? "bg-red-500" : "bg-blue-600",
          }))}
        />
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Preventive & Predictive Maintenance Recommendations</h3>
          <div className="space-y-2.5 max-h-64 overflow-y-auto">
            {recommendations.map((rec) => (
              <div key={rec.machine_id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 text-xs">
                <div className="flex items-center justify-between font-semibold mb-1">
                  <span>{rec.machine_code} — {rec.machine_name}</span>
                  <StatusBadge value={rec.failure_risk_level} />
                </div>
                <p className="text-slate-600 dark:text-slate-300">{rec.recommendation}</p>
                <p className="text-[11px] text-slate-400 mt-1">Health: {rec.health_score}% · Hours: {rec.operating_hours}h</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <DataTable
        data={machines}
        searchPlaceholder="Search machine code or name..."
        searchFilter={(m, q) => m.machine_code.toLowerCase().includes(q) || m.name.toLowerCase().includes(q)}
        columns={[
          { key: "code", header: "Code", render: (m) => <span className="font-semibold">{m.machine_code}</span> },
          { key: "name", header: "Machine", render: (m) => m.name },
          { key: "type", header: "Type", render: (m) => m.machine_type },
          { key: "st", header: "Status", render: (m) => <StatusBadge value={m.status} /> },
          { key: "util", header: "Utilization", render: (m) => `${m.utilization_pct.toFixed(1)}%` },
          { key: "health", header: "Health Score", render: (m) => `${m.health_score.toFixed(1)}%` },
          { key: "risk", header: "Failure Risk", render: (m) => <StatusBadge value={m.failure_risk_level} /> },
          { key: "hrs", header: "Op Hours", render: (m) => `${m.operating_hours.toFixed(0)} h` },
          {
            key: "inspect",
            header: "Telemetry",
            render: (m) => (
              <button
                onClick={() => setSelectedMachine(m)}
                className="px-2 py-1 text-xs rounded bg-blue-50 text-blue-700 hover:bg-blue-100"
              >
                Inspect
              </button>
            ),
          },
        ]}
      />

      {selectedMachine && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card-surface p-5">
            <h3 className="text-sm font-semibold mb-3">
              Sensor Telemetry History — {selectedMachine.machine_code} ({selectedMachine.name})
            </h3>
            <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
              {sensorHistory.length === 0 ? (
                <p className="text-slate-500">No telemetry recorded yet.</p>
              ) : (
                sensorHistory.map((s) => (
                  <div key={s.id} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/40">
                    <span>
                      Temp {s.temperature_c}°C · Vib {s.vibration_mm_s} mm/s · {s.pressure_bar} bar · {s.rpm} RPM
                    </span>
                    <StatusBadge value={s.anomaly_flag ? "critical" : "active"} />
                  </div>
                ))
              )}
            </div>
          </div>
          <div className="card-surface p-5">
            <h3 className="text-sm font-semibold mb-3">
              Downtime History — {selectedMachine.machine_code}
            </h3>
            <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
              {downtimeHistory.length === 0 ? (
                <p className="text-slate-500">No downtime events logged.</p>
              ) : (
                downtimeHistory.map((d) => (
                  <div key={d.id} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/40 flex justify-between">
                    <div>
                      <p className="font-semibold capitalize">{d.category}: {d.reason}</p>
                      <p className="text-slate-500">{new Date(d.started_at).toLocaleString()}</p>
                    </div>
                    <span className="font-semibold text-rose-600">{d.duration_minutes}m (-{d.production_loss_units}u)</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      <div>
        <h2 className="text-lg font-semibold mb-3">Maintenance Work Orders</h2>
        <DataTable
          data={maintenance}
          pageSize={6}
          columns={[
            { key: "t", header: "Title", render: (r) => <span className="font-medium">{r.title}</span> },
            { key: "m", header: "Machine ID", render: (r) => `#${r.machine_id}` },
            { key: "ty", header: "Type", render: (r) => <StatusBadge value={r.maintenance_type} /> },
            { key: "pr", header: "Priority", render: (r) => <StatusBadge value={r.priority} /> },
            { key: "st", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
            { key: "as", header: "Assigned", render: (r) => r.assigned_to || "-" },
            { key: "cost", header: "Cost", render: (r) => `$${r.cost.toFixed(2)}` },
            {
              key: "act",
              header: "Action",
              render: (r) =>
                canWriteMaint && r.status !== "completed" ? (
                  <button
                    onClick={() => completeMaint(r.id)}
                    className="px-2.5 py-1 text-xs rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                  >
                    Mark Completed
                  </button>
                ) : (
                  <span className="text-xs text-slate-400">—</span>
                ),
            },
          ]}
        />
      </div>

      {(spareParts.length > 0 || mtbfList.length > 0 || overdueCals.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <h2 className="text-lg font-semibold mb-3">MRO Spare Parts Stock</h2>
            <DataTable
              data={spareParts}
              pageSize={5}
              columns={[
                { key: "pn", header: "Part #", render: (p) => <span className="font-semibold">{p.part_number}</span> },
                { key: "n", header: "Component", render: (p) => p.name },
                { key: "q", header: "On Hand", render: (p) => `${p.quantity_on_hand} (min ${p.reorder_point})` },
                { key: "c", header: "Unit Cost", render: (p) => `$${p.unit_cost_usd}` },
              ]}
            />
          </div>
          <div>
            <h2 className="text-lg font-semibold mb-3">Reliability (MTBF / MTTR) & Overdue Calibrations ({overdueCals.length})</h2>
            <DataTable
              data={mtbfList}
              pageSize={5}
              columns={[
                { key: "mc", header: "Machine", render: (r) => <span className="font-semibold">{r.machine_code}</span> },
                { key: "fl", header: "Failures", render: (r) => r.failure_events },
                { key: "mtbf", header: "MTBF", render: (r) => `${r.mtbf_hours} h` },
                { key: "mttr", header: "MTTR", render: (r) => `${r.mttr_hours} h` },
              ]}
            />
          </div>
        </div>
      )}

      {/* Modals */}
      <Modal open={showMachineModal} title="Register Industrial Machine" onClose={() => setShowMachineModal(false)}>
        <form onSubmit={registerMachine} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Machine Code</label>
              <input required className="input-field" value={machForm.machine_code} onChange={(e) => setMachForm({ ...machForm, machine_code: e.target.value })} placeholder="MC-CNC-09" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Serial Number</label>
              <input required className="input-field" value={machForm.serial_number} onChange={(e) => setMachForm({ ...machForm, serial_number: e.target.value })} placeholder="SN-2026-889" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Machine Name</label>
            <input required className="input-field" value={machForm.name} onChange={(e) => setMachForm({ ...machForm, name: e.target.value })} placeholder="CNC Vertical Center" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Factory</label>
              <select className="input-field" value={machForm.factory_id} onChange={(e) => setMachForm({ ...machForm, factory_id: Number(e.target.value) })}>
                {factories.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Department</label>
              <select className="input-field" value={machForm.department_id} onChange={(e) => setMachForm({ ...machForm, department_id: Number(e.target.value) })}>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Register Equipment</button>
        </form>
      </Modal>

      <Modal open={showSensorModal} title="Ingest Machine Sensor Telemetry" onClose={() => setShowSensorModal(false)}>
        <form onSubmit={ingestSensor} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Machine</label>
            <select className="input-field" value={sensorForm.machine_id} onChange={(e) => setSensorForm({ ...sensorForm, machine_id: Number(e.target.value) })}>
              {machines.map((m) => <option key={m.id} value={m.id}>{m.machine_code} — {m.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Temperature (°C)</label>
              <input type="number" step="0.1" className="input-field" value={sensorForm.temperature_c} onChange={(e) => setSensorForm({ ...sensorForm, temperature_c: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Vibration (mm/s)</label>
              <input type="number" step="0.1" className="input-field" value={sensorForm.vibration_mm_s} onChange={(e) => setSensorForm({ ...sensorForm, vibration_mm_s: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Pressure (bar)</label>
              <input type="number" step="0.1" className="input-field" value={sensorForm.pressure_bar} onChange={(e) => setSensorForm({ ...sensorForm, pressure_bar: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">RPM</label>
              <input type="number" className="input-field" value={sensorForm.rpm} onChange={(e) => setSensorForm({ ...sensorForm, rpm: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Submit Telemetry Reading</button>
        </form>
      </Modal>

      <Modal open={showMaintModal} title="Schedule Maintenance Work Order" onClose={() => setShowMaintModal(false)}>
        <form onSubmit={createMaint} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Machine</label>
            <select className="input-field" value={maintForm.machine_id} onChange={(e) => setMaintForm({ ...maintForm, machine_id: Number(e.target.value) })}>
              {machines.map((m) => <option key={m.id} value={m.id}>{m.machine_code} — {m.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Title</label>
            <input required className="input-field" value={maintForm.title} onChange={(e) => setMaintForm({ ...maintForm, title: e.target.value })} placeholder="Spindle alignment & sensor calibration" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Type</label>
              <select className="input-field" value={maintForm.maintenance_type} onChange={(e) => setMaintForm({ ...maintForm, maintenance_type: e.target.value })}>
                <option value="preventive">Preventive</option>
                <option value="predictive">Predictive</option>
                <option value="corrective">Corrective</option>
                <option value="emergency">Emergency</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Priority</label>
              <select className="input-field" value={maintForm.priority} onChange={(e) => setMaintForm({ ...maintForm, priority: e.target.value })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Create Work Order</button>
        </form>
      </Modal>

      <Modal open={showDowntimeModal} title="Record Machine Downtime Event" onClose={() => setShowDowntimeModal(false)}>
        <form onSubmit={logDowntime} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Machine</label>
            <select className="input-field" value={downtimeForm.machine_id} onChange={(e) => setDowntimeForm({ ...downtimeForm, machine_id: Number(e.target.value) })}>
              {machines.map((m) => <option key={m.id} value={m.id}>{m.machine_code} — {m.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <select className="input-field" value={downtimeForm.category} onChange={(e) => setDowntimeForm({ ...downtimeForm, category: e.target.value })}>
                <option value="mechanical">Mechanical</option>
                <option value="electrical">Electrical</option>
                <option value="changeover">Changeover</option>
                <option value="material_shortage">Material Shortage</option>
                <option value="planned">Planned</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Duration (minutes)</label>
              <input type="number" min={1} className="input-field" value={downtimeForm.duration_minutes} onChange={(e) => setDowntimeForm({ ...downtimeForm, duration_minutes: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Reason</label>
            <input required className="input-field" value={downtimeForm.reason} onChange={(e) => setDowntimeForm({ ...downtimeForm, reason: e.target.value })} placeholder="Servo fault / tool change" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Production Loss (units)</label>
            <input type="number" min={0} className="input-field" value={downtimeForm.production_loss_units} onChange={(e) => setDowntimeForm({ ...downtimeForm, production_loss_units: Number(e.target.value) })} />
          </div>
          <button type="submit" className="btn-primary w-full">Save Downtime Record</button>
        </form>
      </Modal>
    </div>
  );
};
