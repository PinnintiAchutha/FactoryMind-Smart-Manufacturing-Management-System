import React, { useCallback, useEffect, useState } from "react";
import { ClipboardCheck, Plus, Search } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { CorrectiveAction, DefectRecord, ProductionBatch, QualityInspection } from "../types";

export const QualityPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("quality:write");

  const [inspections, setInspections] = useState<QualityInspection[]>([]);
  const [defects, setDefects] = useState<DefectRecord[]>([]);
  const [capas, setCapas] = useState<CorrectiveAction[]>([]);
  const [batches, setBatches] = useState<ProductionBatch[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [spc, setSpc] = useState<any>(null);
  const [samplingPlans, setSamplingPlans] = useState<any[]>([]);
  const [rootCauses, setRootCauses] = useState<{ total_defective_units: number; open_capa_count: number; closed_capa_count: number; by_severity: Record<string, number> } | null>(null);
  const [aqlLotSize, setAqlLotSize] = useState(500);
  const [aqlResult, setAqlResult] = useState<{ recommended_sample_size: number; accept_number: number; reject_number: number } | null>(null);
  const [traceQuery, setTraceQuery] = useState("BAT-2612-A1");
  const [traceResult, setTraceResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [showDefectModal, setShowDefectModal] = useState(false);
  const [showCapaModal, setShowCapaModal] = useState(false);

  const [form, setForm] = useState({
    batch_id: 1,
    inspector_name: "Rohan Deshmukh",
    sample_size: 50,
    passed_count: 48,
    rejected_count: 2,
    notes: "",
  });

  const [defectForm, setDefectForm] = useState({
    inspection_id: 1,
    defect_type: "dimensional",
    severity: "major",
    quantity: 2,
    root_cause: "Tool wear drift",
    disposition: "rework",
  });

  const [capaForm, setCapaForm] = useState({
    defect_id: 1,
    action_title: "",
    owner_name: "Rohan Deshmukh",
    due_date: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 16),
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ins, def, cap, bat, sum, spcRes, plansRes, rcRes] = await Promise.all([
        apiRequest<QualityInspection[]>("/quality/inspections"),
        apiRequest<DefectRecord[]>("/quality/defects"),
        apiRequest<CorrectiveAction[]>("/quality/capa"),
        apiRequest<ProductionBatch[]>("/production/batches"),
        apiRequest<any>("/quality/summary"),
        apiRequest<any>("/quality/spc"),
        apiRequest<any[]>("/quality/sampling-plans").catch(() => []),
        apiRequest<any>("/quality/defects/root-causes").catch(() => null),
      ]);
      setInspections(ins);
      setDefects(def);
      setCapas(cap);
      setBatches(bat);
      setSummary(sum);
      setSpc(spcRes);
      setSamplingPlans(plansRes || []);
      if (rcRes?.by_severity) setRootCauses(rcRes);
      if (bat.length) setForm((f) => ({ ...f, batch_id: bat[0].id }));
      if (ins.length) setDefectForm((d) => ({ ...d, inspection_id: ins[0].id }));
      if (def.length) setCapaForm((c) => ({ ...c, defect_id: def[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const submitInspection = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/quality/inspections", { method: "POST", body: JSON.stringify(form) });
    setShowModal(false);
    loadAll();
  };

  const calculateAqlSample = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest<{ recommended_sample_size: number; accept_number: number; reject_number: number }>(
      `/quality/sampling-plans/calculate?lot_size=${aqlLotSize}&aql_pct=1.5&sample_ratio_pct=5.0&min_sample_size=10`
    );
    setAqlResult(res);
  };

  const submitDefect = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/quality/defects", { method: "POST", body: JSON.stringify(defectForm) });
    setShowDefectModal(false);
    loadAll();
  };

  const submitCapa = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/quality/capa", {
      method: "POST",
      body: JSON.stringify({ ...capaForm, due_date: new Date(capaForm.due_date).toISOString() }),
    });
    setShowCapaModal(false);
    setCapaForm({ ...capaForm, action_title: "" });
    loadAll();
  };

  const runTrace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!traceQuery.trim()) return;
    try {
      const data = await apiRequest<any>(`/quality/traceability/${encodeURIComponent(traceQuery.trim())}`);
      setTraceResult(data);
    } catch (err: any) {
      setTraceResult({ error: err.message });
    }
  };

  const closeCapa = async (id: number) => {
    await apiRequest(`/quality/capa/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "closed", verification_notes: "Verified via SPC audit" }),
    });
    loadAll();
  };

  if (loading && !summary) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Quality Management System (QMS)</h1>
          <p className="text-sm text-slate-500">Inspections, defect classification, CAPA workflows, and batch traceability</p>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <button onClick={() => setShowDefectModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Log Defect
            </button>
            <button onClick={() => setShowCapaModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Create CAPA
            </button>
            <button onClick={() => setShowModal(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Record Inspection
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <KpiCard label="Total Inspections" value={summary?.total_inspections || 0} accent="blue" />
        <KpiCard label="Overall Pass Rate" value={`${summary?.overall_pass_rate_pct || 100}%`} accent="emerald" />
        <KpiCard label="Avg Quality Score" value={`${summary?.avg_quality_score || 100}%`} accent="blue" />
        <KpiCard label="Rejected Units" value={summary?.total_rejected_units || 0} accent="rose" />
      </div>

      {spc && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card-surface p-5">
            <h3 className="text-sm font-semibold mb-3">Statistical Process Control (SPC) Capability</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                <p className="text-slate-500">Mean Score</p>
                <p className="text-base font-bold">{spc.mean_score_pct}%</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                <p className="text-slate-500">Control Limits</p>
                <p className="text-base font-bold">{spc.lcl_pct}% – {spc.ucl_pct}%</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                <p className="text-slate-500">Cpk Estimate</p>
                <p className="text-base font-bold">{spc.cpk_estimate}</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                <p className="text-slate-500">Out of Control</p>
                <p className="text-base font-bold text-rose-600">{spc.out_of_control_count}</p>
              </div>
            </div>
          </div>
          {spc.pareto_defects?.length > 0 && (
            <HorizontalBarChart
              title="Pareto Defect Breakdown (%)"
              data={spc.pareto_defects.map((p: any) => ({
                label: p.defect_type,
                value: p.share_pct,
                max: 100,
                suffix: `% (${p.quantity})`,
                color: "bg-rose-600",
              }))}
            />
          )}
        </div>
      )}

      {/* Batch Traceability */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
          <ClipboardCheck className="w-4 h-4 text-blue-600" />
          Product Batch Traceability Lookup
        </h3>
        <form onSubmit={runTrace} className="flex flex-wrap gap-2 mb-4">
          <input
            value={traceQuery}
            onChange={(e) => setTraceQuery(e.target.value)}
            className="input-field max-w-xs"
            placeholder="Enter Batch # (e.g. BAT-2612-A1)"
          />
          <button type="submit" className="btn-primary">
            <Search className="w-4 h-4" /> Trace Batch
          </button>
        </form>
        {traceResult && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 text-xs space-y-1">
            {traceResult.error ? (
              <p className="text-red-600">{traceResult.error}</p>
            ) : (
              <>
                <p className="font-semibold text-sm">
                  Batch {traceResult.batch_number} · <StatusBadge value={traceResult.status} />
                </p>
                <p>
                  Product: {traceResult.production_order?.product_name} · Factory: {traceResult.production_order?.factory_name} · Lot:{" "}
                  {traceResult.raw_material_lot || "N/A"}
                </p>
                <p>
                  Inspections: {traceResult.inspections?.length || 0} · Defects: {traceResult.defects?.length || 0} · CAPAs:{" "}
                  {traceResult.corrective_actions?.length || 0}
                </p>
              </>
            )}
          </div>
        )}
      </div>

      <DataTable
        data={inspections}
        searchPlaceholder="Search inspection code or inspector..."
        searchFilter={(i, q) => i.inspection_code.toLowerCase().includes(q) || i.inspector_name.toLowerCase().includes(q)}
        columns={[
          { key: "c", header: "Inspection #", render: (i) => <span className="font-semibold">{i.inspection_code}</span> },
          { key: "b", header: "Batch ID", render: (i) => `#${i.batch_id}` },
          { key: "in", header: "Inspector", render: (i) => i.inspector_name },
          { key: "sp", header: "Sample / Pass / Rej", render: (i) => `${i.sample_size} / ${i.passed_count} / ${i.rejected_count}` },
          { key: "sc", header: "Score", render: (i) => `${i.quality_score.toFixed(1)}%` },
          { key: "res", header: "Result", render: (i) => <StatusBadge value={i.result} /> },
        ]}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-lg font-semibold">Defect Records ({defects.length})</h2>
            {rootCauses && (
              <div className="flex gap-2 text-xs">
                <span className="px-2 py-0.5 rounded bg-rose-50 text-rose-700">Critical: {rootCauses.by_severity.critical || 0}</span>
                <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-700">Open CAPA: {rootCauses.open_capa_count}</span>
                <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700">Closed CAPA: {rootCauses.closed_capa_count}</span>
              </div>
            )}
          </div>
          <DataTable
            data={defects}
            pageSize={5}
            columns={[
              { key: "t", header: "Type", render: (d) => <span className="capitalize font-medium">{d.defect_type}</span> },
              { key: "s", header: "Severity", render: (d) => <StatusBadge value={d.severity} /> },
              { key: "q", header: "Qty", render: (d) => d.quantity },
              { key: "disp", header: "Disposition", render: (d) => d.disposition },
            ]}
          />
        </div>
        <div>
          <h2 className="text-lg font-semibold mb-3">Corrective & Preventive Actions (CAPA)</h2>
          <DataTable
            data={capas}
            pageSize={5}
            columns={[
              { key: "t", header: "Action", render: (c) => <span className="font-medium">{c.action_title}</span> },
              { key: "o", header: "Owner", render: (c) => c.owner_name },
              { key: "s", header: "Status", render: (c) => <StatusBadge value={c.status} /> },
              {
                key: "a",
                header: "Verify",
                render: (c) =>
                  canWrite && c.status !== "closed" ? (
                    <button onClick={() => closeCapa(c.id)} className="px-2 py-1 text-xs rounded bg-emerald-50 text-emerald-700">
                      Close
                    </button>
                  ) : (
                    "—"
                  ),
              },
            ]}
          />
        </div>
      </div>

      {(samplingPlans.length > 0 || true) && (
        <div className="card-surface p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-semibold">AQL Statistical Sampling Plans & Lot Calculator</h3>
            <form onSubmit={calculateAqlSample} className="flex items-center gap-2 text-xs">
              <label className="text-slate-500">Lot Size:</label>
              <input
                type="number"
                min={1}
                value={aqlLotSize}
                onChange={(e) => setAqlLotSize(Number(e.target.value))}
                className="input-field w-24 text-xs"
                aria-label="AQL Lot Size"
              />
              <button type="submit" className="btn-secondary text-xs">Calculate Sample</button>
            </form>
          </div>
          {aqlResult && (
            <div className="p-3 rounded-lg bg-blue-50 dark:bg-blue-950/30 text-xs flex flex-wrap gap-4">
              <span>Recommended Sample: <strong>{aqlResult.recommended_sample_size}</strong> units</span>
              <span>Accept Max: <strong>{aqlResult.accept_number}</strong></span>
              <span>Reject Min: <strong>{aqlResult.reject_number}</strong></span>
            </div>
          )}
          {samplingPlans.length > 0 && (
            <DataTable
              data={samplingPlans}
              pageSize={4}
              columns={[
                { key: "code", header: "Plan Code", render: (p) => <span className="font-semibold">{p.plan_code}</span> },
                { key: "cat", header: "Category", render: (p) => p.product_category },
                { key: "lvl", header: "Level", render: (p) => p.inspection_level },
                { key: "aql", header: "AQL %", render: (p) => `${p.aql_limit_pct}%` },
                { key: "ratio", header: "Sample Ratio", render: (p) => `${p.sample_ratio_pct}% (min ${p.min_sample_size})` },
              ]}
            />
          )}
        </div>
      )}

      <Modal open={showModal} title="Record Quality Inspection" onClose={() => setShowModal(false)}>
        <form onSubmit={submitInspection} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Production Batch</label>
            <select className="input-field" value={form.batch_id} onChange={(e) => setForm({ ...form, batch_id: Number(e.target.value) })}>
              {batches.map((b) => <option key={b.id} value={b.id}>{b.batch_number} ({b.quantity_produced} units)</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Inspector Name</label>
            <input required className="input-field" value={form.inspector_name} onChange={(e) => setForm({ ...form, inspector_name: e.target.value })} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Sample Size</label>
              <input type="number" min={1} className="input-field" value={form.sample_size} onChange={(e) => setForm({ ...form, sample_size: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Passed</label>
              <input type="number" min={0} className="input-field" value={form.passed_count} onChange={(e) => setForm({ ...form, passed_count: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Rejected</label>
              <input type="number" min={0} className="input-field" value={form.rejected_count} onChange={(e) => setForm({ ...form, rejected_count: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Inspection</button>
        </form>
      </Modal>

      <Modal open={showDefectModal} title="Log Product Defect" onClose={() => setShowDefectModal(false)}>
        <form onSubmit={submitDefect} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Inspection</label>
            <select className="input-field" value={defectForm.inspection_id} onChange={(e) => setDefectForm({ ...defectForm, inspection_id: Number(e.target.value) })}>
              {inspections.map((i) => <option key={i.id} value={i.id}>{i.inspection_code} (Score {i.quality_score}%)</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Defect Type</label>
              <select className="input-field" value={defectForm.defect_type} onChange={(e) => setDefectForm({ ...defectForm, defect_type: e.target.value })}>
                <option value="dimensional">Dimensional</option>
                <option value="surface">Surface</option>
                <option value="structural">Structural</option>
                <option value="assembly">Assembly</option>
                <option value="electrical">Electrical</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Severity</label>
              <select className="input-field" value={defectForm.severity} onChange={(e) => setDefectForm({ ...defectForm, severity: e.target.value })}>
                <option value="minor">Minor</option>
                <option value="major">Major</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Quantity</label>
              <input type="number" min={1} className="input-field" value={defectForm.quantity} onChange={(e) => setDefectForm({ ...defectForm, quantity: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Disposition</label>
              <select className="input-field" value={defectForm.disposition} onChange={(e) => setDefectForm({ ...defectForm, disposition: e.target.value })}>
                <option value="rework">Rework</option>
                <option value="scrap">Scrap</option>
                <option value="return_to_vendor">Return to Vendor</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Root Cause</label>
            <input required className="input-field" value={defectForm.root_cause} onChange={(e) => setDefectForm({ ...defectForm, root_cause: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Save Defect Record</button>
        </form>
      </Modal>

      <Modal open={showCapaModal} title="Create Corrective & Preventive Action (CAPA)" onClose={() => setShowCapaModal(false)}>
        <form onSubmit={submitCapa} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Related Defect</label>
            <select className="input-field" value={capaForm.defect_id} onChange={(e) => setCapaForm({ ...capaForm, defect_id: Number(e.target.value) })}>
              {defects.map((d) => <option key={d.id} value={d.id}>#{d.id} — {d.defect_type} ({d.severity})</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Action Title</label>
            <input required className="input-field" value={capaForm.action_title} onChange={(e) => setCapaForm({ ...capaForm, action_title: e.target.value })} placeholder="Recalibrate CNC spindle offset" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Owner</label>
              <input required className="input-field" value={capaForm.owner_name} onChange={(e) => setCapaForm({ ...capaForm, owner_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Due Date</label>
              <input type="datetime-local" required className="input-field" value={capaForm.due_date} onChange={(e) => setCapaForm({ ...capaForm, due_date: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Create CAPA</button>
        </form>
      </Modal>
    </div>
  );
};
