import React, { useCallback, useEffect, useState } from "react";
import { Plus, ShoppingCart } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Customer, CustomerOrder, Product } from "../types";

export const CustomersPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("customers:write");

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [tierMetrics, setTierMetrics] = useState<{ tier: string; customer_count: number; order_count: number; revenue_usd: number }[]>([]);
  const [slaRisk, setSlaRisk] = useState<{ overdue_order_count: number; at_risk_48h_count: number; credit_alert_count: number; credit_alerts: any[] } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showOrderModal, setShowOrderModal] = useState(false);
  const [showCustModal, setShowCustModal] = useState(false);

  const [custForm, setCustForm] = useState({
    customer_code: "",
    name: "",
    industry: "Automotive",
    contact_name: "",
    email: "",
    phone: "+1-555-0199",
    address: "Industrial Corridor",
    tier: "gold",
  });

  const [orderForm, setOrderForm] = useState({
    customer_id: 1,
    product_id: 1,
    quantity: 100,
    priority: "high",
    delivery_due_date: new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 16),
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [c, o, p, s, t, sla] = await Promise.all([
        apiRequest<Customer[]>("/customers"),
        apiRequest<CustomerOrder[]>("/customers/orders"),
        apiRequest<Product[]>("/production/products"),
        apiRequest<any>("/customers/reports/summary"),
        apiRequest<{ items: { tier: string; customer_count: number; order_count: number; revenue_usd: number }[] }>("/customers/reports/by-tier").catch(() => ({ items: [] })),
        apiRequest<any>("/customers/reports/sla-risk").catch(() => null),
      ]);
      setCustomers(c);
      setOrders(o);
      setProducts(p);
      setSummary(s);
      setTierMetrics(t.items || []);
      if (sla && typeof sla.overdue_order_count === "number") setSlaRisk(sla);
      if (c.length) setOrderForm((f) => ({ ...f, customer_id: c[0].id }));
      if (p.length) setOrderForm((f) => ({ ...f, product_id: p[0].id }));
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
    await apiRequest("/customers/orders", {
      method: "POST",
      body: JSON.stringify({
        customer_id: orderForm.customer_id,
        priority: orderForm.priority,
        delivery_due_date: new Date(orderForm.delivery_due_date).toISOString(),
        items: [{ product_id: orderForm.product_id, quantity: orderForm.quantity }],
      }),
    });
    setShowOrderModal(false);
    loadAll();
  };

  const createCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/customers", { method: "POST", body: JSON.stringify(custForm) });
    setShowCustModal(false);
    setCustForm({ ...custForm, customer_code: "", name: "", contact_name: "", email: "" });
    loadAll();
  };

  const deliverOrder = async (id: number) => {
    await apiRequest(`/customers/orders/${id}`, { method: "PATCH", body: JSON.stringify({ status: "delivered" }) });
    loadAll();
  };

  if (loading && !summary) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Customer & Order Management</h1>
          <p className="text-sm text-slate-500">Enterprise accounts, delivery prioritization, and fulfillment tracking</p>
        </div>
        {canWrite && (
          <div className="flex gap-2">
            <button onClick={() => setShowCustModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Register Customer
            </button>
            <button onClick={() => setShowOrderModal(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> New Customer Order
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <KpiCard label="Total Customers" value={summary?.total_customers || 0} icon={<ShoppingCart className="w-5 h-5" />} accent="blue" />
        <KpiCard label="Total Sales Orders" value={summary?.total_orders || 0} accent="blue" />
        <KpiCard label="Order Book Value" value={`$${(summary?.total_revenue_usd || 0).toLocaleString()}`} accent="emerald" />
        <KpiCard label="On-Time Delivery" value={`${summary?.on_time_delivery_pct || 100}%`} accent="emerald" />
      </div>

      {tierMetrics.length > 0 && (
        <HorizontalBarChart
          title="Revenue by Customer Tier ($ USD)"
          data={tierMetrics.map((t) => ({
            label: `${t.tier} (${t.customer_count} acct, ${t.order_count} ord)`,
            value: Math.round(t.revenue_usd),
            max: Math.max(...tierMetrics.map((x) => Math.round(x.revenue_usd)), 1),
            suffix: " USD",
            color: t.tier === "enterprise" ? "bg-indigo-600" : t.tier === "strategic" ? "bg-emerald-600" : "bg-blue-600",
          }))}
        />
      )}

      {slaRisk && (
        <div className="card-surface p-5 space-y-3">
          <h3 className="text-sm font-semibold">Order SLA & Customer Credit Risk Monitor</h3>
          <div className="flex flex-wrap gap-3 text-xs">
            <span className="px-2.5 py-1 rounded bg-rose-50 text-rose-700">
              Overdue Orders: <strong>{slaRisk.overdue_order_count}</strong>
            </span>
            <span className="px-2.5 py-1 rounded bg-amber-50 text-amber-700">
              Due in 48h: <strong>{slaRisk.at_risk_48h_count}</strong>
            </span>
            <span className="px-2.5 py-1 rounded bg-indigo-50 text-indigo-700">
              Credit Alerts: <strong>{slaRisk.credit_alert_count}</strong>
            </span>
          </div>
          {slaRisk.credit_alerts?.length > 0 && (
            <div className="space-y-1.5 text-xs">
              {slaRisk.credit_alerts.map((ca) => (
                <div key={ca.customer_id} className="flex justify-between p-2 rounded bg-slate-50 dark:bg-slate-800/40">
                  <span className="font-medium">{ca.customer_name}</span>
                  <span>
                    ${ca.open_exposure_usd.toLocaleString()} / ${ca.credit_limit_usd.toLocaleString()} ({ca.utilization_pct}%)
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <DataTable
        data={orders}
        searchPlaceholder="Search customer order #..."
        searchFilter={(o, q) => o.order_number.toLowerCase().includes(q)}
        columns={[
          { key: "n", header: "Order #", render: (o) => <span className="font-semibold">{o.order_number}</span> },
          { key: "c", header: "Customer ID", render: (o) => `#${o.customer_id}` },
          { key: "amt", header: "Amount", render: (o) => `$${o.total_amount.toLocaleString()}` },
          { key: "pr", header: "Priority", render: (o) => <StatusBadge value={o.priority} /> },
          { key: "st", header: "Status", render: (o) => <StatusBadge value={o.status} /> },
          { key: "due", header: "Delivery Due", render: (o) => new Date(o.delivery_due_date).toLocaleDateString() },
          {
            key: "act",
            header: "Action",
            render: (o) =>
              canWrite && o.status !== "delivered" ? (
                <button onClick={() => deliverOrder(o.id)} className="px-2.5 py-1 text-xs rounded bg-emerald-50 text-emerald-700">
                  Mark Delivered
                </button>
              ) : (
                "—"
              ),
          },
        ]}
      />

      <div>
        <h2 className="text-lg font-semibold mb-3">Registered Enterprise Customers</h2>
        <DataTable
          data={customers}
          pageSize={6}
          searchPlaceholder="Search customer name or code..."
          searchFilter={(c, q) => c.name.toLowerCase().includes(q) || c.customer_code.toLowerCase().includes(q)}
          columns={[
            { key: "code", header: "Code", render: (c) => <span className="font-semibold">{c.customer_code}</span> },
            { key: "name", header: "Customer Name", render: (c) => c.name },
            { key: "ind", header: "Industry", render: (c) => c.industry },
            { key: "ct", header: "Contact", render: (c) => `${c.contact_name} (${c.email})` },
            { key: "tier", header: "Tier", render: (c) => <StatusBadge value={c.tier} /> },
          ]}
        />
      </div>

      <Modal open={showCustModal} title="Register Enterprise Customer" onClose={() => setShowCustModal(false)}>
        <form onSubmit={createCustomer} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Customer Code</label>
              <input required className="input-field" value={custForm.customer_code} onChange={(e) => setCustForm({ ...custForm, customer_code: e.target.value })} placeholder="CUST-09" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Tier</label>
              <select className="input-field" value={custForm.tier} onChange={(e) => setCustForm({ ...custForm, tier: e.target.value })}>
                <option value="standard">Standard</option>
                <option value="gold">Gold</option>
                <option value="strategic">Strategic</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Company Name</label>
            <input required className="input-field" value={custForm.name} onChange={(e) => setCustForm({ ...custForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Contact Name</label>
              <input required className="input-field" value={custForm.contact_name} onChange={(e) => setCustForm({ ...custForm, contact_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Email</label>
              <input required type="email" className="input-field" value={custForm.email} onChange={(e) => setCustForm({ ...custForm, email: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Customer</button>
        </form>
      </Modal>

      <Modal open={showOrderModal} title="Create Customer Fulfillment Order" onClose={() => setShowOrderModal(false)}>
        <form onSubmit={createOrder} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Customer</label>
            <select className="input-field" value={orderForm.customer_id} onChange={(e) => setOrderForm({ ...orderForm, customer_id: Number(e.target.value) })}>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Product</label>
              <select className="input-field" value={orderForm.product_id} onChange={(e) => setOrderForm({ ...orderForm, product_id: Number(e.target.value) })}>
                {products.map((p) => <option key={p.id} value={p.id}>{p.name} (${p.unit_price})</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Quantity</label>
              <input type="number" min={1} className="input-field" value={orderForm.quantity} onChange={(e) => setOrderForm({ ...orderForm, quantity: Number(e.target.value) })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Priority</label>
              <select className="input-field" value={orderForm.priority} onChange={(e) => setOrderForm({ ...orderForm, priority: e.target.value })}>
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Delivery Due</label>
              <input type="datetime-local" className="input-field" value={orderForm.delivery_due_date} onChange={(e) => setOrderForm({ ...orderForm, delivery_due_date: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Place Order</button>
        </form>
      </Modal>
    </div>
  );
};
