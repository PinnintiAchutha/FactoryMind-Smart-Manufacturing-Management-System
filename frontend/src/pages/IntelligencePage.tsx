import React, { useCallback, useEffect, useState } from "react";
import { BrainCircuit, Play, RefreshCw, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { ErrorBanner, HorizontalBarChart, LoadingState, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { MLModelRecord, Machine } from "../types";

export const IntelligencePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canTrain = hasPermission("ml:train");

  const [models, setModels] = useState<MLModelRecord[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [selectedMachineId, setSelectedMachineId] = useState<string>("");
  const [insights, setInsights] = useState<any>(null);
  const [selectedModel, setSelectedModel] = useState<string>("machine_failure");
  const [featureWeights, setFeatureWeights] = useState<{ feature: string; importance: number }[]>([]);
  const [driftReport, setDriftReport] = useState<{ overall_status: string; drift_alert_count: number; features: { feature: string; z_shift: number; drift_detected: boolean }[] } | null>(null);
  const [batchScan, setBatchScan] = useState<{ machines_scored: number; high_risk_count: number; predictions: { machine_code: string; machine_name: string; failure_probability: number; risk_level: string }[] } | null>(null);
  const [predictionOutput, setPredictionOutput] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [failureInputs, setFailureInputs] = useState({
    temperature_c: 88.5,
    vibration_mm_s: 6.4,
    pressure_bar: 7.8,
    rpm: 1420,
    power_kw: 24.5,
    operating_hours: 4800,
    days_since_maintenance: 65,
  });

  const [demandInputs, setDemandInputs] = useState({
    month: 11,
    day_of_week: 2,
    promo_active: 1,
    unit_price: 145,
    lag_7d_units: 480,
    lag_30d_avg_units: 440,
    backlog_units: 220,
  });

  const [invInputs, setInvInputs] = useState({
    current_stock: 420,
    daily_production_rate: 310,
    material_per_unit: 1.5,
    lead_time_days: 7,
    safety_stock: 150,
    supplier_reliability: 94,
  });

  const [defectInputs, setDefectInputs] = useState({
    temperature_c: 86.0,
    vibration_mm_s: 5.6,
    cycle_time_sec: 140,
    material_thickness_mm: 4.2,
    operator_experience_yrs: 3.5,
    line_speed_pct: 96,
  });

  const [effInputs, setEffInputs] = useState({
    planned_runtime_min: 480,
    downtime_min: 24,
    ideal_cycle_sec: 45,
    units_produced: 560,
    defective_units: 7,
    shift_workers: 12,
    machine_health_score: 92,
  });

  const [anomInputs, setAnomInputs] = useState({
    temperature_c: 96.5,
    vibration_mm_s: 8.2,
    pressure_bar: 10.9,
    rpm: 2150,
    power_kw: 34.0,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [mRes, iRes, machRes, drRes] = await Promise.all([
        apiRequest<MLModelRecord[]>("/ml/models"),
        apiRequest<any>("/ml/insights"),
        apiRequest<Machine[]>("/machines"),
        apiRequest<any>("/ml/drift").catch(() => null),
      ]);
      setModels(mRes);
      setInsights(iRes);
      setMachines(machRes);
      if (drRes?.features) setDriftReport(drRes);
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
    if (!selectedModel) return;
    apiRequest<{ features: { feature: string; importance: number }[] }>(`/ml/models/${selectedModel}/features`)
      .then((res) => setFeatureWeights(res.features || []))
      .catch(() => setFeatureWeights([]));
  }, [selectedModel]);

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      const updated = await apiRequest<MLModelRecord[]>("/ml/train", { method: "POST" });
      setModels(updated);
    } finally {
      setRetraining(false);
    }
  };

  const runFleetBatchScan = async () => {
    const res = await apiRequest<any>("/ml/predict/batch-machine-failure", { method: "POST" });
    setBatchScan(res);
  };

  const runPrediction = async (e: React.FormEvent) => {
    e.preventDefault();
    const endpointMap: Record<string, { path: string; body: any }> = {
      machine_failure: {
        path: "/ml/predict/machine-failure",
        body: selectedMachineId ? { ...failureInputs, machine_id: Number(selectedMachineId) } : failureInputs,
      },
      demand_forecast: { path: "/ml/predict/demand", body: demandInputs },
      inventory_requirement: { path: "/ml/predict/inventory", body: invInputs },
      defect_classification: { path: "/ml/predict/defect", body: defectInputs },
      efficiency_prediction: { path: "/ml/predict/efficiency", body: effInputs },
      anomaly_detection: { path: "/ml/predict/anomaly", body: anomInputs },
    };
    const cfg = endpointMap[selectedModel];
    const res = await apiRequest<any>(cfg.path, { method: "POST", body: JSON.stringify(cfg.body) });
    setPredictionOutput(res);
  };

  if (loading && models.length === 0) return <LoadingState label="Loading local Scikit-learn ML models..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <BrainCircuit className="w-6 h-6 text-blue-600" />
            AI & Machine Learning Manufacturing Hub
          </h1>
          <p className="text-sm text-slate-500">
            100% local Scikit-learn pipelines (no external API keys) · Validated held-out test metrics shown per model
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={runFleetBatchScan} className="btn-secondary">
            <Play className="w-4 h-4" /> Scan Fleet Risk
          </button>
          {canTrain && (
            <button onClick={handleRetrain} disabled={retraining} className="btn-primary">
              <RefreshCw className={`w-4 h-4 ${retraining ? "animate-spin" : ""}`} />
              {retraining ? "Retraining Pipelines..." : "Retrain All 6 Models"}
            </button>
          )}
        </div>
      </div>

      {/* Model Registry Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {models.map((m) => (
          <div
            key={m.model_key}
            onClick={() => {
              setSelectedModel(m.model_key);
              setPredictionOutput(null);
            }}
            className={`card-surface p-4 cursor-pointer transition-all ${
              selectedModel === m.model_key ? "ring-2 ring-blue-600" : "hover:border-blue-400"
            }`}
          >
            <div className="flex items-start justify-between gap-2 mb-2">
              <div>
                <p className="font-semibold text-sm">{m.display_name}</p>
                <p className="text-xs text-slate-500">{m.algorithm}</p>
              </div>
              <StatusBadge value={m.task_type} />
            </div>
            <div className="text-xs bg-slate-50 dark:bg-slate-800/60 rounded-lg p-2.5 space-y-1">
              <p className="font-semibold text-slate-500 uppercase text-[10px]">Validated Test-Split Metrics ({m.training_rows} train rows)</p>
              <div className="flex flex-wrap gap-2">
                {Object.entries(m.validation_metrics)
                  .filter(([k]) => k !== "classes" && k !== "test_samples")
                  .map(([k, v]) => (
                    <span key={k} className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-medium">
                      {k}: {String(v)}
                    </span>
                  ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Interactive Prediction Console & Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card-surface p-5">
          <h3 className="text-base font-semibold mb-4 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-blue-600" />
            Live Inference Console: {models.find((m) => m.model_key === selectedModel)?.display_name}
          </h3>

          <form onSubmit={runPrediction} className="space-y-4">
            {selectedModel === "machine_failure" && (
              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Apply Risk Score to Machine (Optional)</label>
                  <select
                    className="input-field max-w-sm"
                    value={selectedMachineId}
                    onChange={(e) => setSelectedMachineId(e.target.value)}
                  >
                    <option value="">Simulation only (no machine update)</option>
                    {machines.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.machine_code} — {m.name} ({m.health_score}% health)
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {Object.entries(failureInputs).map(([k, v]) => (
                    <div key={k}>
                      <label className="block text-xs font-medium mb-1">{k}</label>
                      <input
                        type="number"
                        step="0.1"
                        className="input-field"
                        value={v}
                        onChange={(e) => setFailureInputs({ ...failureInputs, [k]: Number(e.target.value) })}
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedModel === "demand_forecast" && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(demandInputs).map(([k, v]) => (
                  <div key={k}>
                    <label className="block text-xs font-medium mb-1">{k}</label>
                    <input
                      type="number"
                      step="0.1"
                      className="input-field"
                      value={v}
                      onChange={(e) => setDemandInputs({ ...demandInputs, [k]: Number(e.target.value) })}
                    />
                  </div>
                ))}
              </div>
            )}

            {selectedModel === "inventory_requirement" && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(invInputs).map(([k, v]) => (
                  <div key={k}>
                    <label className="block text-xs font-medium mb-1">{k}</label>
                    <input
                      type="number"
                      step="0.1"
                      className="input-field"
                      value={v}
                      onChange={(e) => setInvInputs({ ...invInputs, [k]: Number(e.target.value) })}
                    />
                  </div>
                ))}
              </div>
            )}

            {selectedModel === "defect_classification" && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(defectInputs).map(([k, v]) => (
                  <div key={k}>
                    <label className="block text-xs font-medium mb-1">{k}</label>
                    <input
                      type="number"
                      step="0.1"
                      className="input-field"
                      value={v}
                      onChange={(e) => setDefectInputs({ ...defectInputs, [k]: Number(e.target.value) })}
                    />
                  </div>
                ))}
              </div>
            )}

            {selectedModel === "efficiency_prediction" && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(effInputs).map(([k, v]) => (
                  <div key={k}>
                    <label className="block text-xs font-medium mb-1">{k}</label>
                    <input
                      type="number"
                      step="0.1"
                      className="input-field"
                      value={v}
                      onChange={(e) => setEffInputs({ ...effInputs, [k]: Number(e.target.value) })}
                    />
                  </div>
                ))}
              </div>
            )}

            {selectedModel === "anomaly_detection" && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {Object.entries(anomInputs).map(([k, v]) => (
                  <div key={k}>
                    <label className="block text-xs font-medium mb-1">{k}</label>
                    <input
                      type="number"
                      step="0.1"
                      className="input-field"
                      value={v}
                      onChange={(e) => setAnomInputs({ ...anomInputs, [k]: Number(e.target.value) })}
                    />
                  </div>
                ))}
              </div>
            )}

            <button type="submit" className="btn-primary">
              <Play className="w-4 h-4" /> Run Local ML Prediction
            </button>
          </form>

          {predictionOutput && (
            <div className="mt-5 p-4 rounded-xl bg-slate-900 text-slate-100 text-xs overflow-x-auto">
              <p className="text-blue-400 font-semibold mb-2">
                Prediction Result (Source: {predictionOutput.prediction_source})
              </p>
              <pre className="whitespace-pre-wrap">{JSON.stringify(predictionOutput.prediction, null, 2)}</pre>
            </div>
          )}
        </div>

        <div className="space-y-6">
          <HorizontalBarChart
            title="Validated Model Scores (%)"
            data={models.map((m) => {
              const score = m.validation_metrics.accuracy ?? m.validation_metrics.r2_score ?? 0;
              return {
                label: m.display_name,
                value: Math.round(Number(score) * 1000) / 10,
                max: 100,
                suffix: m.validation_metrics.accuracy !== undefined ? "% acc" : "% R²",
                color: "bg-indigo-600",
              };
            })}
          />
          {featureWeights.length > 0 && (
            <HorizontalBarChart
              title={`Feature Importance (${selectedModel})`}
              data={featureWeights.map((fw) => ({
                label: fw.feature,
                value: Math.round(fw.importance * 1000) / 10,
                max: 100,
                suffix: "%",
                color: "bg-sky-600",
              }))}
            />
          )}
          {driftReport && (
            <div className="card-surface p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold">Telemetry Drift Monitor</h3>
                <StatusBadge value={driftReport.overall_status === "stable" ? "active" : "critical"} />
              </div>
              <div className="space-y-1.5 text-xs">
                {driftReport.features.map((f) => (
                  <div key={f.feature} className="flex justify-between">
                    <span>{f.feature}</span>
                    <span className={f.drift_detected ? "text-rose-600 font-semibold" : "text-slate-500"}>
                      Z={f.z_shift}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
          {batchScan && (
            <div className="card-surface p-5">
              <h3 className="text-sm font-semibold mb-2">
                Fleet Failure Scan ({batchScan.machines_scored} scored · {batchScan.high_risk_count} high risk)
              </h3>
              <div className="space-y-1.5 text-xs">
                {batchScan.predictions.slice(0, 5).map((p) => (
                  <div key={p.machine_code} className="flex items-center justify-between">
                    <span>{p.machine_code} — {p.machine_name}</span>
                    <span className="font-mono">{Math.round(p.failure_probability * 100)}% ({p.risk_level})</span>
                  </div>
                ))}
              </div>
            </div>
          )}
          <div className="card-surface p-5">
            <h3 className="text-sm font-semibold mb-3">Intelligent Operational Recommendations</h3>
            <div className="space-y-2.5 text-xs">
              {(insights?.recommendations || []).map((rec: string, idx: number) => (
                <div key={idx} className="p-3 rounded-lg bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-900 text-slate-700 dark:text-slate-200">
                  {rec}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
