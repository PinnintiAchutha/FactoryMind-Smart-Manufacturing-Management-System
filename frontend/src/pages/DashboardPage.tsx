import React, { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Cog, Factory as FactoryIcon, Gauge, Package, RefreshCw } from "lucide-react";
import { apiRequest } from "../api/client";
import { ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, StatusBadge } from "../components/UI";
import { useLiveEvents } from "../context/WebSocketContext";
import type { Factory } from "../types";

export const DashboardPage: React.FC = () => {
  const [factories, setFactories] = useState<Factory[]>([]);
  const [selectedFactory, setSelectedFactory] = useState<string>("");
  const [summary, setSummary] = useState<any>(null);
  const [bottlenecks, setBottlenecks] = useState<any>(null);
  const [healthMatrix, setHealthMatrix] = useState<
    {
      factory_id: number;
      code: string;
      name: string;
      machine_count: number;
      avg_machine_health: number;
      running_pct: number;
      open_maintenance_tickets: number;
      active_orders: number;
      readiness_score: number;
    }[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { events } = useLiveEvents();

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = selectedFactory ? `?factory_id=${selectedFactory}` : "";
      const [facs, sum, btl, mtx] = await Promise.all([
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<any>(`/dashboard/summary${qs}`),
        apiRequest<any>("/dashboard/bottlenecks"),
        apiRequest<{ factories: any[] }>("/dashboard/health-matrix").catch(() => ({ factories: [] })),
      ]);
      setFactories(facs);
      setSummary(sum);
      setBottlenecks(btl);
      setHealthMatrix(mtx.factories || []);
    } catch (err: any) {
      setError(err.message || "Failed to load dashboard summary");
    } finally {
      setLoading(false);
    }
  }, [selectedFactory]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading && !summary) return <LoadingState label="Loading enterprise manufacturing metrics..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;
  if (!summary) return null;

  const k = summary.kpis;
  const oeeChart = [
    { label: "Overall OEE", value: k.oee_pct, max: 100, suffix: "%", color: "bg-blue-600" },
    { label: "Availability", value: k.availability_pct, max: 100, suffix: "%", color: "bg-emerald-600" },
    { label: "Performance", value: k.performance_pct, max: 100, suffix: "%", color: "bg-sky-600" },
    { label: "Quality Pass Rate", value: k.quality_pass_rate_pct, max: 100, suffix: "%", color: "bg-indigo-600" },
  ];

  const machineChart = [
    { label: "Running", value: summary.machine_status_breakdown.running || 0, max: Math.max(k.total_machines, 1), color: "bg-emerald-500" },
    { label: "Idle", value: summary.machine_status_breakdown.idle || 0, max: Math.max(k.total_machines, 1), color: "bg-slate-500" },
    { label: "Maintenance", value: summary.machine_status_breakdown.maintenance || 0, max: Math.max(k.total_machines, 1), color: "bg-amber-500" },
    { label: "Down", value: summary.machine_status_breakdown.down || 0, max: Math.max(k.total_machines, 1), color: "bg-red-500" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Manufacturing Operations Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time OEE, plant capacity, equipment health, and production execution
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={selectedFactory}
            onChange={(e) => setSelectedFactory(e.target.value)}
            className="input-field w-56"
            aria-label="Filter by factory"
          >
            <option value="">All Factories (Enterprise)</option>
            {factories.map((f) => (
              <option key={f.id} value={f.id}>
                {f.code} — {f.name}
              </option>
            ))}
          </select>
          <button onClick={loadData} className="btn-secondary">
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* Primary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          label="Enterprise OEE"
          value={`${k.oee_pct}%`}
          sublabel={`Attainment: ${k.attainment_pct}% (${k.total_completed_units}/${k.total_target_units} units)`}
          icon={<Gauge className="w-5 h-5" />}
          accent="blue"
        />
        <KpiCard
          label="Equipment Health"
          value={`${k.avg_machine_health_score}%`}
          sublabel={`${k.running_machines}/${k.total_machines} running · ${k.avg_machine_utilization_pct}% util`}
          icon={<Cog className="w-5 h-5" />}
          accent={k.down_machines > 0 ? "amber" : "emerald"}
        />
        <KpiCard
          label="Quality Yield"
          value={`${k.quality_pass_rate_pct}%`}
          sublabel={`Scrap: ${k.total_scrap_units} units · ${k.total_batches} batches`}
          icon={<CheckCircle2 className="w-5 h-5" />}
          accent="emerald"
        />
        <KpiCard
          label="Inventory & Alerts"
          value={`$${k.inventory_valuation_usd.toLocaleString()}`}
          sublabel={`${k.low_stock_items} low-stock SKUs · ${summary.unread_alerts} unread alerts`}
          icon={<Package className="w-5 h-5" />}
          accent={k.low_stock_items > 0 ? "rose" : "blue"}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <HorizontalBarChart title="OEE Component Breakdown" data={oeeChart} />
        <HorizontalBarChart title="Machine Fleet Status Distribution" data={machineChart} />
      </div>

      {/* Multi-Factory Performance & Bottlenecks */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card-surface p-5">
          <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
            <FactoryIcon className="w-4 h-4 text-blue-600" />
            Multi-Factory Performance Comparison
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {summary.factory_metrics.map((fm: any) => (
              <div key={fm.factory_id} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
                <div className="flex justify-between items-start mb-2">
                  <div>
                    <p className="text-xs font-semibold text-blue-600">{fm.code}</p>
                    <p className="font-semibold text-sm">{fm.name}</p>
                    <p className="text-xs text-slate-500">{fm.location}</p>
                  </div>
                  <span className="text-xs font-bold px-2 py-1 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700">
                    {fm.avg_utilization_pct}% Util
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs mt-3 pt-3 border-t border-slate-200 dark:border-slate-700">
                  <div>
                    <p className="text-slate-500">Machines</p>
                    <p className="font-semibold">{fm.machine_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Active Orders</p>
                    <p className="font-semibold">{fm.active_orders}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Completed</p>
                    <p className="font-semibold">{fm.units_completed}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            Active Bottlenecks ({bottlenecks?.bottleneck_count || 0})
          </h3>
          <div className="space-y-3">
            {(bottlenecks?.bottlenecks || []).slice(0, 4).map((b: any) => (
              <div key={b.machine_id} className="p-3 rounded-lg border border-amber-200 dark:border-amber-900/60 bg-amber-50/60 dark:bg-amber-950/20 text-xs">
                <div className="flex justify-between font-semibold mb-1">
                  <span>{b.machine_code} — {b.machine_name}</span>
                  <StatusBadge value={b.severity} />
                </div>
                <p className="text-slate-600 dark:text-slate-300">{b.recommendation}</p>
              </div>
            ))}
            {(bottlenecks?.bottlenecks || []).length === 0 && (
              <p className="text-xs text-slate-500">No capacity bottlenecks detected.</p>
            )}
          </div>
        </div>
      </div>

      {/* Recent Orders & Live Event Stream */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Recent Production Orders</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 uppercase">
                  <th className="py-2">Order #</th>
                  <th className="py-2">Product</th>
                  <th className="py-2">Progress</th>
                  <th className="py-2">Priority</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {summary.recent_orders.map((o: any) => (
                  <tr key={o.id}>
                    <td className="py-2.5 font-semibold">{o.order_number}</td>
                    <td className="py-2.5">{o.product_name}</td>
                    <td className="py-2.5">
                      {o.completed_quantity}/{o.target_quantity}
                    </td>
                    <td className="py-2.5"><StatusBadge value={o.priority} /></td>
                    <td className="py-2.5"><StatusBadge value={o.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Activity className="w-4 h-4 text-emerald-500" />
            Live WebSocket Telemetry
          </h3>
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {events.length === 0 ? (
              <p className="text-slate-500">Waiting for live shop-floor events...</p>
            ) : (
              events.map((ev, idx) => (
                <div key={idx} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                  <div className="flex justify-between font-semibold text-blue-600 dark:text-blue-400">
                    <span>{ev.event}</span>
                    <span className="text-[10px] text-slate-400">{ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : "now"}</span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300 mt-1 truncate">{JSON.stringify(ev.data)}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {healthMatrix.length > 0 && (
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-4">Multi-Factory Operational Readiness Matrix</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 uppercase">
                  <th className="py-2">Factory</th>
                  <th className="py-2">Machines</th>
                  <th className="py-2">Avg Health</th>
                  <th className="py-2">Running %</th>
                  <th className="py-2">Open Maint.</th>
                  <th className="py-2">Active Orders</th>
                  <th className="py-2">Readiness</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {healthMatrix.map((f) => (
                  <tr key={f.factory_id}>
                    <td className="py-2.5 font-semibold">{f.code} — {f.name}</td>
                    <td className="py-2.5">{f.machine_count}</td>
                    <td className="py-2.5">{f.avg_machine_health}%</td>
                    <td className="py-2.5">{f.running_pct}%</td>
                    <td className="py-2.5">{f.open_maintenance_tickets}</td>
                    <td className="py-2.5">{f.active_orders}</td>
                    <td className="py-2.5">
                      <span
                        className={`font-semibold ${
                          f.readiness_score >= 80
                            ? "text-emerald-600"
                            : f.readiness_score >= 60
                            ? "text-amber-600"
                            : "text-rose-600"
                        }`}
                      >
                        {f.readiness_score}%
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
