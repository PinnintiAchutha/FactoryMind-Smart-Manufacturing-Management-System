import React, { useCallback, useEffect, useState } from "react";
import { Calendar, ClipboardCheck, Plus, Users } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, ErrorBanner, HorizontalBarChart, KpiCard, LoadingState, Modal, StatusBadge } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import type { Department, Employee, ShiftSchedule } from "../types";

export const WorkforcePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("workforce:write");

  const [employees, setEmployees] = useState<Employee[]>([]);
  const [shifts, setShifts] = useState<ShiftSchedule[]>([]);
  const [attendance, setAttendance] = useState<any[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [deptPerf, setDeptPerf] = useState<any[]>([]);
  const [certs, setCerts] = useState<any[]>([]);
  const [trainingLogs, setTrainingLogs] = useState<any[]>([]);
  const [shiftCoverage, setShiftCoverage] = useState<{ total_assignments: number; unique_operators_by_shift: Record<string, number> } | null>(null);
  const [analytics, setAnalytics] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showEmpModal, setShowEmpModal] = useState(false);
  const [showShiftModal, setShowShiftModal] = useState(false);
  const [showAttModal, setShowAttModal] = useState(false);
  const [showCertModal, setShowCertModal] = useState(false);

  const [certForm, setCertForm] = useState({
    employee_id: 1,
    certification_name: "ISO Lockout-Tagout",
    machine_category: "CNC",
    issued_on: new Date().toISOString().slice(0, 10),
    expires_on: new Date(Date.now() + 365 * 86400 * 1000).toISOString().slice(0, 10),
  });

  const [shiftForm, setShiftForm] = useState({
    employee_id: 1,
    shift_date: new Date().toISOString().slice(0, 10),
    shift_name: "morning",
    start_time: "06:00",
    end_time: "14:00",
    assigned_line: "Line-A",
  });

  const [attForm, setAttForm] = useState({
    employee_id: 1,
    work_date: new Date().toISOString().slice(0, 10),
    status: "present",
    hours_worked: 8,
    overtime_hours: 0,
    units_produced: 120,
  });

  const [empForm, setEmpForm] = useState({
    employee_code: "",
    full_name: "",
    email: "",
    job_title: "CNC Operator",
    department_id: 1,
    skills: "CNC-5Axis, Safety-L2",
    hourly_rate: 28,
    hire_date: new Date().toISOString().slice(0, 10),
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [e, s, d, a, att, dp, crts, trs, cov] = await Promise.all([
        apiRequest<Employee[]>("/workforce/employees"),
        apiRequest<ShiftSchedule[]>("/workforce/shifts"),
        apiRequest<Department[]>("/organizations/departments"),
        apiRequest<any>("/workforce/analytics"),
        apiRequest<any[]>("/workforce/attendance"),
        apiRequest<{ items: any[] }>("/workforce/analytics/departments"),
        apiRequest<any[]>("/workforce/certifications").catch(() => []),
        apiRequest<any[]>("/workforce/training").catch(() => []),
        apiRequest<any>("/workforce/shifts/coverage").catch(() => null),
      ]);
      setEmployees(e);
      setShifts(s);
      setDepartments(d);
      setAnalytics(a);
      setAttendance(att);
      setDeptPerf(dp.items || []);
      setCerts(crts || []);
      setTrainingLogs(trs || []);
      if (cov?.unique_operators_by_shift) setShiftCoverage(cov);
      if (d.length) setEmpForm((f) => ({ ...f, department_id: d[0].id }));
      if (e.length) {
        setShiftForm((sf) => ({ ...sf, employee_id: e[0].id }));
        setAttForm((af) => ({ ...af, employee_id: e[0].id }));
        setCertForm((cf) => ({ ...cf, employee_id: e[0].id }));
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const createEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/workforce/employees", {
      method: "POST",
      body: JSON.stringify({
        ...empForm,
        skills: empForm.skills.split(",").map((s) => s.trim()).filter(Boolean),
      }),
    });
    setShowEmpModal(false);
    loadAll();
  };

  const createShift = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/workforce/shifts", { method: "POST", body: JSON.stringify(shiftForm) });
    setShowShiftModal(false);
    loadAll();
  };

  const logAttendance = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/workforce/attendance", { method: "POST", body: JSON.stringify(attForm) });
    setShowAttModal(false);
    loadAll();
  };

  const issueCert = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/workforce/certifications", { method: "POST", body: JSON.stringify(certForm) });
    setShowCertModal(false);
    loadAll();
  };

  if (loading && !analytics) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Employee & Workforce Management</h1>
          <p className="text-sm text-slate-500">Operator directory, skills matrix, shift schedules, and productivity analytics</p>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <button onClick={() => setShowAttModal(true)} className="btn-secondary">
              <ClipboardCheck className="w-4 h-4" /> Log Attendance
            </button>
            <button onClick={() => setShowCertModal(true)} className="btn-secondary">
              <Plus className="w-4 h-4" /> Issue Certification
            </button>
            <button onClick={() => setShowShiftModal(true)} className="btn-secondary">
              <Calendar className="w-4 h-4" /> Assign Shift
            </button>
            <button onClick={() => setShowEmpModal(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Register Employee
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <KpiCard label="Total Workforce" value={analytics?.total_employees || 0} icon={<Users className="w-5 h-5" />} accent="blue" />
        <KpiCard label="Avg Productivity" value={`${analytics?.avg_productivity_score || 0}%`} accent="emerald" />
        <KpiCard label="Attendance Rate" value={`${analytics?.attendance_rate_pct || 100}%`} accent="emerald" />
        <KpiCard label="Overtime Hours" value={`${analytics?.total_overtime_hours || 0} h`} accent="amber" />
      </div>

      <DataTable
        data={employees}
        searchPlaceholder="Search employee name, code, or title..."
        searchFilter={(e, q) =>
          e.full_name.toLowerCase().includes(q) ||
          e.employee_code.toLowerCase().includes(q) ||
          e.job_title.toLowerCase().includes(q)
        }
        columns={[
          { key: "c", header: "Code", render: (e) => <span className="font-semibold">{e.employee_code}</span> },
          { key: "n", header: "Name", render: (e) => e.full_name },
          { key: "t", header: "Title", render: (e) => e.job_title },
          { key: "s", header: "Skills", render: (e) => (e.skills || []).join(", ") },
          { key: "p", header: "Productivity", render: (e) => `${e.productivity_score.toFixed(1)}%` },
          { key: "st", header: "Status", render: (e) => <StatusBadge value={e.status} /> },
        ]}
      />

      {analytics?.skill_distribution && Object.keys(analytics.skill_distribution).length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <HorizontalBarChart
            title="Workforce Skill Coverage"
            data={Object.entries(analytics.skill_distribution).map(([skill, count]: any) => ({
              label: skill,
              value: Number(count),
              max: Math.max(employees.length, 1),
              suffix: " ops",
              color: "bg-sky-600",
            }))}
          />
          {deptPerf.length > 0 && (
            <HorizontalBarChart
              title="Department Productivity vs Target (%)"
              data={deptPerf.map((dp) => ({
                label: `${dp.code} — ${dp.name} (${dp.headcount} ops)`,
                value: dp.avg_productivity_score,
                max: 100,
                suffix: `% (tgt ${dp.target_efficiency_pct}%)`,
                color: dp.meets_target ? "bg-emerald-600" : "bg-amber-500",
              }))}
            />
          )}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-lg font-semibold">Shift Allocations</h2>
            {shiftCoverage && (
              <div className="flex gap-2 text-xs">
                <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700">AM: {shiftCoverage.unique_operators_by_shift.morning || 0}</span>
                <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-700">PM: {shiftCoverage.unique_operators_by_shift.afternoon || 0}</span>
                <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">Night: {shiftCoverage.unique_operators_by_shift.night || 0}</span>
              </div>
            )}
          </div>
          <DataTable
            data={shifts}
            pageSize={6}
            columns={[
              { key: "emp", header: "Employee ID", render: (s) => `#${s.employee_id}` },
              { key: "dt", header: "Date", render: (s) => s.shift_date },
              { key: "sh", header: "Shift", render: (s) => <span className="capitalize font-medium">{s.shift_name}</span> },
              { key: "tm", header: "Hours", render: (s) => `${s.start_time} – ${s.end_time}` },
              { key: "ln", header: "Line", render: (s) => s.assigned_line },
            ]}
          />
        </div>
        <div>
          <h2 className="text-lg font-semibold mb-3">Attendance & Output Log</h2>
          <DataTable
            data={attendance}
            pageSize={6}
            columns={[
              { key: "emp", header: "Emp ID", render: (a) => `#${a.employee_id}` },
              { key: "dt", header: "Date", render: (a) => a.work_date },
              { key: "st", header: "Status", render: (a) => <StatusBadge value={a.status} /> },
              { key: "hr", header: "Hours (OT)", render: (a) => `${a.hours_worked}h (+${a.overtime_hours}h)` },
              { key: "un", header: "Units", render: (a) => a.units_produced },
            ]}
          />
        </div>
      </div>

      {(certs.length > 0 || trainingLogs.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <h2 className="text-lg font-semibold mb-3">Operator Certifications & Expiry</h2>
            <DataTable
              data={certs}
              pageSize={5}
              columns={[
                { key: "emp", header: "Emp", render: (c) => `#${c.employee_id}` },
                { key: "name", header: "Certification", render: (c) => <span className="font-semibold">{c.certification_name}</span> },
                { key: "cat", header: "Category", render: (c) => c.machine_category },
                { key: "exp", header: "Expires", render: (c) => c.expires_on },
                { key: "st", header: "Status", render: (c) => <StatusBadge value={c.status} /> },
              ]}
            />
          </div>
          <div>
            <h2 className="text-lg font-semibold mb-3">Workforce Training Sessions</h2>
            <DataTable
              data={trainingLogs}
              pageSize={5}
              columns={[
                { key: "emp", header: "Emp", render: (t) => `#${t.employee_id}` },
                { key: "c", header: "Course", render: (t) => <span className="font-semibold">{t.course_title}</span> },
                { key: "ins", header: "Instructor", render: (t) => t.instructor },
                { key: "dt", header: "Date", render: (t) => t.session_date },
                { key: "p", header: "Result", render: (t) => <StatusBadge value={t.passed ? "passed" : "failed"} /> },
              ]}
            />
          </div>
        </div>
      )}

      <Modal open={showCertModal} title="Issue Operator Safety Certification" onClose={() => setShowCertModal(false)}>
        <form onSubmit={issueCert} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Employee</label>
            <select className="input-field" value={certForm.employee_id} onChange={(e) => setCertForm({ ...certForm, employee_id: Number(e.target.value) })}>
              {employees.map((emp) => <option key={emp.id} value={emp.id}>{emp.employee_code} — {emp.full_name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Certification Name</label>
              <input required className="input-field" value={certForm.certification_name} onChange={(e) => setCertForm({ ...certForm, certification_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Machine Category</label>
              <input required className="input-field" value={certForm.machine_category} onChange={(e) => setCertForm({ ...certForm, machine_category: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Issued On</label>
              <input type="date" required className="input-field" value={certForm.issued_on} onChange={(e) => setCertForm({ ...certForm, issued_on: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Expires On</label>
              <input type="date" required className="input-field" value={certForm.expires_on} onChange={(e) => setCertForm({ ...certForm, expires_on: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Certification</button>
        </form>
      </Modal>

      <Modal open={showEmpModal} title="Register Workforce Employee" onClose={() => setShowEmpModal(false)}>
        <form onSubmit={createEmployee} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Employee Code</label>
              <input required className="input-field" value={empForm.employee_code} onChange={(e) => setEmpForm({ ...empForm, employee_code: e.target.value })} placeholder="EMP-120" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Full Name</label>
              <input required className="input-field" value={empForm.full_name} onChange={(e) => setEmpForm({ ...empForm, full_name: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Email</label>
              <input required type="email" className="input-field" value={empForm.email} onChange={(e) => setEmpForm({ ...empForm, email: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Department</label>
              <select className="input-field" value={empForm.department_id} onChange={(e) => setEmpForm({ ...empForm, department_id: Number(e.target.value) })}>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Skills (comma-separated)</label>
            <input className="input-field" value={empForm.skills} onChange={(e) => setEmpForm({ ...empForm, skills: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary w-full">Save Employee</button>
        </form>
      </Modal>

      <Modal open={showShiftModal} title="Assign Operator Shift" onClose={() => setShowShiftModal(false)}>
        <form onSubmit={createShift} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Employee</label>
            <select className="input-field" value={shiftForm.employee_id} onChange={(e) => setShiftForm({ ...shiftForm, employee_id: Number(e.target.value) })}>
              {employees.map((em) => <option key={em.id} value={em.id}>{em.employee_code} — {em.full_name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Shift Date</label>
              <input type="date" required className="input-field" value={shiftForm.shift_date} onChange={(e) => setShiftForm({ ...shiftForm, shift_date: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Shift</label>
              <select className="input-field" value={shiftForm.shift_name} onChange={(e) => setShiftForm({ ...shiftForm, shift_name: e.target.value })}>
                <option value="morning">Morning</option>
                <option value="afternoon">Afternoon</option>
                <option value="night">Night</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Start</label>
              <input required className="input-field" value={shiftForm.start_time} onChange={(e) => setShiftForm({ ...shiftForm, start_time: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">End</label>
              <input required className="input-field" value={shiftForm.end_time} onChange={(e) => setShiftForm({ ...shiftForm, end_time: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Line</label>
              <input required className="input-field" value={shiftForm.assigned_line} onChange={(e) => setShiftForm({ ...shiftForm, assigned_line: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Shift</button>
        </form>
      </Modal>

      <Modal open={showAttModal} title="Record Daily Attendance" onClose={() => setShowAttModal(false)}>
        <form onSubmit={logAttendance} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Employee</label>
            <select className="input-field" value={attForm.employee_id} onChange={(e) => setAttForm({ ...attForm, employee_id: Number(e.target.value) })}>
              {employees.map((em) => <option key={em.id} value={em.id}>{em.employee_code} — {em.full_name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Date</label>
              <input type="date" required className="input-field" value={attForm.work_date} onChange={(e) => setAttForm({ ...attForm, work_date: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Status</label>
              <select className="input-field" value={attForm.status} onChange={(e) => setAttForm({ ...attForm, status: e.target.value })}>
                <option value="present">Present</option>
                <option value="late">Late</option>
                <option value="leave">Leave</option>
                <option value="absent">Absent</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Hours</label>
              <input type="number" step="0.5" className="input-field" value={attForm.hours_worked} onChange={(e) => setAttForm({ ...attForm, hours_worked: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Overtime</label>
              <input type="number" step="0.5" className="input-field" value={attForm.overtime_hours} onChange={(e) => setAttForm({ ...attForm, overtime_hours: Number(e.target.value) })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Units</label>
              <input type="number" min={0} className="input-field" value={attForm.units_produced} onChange={(e) => setAttForm({ ...attForm, units_produced: Number(e.target.value) })} />
            </div>
          </div>
          <button type="submit" className="btn-primary w-full">Save Attendance</button>
        </form>
      </Modal>
    </div>
  );
};
