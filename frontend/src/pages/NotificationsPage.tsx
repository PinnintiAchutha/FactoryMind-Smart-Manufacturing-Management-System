import React, { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, RefreshCw } from "lucide-react";
import { apiRequest } from "../api/client";
import { EmptyState, ErrorBanner, KpiCard, LoadingState, StatusBadge } from "../components/UI";
import type { NotificationItem } from "../types";

export const NotificationsPage: React.FC = () => {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [prefs, setPrefs] = useState<any>(null);
  const [summary, setSummary] = useState<{ total: number; unread: number; by_category: Record<string, number>; by_severity: Record<string, number> } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [n, p, s] = await Promise.all([
        apiRequest<NotificationItem[]>("/notifications"),
        apiRequest<any>("/notifications/preferences"),
        apiRequest<{ total: number; unread: number; by_category: Record<string, number>; by_severity: Record<string, number> }>("/notifications/summary").catch(() => null),
      ]);
      setItems(n);
      setPrefs(p);
      setSummary(s);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const scanAlerts = async () => {
    await apiRequest("/notifications/evaluate", { method: "POST" });
    loadAll();
  };

  const markAllRead = async () => {
    await apiRequest("/notifications/mark-all-read", { method: "POST" });
    loadAll();
  };

  const markRead = async (id: number) => {
    await apiRequest(`/notifications/${id}/read`, { method: "PATCH" });
    loadAll();
  };

  const togglePref = async (key: string) => {
    if (!prefs) return;
    const updated = await apiRequest<any>("/notifications/preferences", {
      method: "PUT",
      body: JSON.stringify({ [key]: !prefs[key] }),
    });
    setPrefs(updated);
  };

  if (loading && !prefs) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Bell className="w-6 h-6 text-blue-600" />
            Notification & Alert Center
          </h1>
          <p className="text-sm text-slate-500">Low-stock, equipment risk, production delay, and quality failure alerts</p>
        </div>
        <div className="flex gap-2">
          <button onClick={scanAlerts} className="btn-secondary">
            <RefreshCw className="w-4 h-4" /> Scan Plant Rules
          </button>
          <button onClick={markAllRead} className="btn-primary">
            <CheckCheck className="w-4 h-4" /> Mark All Read
          </button>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Total Alerts" value={summary.total} accent="blue" />
          <KpiCard label="Unread" value={summary.unread} accent={summary.unread > 0 ? "amber" : "emerald"} />
          <KpiCard label="Critical" value={summary.by_severity?.critical || 0} accent={(summary.by_severity?.critical || 0) > 0 ? "rose" : "emerald"} />
          <KpiCard label="Categories" value={Object.keys(summary.by_category || {}).length} accent="blue" />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-3">
          {items.length === 0 ? (
            <div className="card-surface p-6">
              <EmptyState title="No notifications" subtitle="All plant systems are clear." />
            </div>
          ) : (
            items.map((n) => (
              <div
                key={n.id}
                className={`card-surface p-4 flex items-start justify-between gap-4 ${
                  !n.is_read ? "border-l-4 border-l-blue-600" : "opacity-75"
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <StatusBadge value={n.severity} />
                    <span className="text-xs font-medium uppercase text-slate-400">{n.category.replace(/_/g, " ")}</span>
                  </div>
                  <p className="font-semibold text-sm">{n.title}</p>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{n.message}</p>
                  <p className="text-[11px] text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
                </div>
                {!n.is_read && (
                  <button onClick={() => markRead(n.id)} className="btn-secondary text-xs shrink-0">
                    Mark Read
                  </button>
                )}
              </div>
            ))
          )}
        </div>

        {prefs && (
          <div className="card-surface p-5 h-fit">
            <h3 className="text-sm font-semibold mb-4">User Alert Preferences</h3>
            <div className="space-y-3 text-xs">
              {[
                ["low_inventory_enabled", "Low Inventory Alerts"],
                ["maintenance_enabled", "Predictive Maintenance Alerts"],
                ["production_delay_enabled", "Production Delay Alerts"],
                ["quality_failure_enabled", "Quality Failure Alerts"],
                ["order_deadline_enabled", "Order Deadline Alerts"],
                ["realtime_ws_enabled", "WebSocket Real-Time Stream"],
              ].map(([key, label]) => (
                <label key={key} className="flex items-center justify-between cursor-pointer">
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    checked={Boolean(prefs[key])}
                    onChange={() => togglePref(key)}
                    className="w-4 h-4 accent-blue-600"
                  />
                </label>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
