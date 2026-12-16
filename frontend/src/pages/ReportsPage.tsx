import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Download, FileSpreadsheet, FileText, Filter, X } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { ErrorBanner, HorizontalBarChart, LoadingState } from "../components/UI";
import type { Factory } from "../types";

const REPORT_TYPES = [
  { id: "production", label: "Production Orders" },
  { id: "machines", label: "Machine Performance" },
  { id: "inventory", label: "Inventory Valuation" },
  { id: "quality", label: "Quality Control" },
  { id: "workforce", label: "Workforce Productivity" },
  { id: "maintenance", label: "Equipment Maintenance" },
];

export const ReportsPage: React.FC = () => {
  const [reportType, setReportType] = useState("production");
  const [factoryId, setFactoryId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [factories, setFactories] = useState<Factory[]>([]);
  const [catalog, setCatalog] = useState<{ report_type: string; title: string; description?: string }[]>([]);
  const [preview, setPreview] = useState<{ title: string; headers: string[]; rows: any[][]; row_count: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    if (factoryId) params.set("factory_id", factoryId);
    if (startDate) params.set("start_date", `${startDate}T00:00:00Z`);
    if (endDate) params.set("end_date", `${endDate}T23:59:59Z`);
    const s = params.toString();
    return s ? `?${s}` : "";
  }, [factoryId, startDate, endDate]);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [facs, rep, cat] = await Promise.all([
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<any>(`/reports/${reportType}${queryString}`),
        apiRequest<{ reports: any[] }>("/reports").catch(() => ({ reports: [] })),
      ]);
      setFactories(facs);
      setPreview(rep);
      if (Array.isArray(cat?.reports) && cat.reports.length > 0) setCatalog(cat.reports);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [reportType, queryString]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const chartData = useMemo(() => {
    if (!preview || preview.rows.length === 0) return [];
    if (reportType === "production") {
      return preview.rows.slice(0, 6).map((r) => ({
        label: String(r[0]),
        value: Number(r[4]) || 0,
        max: Math.max(Number(r[3]) || 1, 1),
        suffix: ` / ${r[3]}`,
        color: "bg-blue-600",
      }));
    }
    if (reportType === "machines") {
      return preview.rows.slice(0, 6).map((r) => ({
        label: `${r[0]} — ${r[1]}`,
        value: parseFloat(String(r[5])) || 0,
        max: 100,
        suffix: "% health",
        color: "bg-emerald-600",
      }));
    }
    if (reportType === "inventory") {
      return preview.rows.slice(0, 6).map((r) => ({
        label: `${r[1]} (${r[0]})`,
        value: Math.round(parseFloat(String(r[5]).replace("$", "")) || 0),
        suffix: " USD",
        color: "bg-indigo-600",
      }));
    }
    if (reportType === "quality") {
      return preview.rows.slice(0, 6).map((r) => ({
        label: String(r[0]),
        value: parseFloat(String(r[6])) || 0,
        max: 100,
        suffix: "%",
        color: "bg-emerald-600",
      }));
    }
    if (reportType === "workforce") {
      return preview.rows.slice(0, 6).map((r) => ({
        label: String(r[1]),
        value: parseFloat(String(r[5])) || 0,
        max: 100,
        suffix: "%",
        color: "bg-sky-600",
      }));
    }
    return preview.rows.slice(0, 6).map((r) => ({
      label: String(r[5]),
      value: Math.round(parseFloat(String(r[7]).replace("$", "")) || 0),
      suffix: " USD",
      color: "bg-amber-600",
    }));
  }, [preview, reportType]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Enterprise Reports & Analytics</h1>
          <p className="text-sm text-slate-500">Interactive date/plant filtering, visualizations, and downloadable CSV / PDF reports</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadFile(`/reports/${reportType}/export/csv${queryString}`, `factorymind_${reportType}_report.csv`)}
            className="btn-secondary"
          >
            <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Download CSV
          </button>
          <button
            onClick={() => downloadFile(`/reports/${reportType}/export/pdf${queryString}`, `factorymind_${reportType}_report.pdf`)}
            className="btn-primary"
          >
            <FileText className="w-4 h-4" /> Download PDF
          </button>
        </div>
      </div>

      {/* Controls */}
      <div className="card-surface p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-2">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.id}
              onClick={() => setReportType(rt.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                reportType === rt.id
                  ? "bg-blue-600 text-white"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200"
              }`}
            >
              {rt.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Filter className="w-4 h-4 text-slate-400" />
          <input
            type="date"
            aria-label="Start date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="input-field w-36 text-xs"
          />
          <input
            type="date"
            aria-label="End date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="input-field w-36 text-xs"
          />
          <select value={factoryId} onChange={(e) => setFactoryId(e.target.value)} className="input-field w-44 text-xs" aria-label="Filter by factory">
            <option value="">All Factories</option>
            {factories.map((f) => (
              <option key={f.id} value={f.id}>{f.name}</option>
            ))}
          </select>
          {(startDate || endDate || factoryId) && (
            <button
              onClick={() => {
                setStartDate("");
                setEndDate("");
                setFactoryId("");
              }}
              className="btn-secondary text-xs"
              title="Clear filters"
            >
              <X className="w-3.5 h-3.5" /> Reset
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorBanner message={error} onRetry={loadReport} />
      ) : (
        preview && (
          <>
            {chartData.length > 0 && (
              <HorizontalBarChart title={`${preview.title} — Visual Breakdown`} data={chartData} />
            )}
            <div className="card-surface overflow-hidden">
              <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                <div>
                  <h2 className="font-semibold text-sm">{preview.title}</h2>
                  {catalog.find((c) => c.report_type === reportType)?.description && (
                    <p className="text-[11px] text-slate-400">{catalog.find((c) => c.report_type === reportType)?.description}</p>
                  )}
                </div>
                <span className="text-xs text-slate-500 flex items-center gap-1">
                  <Download className="w-3.5 h-3.5" /> {preview.row_count} rows · {catalog.length || REPORT_TYPES.length} templates
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-slate-500 uppercase">
                      {preview.headers.map((h) => (
                        <th key={h} className="px-4 py-3 font-semibold whitespace-nowrap">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {preview.rows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} className="px-4 py-2.5 whitespace-nowrap">{String(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )
      )}
    </div>
  );
};
