import React, { useCallback, useEffect, useState } from "react";
import { DollarSign, Plus, TrendingUp } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Factory } from "../types";

export const FinancePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canRecordCost = hasPermission("production:write");
  const canAdminBudget = hasPermission("admin:write");

  const [factories, setFactories] = useState<Factory[]>([]);
  const [factoryId, setFactoryId] = useState("");
  const [summary, setSummary] = useState<any>(null);
  const [profitability, setProfitability] = useState<any[]>([]);
  const [costCenters, setCostCenters] = useState<any[]>([]);
  const [entries, setEntries] = useState<any[]>([]);
  const [aging, setAging] = useState<{ open_invoice_count: number; total_receivable_usd: number; buckets: Record<string, number> } | null>(null);
  const [invoices, setInvoices] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showEntryModal, setShowEntryModal] = useState(false);
  const [showCenterModal, setShowCenterModal] = useState(false);

  const [entryForm, setEntryForm] = useState({
    cost_center_id: 1,
    category: "energy",
    amount_usd: 1200,
    description: "",
    reference_code: "",
  });

  const [centerForm, setCenterForm] = useState({
    code: "",
    name: "",
    factory_id: 1,
    monthly_budget_usd: 45000,
    manager_name: "Plant Controller",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = factoryId ? `?factory_id=${factoryId}` : "";
      const [facs, sum, prof, ccs, ents, ag, invs] = await Promise.all([
        apiRequest<Factory[]>("/organizations/factories"),
        apiRequest<any>(`/finance/summary${qs}`),
        apiRequest<{ items: any[] }>(`/finance/profitability${qs}`),
        apiRequest<any[]>(`/finance/cost-centers${qs}`),
        apiRequest<any[]>("/finance/entries?limit=50"),
        apiRequest<any>("/finance/aging").catch(() => null),
        apiRequest<any[]>("/finance/invoices").catch(() => []),
      ]);
      setFactories(facs);
      setSummary(sum);
      setProfitability(prof.items);
      setCostCenters(ccs);
      setEntries(ents);
      setAging(ag);
      setInvoices(invs || []);
      if (ccs.length) setEntryForm((f) => ({ ...f, cost_center_id: ccs[0].id }));
      if (facs.length) setCenterForm((f) => ({ ...f, factory_id: facs[0].id }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [factoryId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const submitEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/finance/entries", { method: "POST", body: JSON.stringify(entryForm) });
    setShowEntryModal(false);
    setEntryForm({ ...entryForm, description: "", reference_code: "" });
    loadAll();
  };

  const submitCenter = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/finance/cost-centers", { method: "POST", body: JSON.stringify(centerForm) });
    setShowCenterModal(false);
    setCenterForm({ ...centerForm, code: "", name: "" });
    loadAll();
  };

  const settleInvoiceBalance = async (inv: any) => {
    const balance = Math.max(0.01, Number((inv.amount_usd - inv.paid_amount_usd).toFixed(2)));
    await apiRequest(`/finance/invoices/${inv.id}/pay`, {
      method: "POST",
      body: JSON.stringify({ payment_usd: balance }),
    });
    loadAll();
  };

  if (loading && !summary) return <LoadingState label="Loading manufacturing cost accounting..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;
  if (!summary) return null;

  const costBreakdown = [
    { label: "Procurement Spend", value: Math.round(summary.procurement_spend_usd), max: Math.max(Math.round(summary.total_operating_cost_usd), 1), suffix: " USD", color: "bg-blue-600" },
    { label: "Workforce Labor", value: Math.round(summary.labor_cost_usd), max: Math.max(Math.round(summary.total_operating_cost_usd), 1), suffix: " USD", color: "bg-indigo-600" },
    { label: "Direct Ledger (Energy/OH)", value: Math.round(summary.ledger_cost_usd), max: Math.max(Math.round(summary.total_operating_cost_usd), 1), suffix: " USD", color: "bg-sky-600" },
    { label: "Maintenance Spend", value: Math.round(summary.maintenance_spend_usd), max: Math.max(Math.round(summary.total_operating_cost_usd), 1), suffix: " USD", color: "bg-amber-500" },
    { label: "Scrap Loss", value: Math.round(summary.scrap_loss_usd), max: Math.max(Math.round(summary.total_operating_cost_usd), 1), suffix: " USD", color: "bg-rose-600" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <DollarSign className="w-6 h-6 text-emerald-600" />
            Financial Management & Cost Accounting
          </h1>
          <p className="text-sm text-slate-500">
            Cost centers, manufacturing overhead ledger, budget variance, and order profitability
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={factoryId} onChange={(e) => setFactoryId(e.target.value)} className="input-field w-44 text-xs" aria-label="Filter by factory">
            <option value="">All Factories</option>
            {factories.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select>
          {canAdminBudget && (
            <button onClick={() => setShowCenterModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> New Cost Center
            </button>
          )}
          {canRecordCost && (
            <button onClick={() => setShowEntryModal(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Record Cost Entry
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard label="Recognized Revenue" value={`$${summary.recognized_revenue_usd.toLocaleString()}`} icon={<TrendingUp className="w-5 h-5" />} accent="emerald" />
        <KpiCard label="Total Operating Cost" value={`$${summary.total_operating_cost_usd.toLocaleString()}`} sublabel={`Scrap loss: $${summary.scrap_loss_usd.toLocaleString()}`} accent="amber" />
        <KpiCard label="Gross Profit" value={`$${summary.gross_profit_usd.toLocaleString()}`} sublabel={`Margin: ${summary.gross_margin_pct}%`} accent={summary.gross_profit_usd >= 0 ? "emerald" : "rose"} />
        <KpiCard label="Cost Centers" value={costCenters.length} sublabel={`${summary.budget_variance.length} tracked budgets`} accent="blue" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <HorizontalBarChart title="Operating Cost Structure ($ USD)" data={costBreakdown} />
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold mb-3">Budget Variance Monitor</h3>
          <div className="space-y-2.5 text-xs">
            {summary.budget_variance.map((bv: any) => (
              <div key={bv.budget_id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 flex items-center justify-between gap-2">
                <div>
                  <p className="font-semibold">{bv.cost_center} · <span className="capitalize">{bv.category}</span></p>
                  <p className="text-slate-500">
                    Period {bv.fiscal_period} · Budget ${bv.allocated_usd.toLocaleString()} vs Actual ${bv.actual_usd.toLocaleString()}
                  </p>
                </div>
                <div className="text-right">
                  <StatusBadge value={bv.status === "on_track" ? "active" : "critical"} />
                  <p className="font-mono mt-1">{bv.variance_usd >= 0 ? `+$${bv.variance_usd}` : `-$${Math.abs(bv.variance_usd)}`}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div>
        <h2 className="text-lg font-semibold mb-3">Production Order Profitability Analysis</h2>
        <DataTable
          data={profitability}
          pageSize={6}
          columns={[
            { key: "o", header: "Order #", render: (p) => <span className="font-semibold">{p.order_number}</span> },
            { key: "pr", header: "Product", render: (p) => p.product_name },
            { key: "un", header: "Units (Scrap)", render: (p) => `${p.units} (${p.scrap_units})` },
            { key: "rv", header: "Est. Revenue", render: (p) => `$${p.estimated_revenue_usd.toLocaleString()}` },
            { key: "ct", header: "Total Cost", render: (p) => `$${p.total_cost_usd.toLocaleString()}` },
            { key: "pf", header: "Profit", render: (p) => <span className={p.estimated_profit_usd >= 0 ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>${p.estimated_profit_usd.toLocaleString()}</span> },
            { key: "mg", header: "Margin", render: (p) => `${p.margin_pct}%` },
          ]}
        />
      </div>

      <div>
        <h2 className="text-lg font-semibold mb-3">Manufacturing Cost Ledger</h2>
        <DataTable
          data={entries}
          pageSize={6}
          columns={[
            { key: "c", header: "Category", render: (e) => <StatusBadge value={e.category} /> },
            { key: "d", header: "Description", render: (e) => e.description },
            { key: "a", header: "Amount", render: (e) => `$${e.amount_usd.toLocaleString()}` },
            { key: "r", header: "Ref #", render: (e) => e.reference_code || "-" },
            { key: "by", header: "Recorded By", render: (e) => e.recorded_by },
          ]}
        />
      </div>

      {(aging?.buckets || invoices.length > 0) && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">Accounts Receivable Aging & Customer Invoices</h2>
            {aging?.buckets && (
              <div className="flex flex-wrap gap-3 text-xs">
                <span className="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800">
                  Total Open AR: <strong>${(aging.total_receivable_usd || 0).toLocaleString()}</strong>
                </span>
                <span className="px-2.5 py-1 rounded bg-emerald-50 text-emerald-700">
                  Current: ${(aging.buckets?.current || 0).toLocaleString()}
                </span>
                <span className="px-2.5 py-1 rounded bg-amber-50 text-amber-700">
                  31-60d: ${(aging.buckets?.["31_60_days"] || 0).toLocaleString()}
                </span>
                <span className="px-2.5 py-1 rounded bg-rose-50 text-rose-700">
                  &gt;60d: ${(aging.buckets?.over_60_days || 0).toLocaleString()}
                </span>
              </div>
            )}
          </div>
          <DataTable
            data={invoices}
            pageSize={5}
            columns={[
              { key: "inv", header: "Invoice #", render: (i) => <span className="font-semibold">{i.invoice_number}</span> },
              { key: "amt", header: "Billed", render: (i) => `$${i.amount_usd.toLocaleString()}` },
              { key: "pd", header: "Paid", render: (i) => `$${i.paid_amount_usd.toLocaleString()}` },
              { key: "due", header: "Due Date", render: (i) => new Date(i.due_date).toLocaleDateString() },
              { key: "st", header: "Status", render: (i) => <StatusBadge value={i.status} /> },
              {
                key: "act",
                header: "Action",
                render: (i) =>
                  canAdminBudget && i.status !== "paid" ? (
                    <button onClick={() => settleInvoiceBalance(i)} className="px-2.5 py-1 text-xs rounded bg-emerald-50 text-emerald-700">
                      Settle Balance
                    </button>
                  ) : (
                    "—"
                  ),
              },
            ]}
          />
        </div>
      )}

      <Modal open={showEntryModal} title="Record Manufacturing Cost Entry" onClose={() => setShowEntryModal(false)}>
        <form onSubmit={submitEntry} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Cost Center</label>
              <select className="input-field" value={entryForm.cost_center_id} onChange={(e) => setEntryForm({ ...entryForm, cost_center_id: Number(e.target.value) })}>
                {costCenters.map((c) => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <select className="input-field" value={entryForm.category} onChange={(e) => setEntryForm({ ...entryForm, category: e.target.value })}>
                <option value="material">Material</option>
                <option value="labor">Labor</option>
                <option value="energy">Energy</option>
                <option value="maintenance">Maintenance</option>
                <option value="overhead">Overhead</option>
                <option value="scrap">Scrap</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Amount ($ USD)</label>
              <input type="number" step="0.01" min={1} required className="input-field" value={entryForm.amount_usd} onChange={(e) => setEntryForm({ ...entryForm, amount_usd: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Reference Code</label>
              <input className="input-field" value={entryForm.reference_code} onChange={(e) => setEntryForm({ ...entryForm, reference_code: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Description</label>
            <input required className="input-field" value={entryForm.description} onChange={(e) => setEntryForm({ ...entryForm, description: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Post Cost Entry</button>
        </form>
      </Modal>

      <Modal open={showCenterModal} title="Create Plant Cost Center" onClose={() => setShowCenterModal(false)}>
        <form onSubmit={submitCenter} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Code</label>
              <input required className="input-field" value={centerForm.code} onChange={(e) => setCenterForm({ ...centerForm, code: e.target.value })} placeholder="CC-QMS-03" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Monthly Budget ($)</label>
              <input type="number" min={100} required className="input-field" value={centerForm.monthly_budget_usd} onChange={(e) => setCenterForm({ ...centerForm, monthly_budget_usd: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Cost Center Name</label>
            <input required className="input-field" value={centerForm.name} onChange={(e) => setCenterForm({ ...centerForm, name: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Factory</label>
            <select className="input-field" value={centerForm.factory_id} onChange={(e) => setCenterForm({ ...centerForm, factory_id: Number(e.target.value) })}>
              {factories.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select>
          </div>
          <button type="submit" className="btn-primary w-full">Create Cost Center</button>
        </form>
      </Modal>
    </div>
  );
};
