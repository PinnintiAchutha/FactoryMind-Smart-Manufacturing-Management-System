import React, { useCallback, useEffect, useState } from "react";
import { Database, Download, Plus, RotateCcw, ShieldCheck } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { DataTable, ErrorBanner, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Factory, PaginatedResponse, User } from "../types";

export const AdminPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canAdminRead = hasPermission("admin:read");
  const canAdminWrite = hasPermission("admin:write");

  const canOrgWrite = hasPermission("organizations:write");

  const [factories, setFactories] = useState<Factory[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [configs, setConfigs] = useState<any[]>([]);
  const [backups, setBackups] = useState<any[]>([]);
  const [dbStats, setDbStats] = useState<any>(null);
  const [auditSummary, setAuditSummary] = useState<any>(null);
  const [configDrafts, setConfigDrafts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showUserModal, setShowUserModal] = useState(false);
  const [showFactoryModal, setShowFactoryModal] = useState(false);

  const [factoryForm, setFactoryForm] = useState({
    code: "",
    name: "",
    location: "",
    country: "India",
    timezone: "Asia/Kolkata",
    daily_capacity_units: 4500,
  });

  const [userForm, setUserForm] = useState({
    username: "",
    email: "",
    full_name: "",
    password: "FactoryMind@2026",
    role_id: 2,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const facs = await apiRequest<Factory[]>("/organizations/factories");
      setFactories(facs);

      if (canAdminRead) {
        const [uRes, rRes, aRes, cRes, bRes, dbRes, asRes] = await Promise.all([
          apiRequest<PaginatedResponse<User>>("/admin/users?page_size=50"),
          apiRequest<any[]>("/admin/roles"),
          apiRequest<PaginatedResponse<any>>("/admin/audit-logs?page_size=25"),
          apiRequest<any[]>("/admin/configs"),
          apiRequest<{ items: any[] }>("/admin/backups"),
          apiRequest<any>("/admin/database/stats"),
          apiRequest<any>("/admin/audit-logs/summary"),
        ]);
        setUsers(uRes.items);
        setRoles(rRes);
        setAuditLogs(aRes.items);
        setConfigs(cRes);
        setConfigDrafts(Object.fromEntries(cRes.map((c) => [c.key, c.value])));
        setBackups(bRes.items);
        setDbStats(dbRes);
        setAuditSummary(asRes);
        if (rRes.length) setUserForm((f) => ({ ...f, role_id: rRes[rRes.length - 1].id }));
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [canAdminRead]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/admin/users", { method: "POST", body: JSON.stringify(userForm) });
    setShowUserModal(false);
    loadAll();
  };

  const triggerBackup = async () => {
    await apiRequest("/admin/backups?label=ui", { method: "POST" });
    loadAll();
  };

  const restoreBackup = async (filename: string) => {
    await apiRequest(`/admin/backups/${encodeURIComponent(filename)}/restore`, { method: "POST" });
    loadAll();
  };

  const createFactory = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/organizations/factories", { method: "POST", body: JSON.stringify(factoryForm) });
    setShowFactoryModal(false);
    setFactoryForm({ ...factoryForm, code: "", name: "", location: "" });
    loadAll();
  };

  const saveConfig = async (key: string) => {
    await apiRequest(`/admin/configs/${encodeURIComponent(key)}`, {
      method: "PUT",
      body: JSON.stringify({ value: configDrafts[key] }),
    });
    loadAll();
  };

  const toggleUserActive = async (u: User) => {
    await apiRequest(`/admin/users/${u.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !u.is_active }),
    });
    loadAll();
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-blue-600" />
            Administration, RBAC & Governance
          </h1>
          <p className="text-sm text-slate-500">Multi-factory registry, user access control, audit logs, and database backups</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canOrgWrite && (
            <button onClick={() => setShowFactoryModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Register Plant
            </button>
          )}
          {canAdminWrite && (
            <>
              <button onClick={triggerBackup} className="btn-secondary">
                <Database className="w-4 h-4" /> Create DB Backup
              </button>
              <button onClick={() => setShowUserModal(true)} className="btn-primary">
                <Plus className="w-4 h-4" /> Create User
              </button>
            </>
          )}
        </div>
      </div>

      {/* System Governance KPIs */}
      {canAdminRead && dbStats && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <KpiCard label="Registered Plants" value={factories.length} accent="blue" />
          <KpiCard label="ORM Tables" value={dbStats.table_count} sublabel={`Engine: ${dbStats.dialect}`} accent="emerald" />
          <KpiCard label="Total DB Rows" value={dbStats.total_rows.toLocaleString()} accent="blue" />
          <KpiCard label="Audit Events" value={auditSummary?.total_events || auditLogs.length} accent="amber" />
        </div>
      )}

      {/* Multi-factory table */}
      <div>
        <h2 className="text-lg font-semibold mb-3">Registered Manufacturing Plants</h2>
        <DataTable
          data={factories}
          pageSize={5}
          columns={[
            { key: "c", header: "Code", render: (f) => <span className="font-semibold">{f.code}</span> },
            { key: "n", header: "Factory Name", render: (f) => f.name },
            { key: "l", header: "Location", render: (f) => `${f.location}, ${f.country}` },
            { key: "cap", header: "Daily Capacity", render: (f) => `${f.daily_capacity_units.toLocaleString()} units` },
            { key: "st", header: "Status", render: (f) => <StatusBadge value={f.is_active ? "active" : "idle"} /> },
          ]}
        />
      </div>

      {!canAdminRead ? (
        <div className="card-surface p-6 text-sm text-slate-500">
          Your current role does not include <code>admin:read</code> permission for user, audit log, and backup management.
        </div>
      ) : (
        <>
          <div>
            <h2 className="text-lg font-semibold mb-3">Users & Role Assignments</h2>
            <DataTable
              data={users}
              pageSize={8}
              columns={[
                { key: "u", header: "Username", render: (u) => <span className="font-semibold">{u.username}</span> },
                { key: "n", header: "Full Name", render: (u) => u.full_name },
                { key: "e", header: "Email", render: (u) => u.email },
                { key: "r", header: "Role", render: (u) => u.role_display_name || u.role_name },
                { key: "s", header: "Active", render: (u) => <StatusBadge value={u.is_active ? "active" : "down"} /> },
                {
                  key: "act",
                  header: "Toggle",
                  render: (u) =>
                    canAdminWrite ? (
                      <button
                        onClick={() => toggleUserActive(u)}
                        className="px-2 py-1 text-xs rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200"
                      >
                        {u.is_active ? "Disable" : "Enable"}
                      </button>
                    ) : (
                      "—"
                    ),
                },
              ]}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5">
              <h3 className="text-sm font-semibold mb-3">System Configuration</h3>
              <div className="space-y-2 text-xs">
                {configs.map((c) => (
                  <div key={c.key} className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                    <div>
                      <p className="font-semibold">{c.key}</p>
                      <p className="text-slate-500">{c.description}</p>
                    </div>
                    {canAdminWrite && c.is_editable ? (
                      <div className="flex items-center gap-1.5">
                        <input
                          className="input-field w-24 py-1 text-xs font-mono"
                          value={configDrafts[c.key] ?? c.value}
                          onChange={(e) => setConfigDrafts({ ...configDrafts, [c.key]: e.target.value })}
                        />
                        <button onClick={() => saveConfig(c.key)} className="px-2 py-1 text-xs rounded bg-blue-600 text-white">
                          Save
                        </button>
                      </div>
                    ) : (
                      <span className="px-2.5 py-1 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-mono">
                        {c.value}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="card-surface p-5">
              <h3 className="text-sm font-semibold mb-3">Database Backup Snapshots</h3>
              <div className="space-y-2 text-xs">
                {backups.length === 0 ? (
                  <p className="text-slate-500">No backups created yet.</p>
                ) : (
                  backups.map((b) => (
                    <div key={b.filename} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                      <div>
                        <p className="font-mono font-semibold">{b.filename}</p>
                        <p className="text-slate-500">{(b.size_bytes / 1024).toFixed(1)} KB</p>
                      </div>
                      {canAdminWrite && (
                        <button onClick={() => restoreBackup(b.filename)} className="btn-secondary text-xs">
                          <RotateCcw className="w-3.5 h-3.5" /> Restore
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-lg font-semibold">Security & Operations Audit Trail</h2>
              <button
                onClick={() => downloadFile("/admin/audit-logs/export/csv", "factorymind_audit_logs.csv")}
                className="btn-secondary text-xs"
              >
                <Download className="w-3.5 h-3.5" /> Export Audit CSV
              </button>
            </div>
            <DataTable
              data={auditLogs}
              pageSize={8}
              columns={[
                { key: "t", header: "Timestamp", render: (a) => new Date(a.created_at).toLocaleString() },
                { key: "u", header: "Actor", render: (a) => <span className="font-semibold">{a.username}</span> },
                { key: "ac", header: "Action", render: (a) => a.action },
                { key: "en", header: "Entity", render: (a) => `${a.entity_type} ${a.entity_id ? `#${a.entity_id}` : ""}` },
              ]}
            />
          </div>
        </>
      )}

      <Modal open={showUserModal} title="Create Enterprise User Account" onClose={() => setShowUserModal(false)}>
        <form onSubmit={createUser} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Username</label>
            <input required className="input-field" value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Full Name</label>
            <input required className="input-field" value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input required type="email" className="input-field" value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Role</label>
            <select className="input-field" value={userForm.role_id} onChange={(e) => setUserForm({ ...userForm, role_id: Number(e.target.value) })}>
              {roles.map((r) => <option key={r.id} value={r.id}>{r.display_name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Initial Password</label>
            <input required type="password" className="input-field" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Create Account</button>
        </form>
      </Modal>

      <Modal open={showFactoryModal} title="Register Manufacturing Plant" onClose={() => setShowFactoryModal(false)}>
        <form onSubmit={createFactory} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Plant Code</label>
              <input required className="input-field" value={factoryForm.code} onChange={(e) => setFactoryForm({ ...factoryForm, code: e.target.value })} placeholder="FAC-BLR-03" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Daily Capacity (units)</label>
              <input type="number" min={1} required className="input-field" value={factoryForm.daily_capacity_units} onChange={(e) => setFactoryForm({ ...factoryForm, daily_capacity_units: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Factory Name</label>
            <input required className="input-field" value={factoryForm.name} onChange={(e) => setFactoryForm({ ...factoryForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Location</label>
              <input required className="input-field" value={factoryForm.location} onChange={(e) => setFactoryForm({ ...factoryForm, location: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Country</label>
              <input required className="input-field" value={factoryForm.country} onChange={(e) => setFactoryForm({ ...factoryForm, country: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Register Plant</button>
        </form>
      </Modal>
    </div>
  );
};
