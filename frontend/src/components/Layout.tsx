import React, { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  Bell,
  Boxes,
  BrainCircuit,
  ClipboardCheck,
  Cog,
  DollarSign,
  Factory as FactoryIcon,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  ShieldCheck,
  ShoppingCart,
  Sun,
  Truck,
  Users,
  Wifi,
  WifiOff,
  X,
  Zap,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useLiveEvents } from "../context/WebSocketContext";
import { apiRequest } from "../api/client";
import type { NotificationItem } from "../types";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/production", label: "Production", icon: FactoryIcon },
  { to: "/mrp", label: "BOM & MRP", icon: GitBranch },
  { to: "/machines", label: "Machines & Care", icon: Cog },
  { to: "/energy", label: "Energy & CO2", icon: Zap },
  { to: "/inventory", label: "Inventory", icon: Boxes },
  { to: "/logistics", label: "Logistics", icon: Truck },
  { to: "/quality", label: "Quality (QMS)", icon: ClipboardCheck },
  { to: "/workforce", label: "Workforce", icon: Users },
  { to: "/customers", label: "Customers", icon: ShoppingCart },
  { to: "/finance", label: "Finance & Costing", icon: DollarSign },
  { to: "/intelligence", label: "AI/ML Hub", icon: BrainCircuit },
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/notifications", label: "Alerts", icon: Bell },
  { to: "/admin", label: "Admin & RBAC", icon: ShieldCheck },
];

export const Layout: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { connected } = useLiveEvents();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    apiRequest<NotificationItem[]>("/notifications?unread_only=true")
      .then((items) => setUnreadCount(items.length))
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-slate-900 text-slate-100 flex flex-col transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center shadow-lg shadow-blue-600/30">
              <Activity className="w-5 h-5 text-white" />
            </div>
            <div>
              <p className="font-bold text-sm tracking-tight text-white">FactoryMind</p>
              <p className="text-[11px] text-slate-400">Enterprise MES & AI</p>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close navigation menu"
            className="lg:hidden p-1 text-slate-400"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                <span className="flex items-center gap-3">
                  <Icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </span>
                {item.to === "/notifications" && unreadCount > 0 && (
                  <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-rose-500 text-white">
                    {unreadCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-slate-400">Signed in as</span>
            <span className="px-2 py-0.5 rounded bg-slate-800 text-blue-300 font-medium capitalize">
              {user?.role_name?.replace(/_/g, " ")}
            </span>
          </div>
          <p className="font-semibold text-white truncate">{user?.full_name}</p>
          <p className="text-slate-400 truncate mb-3">{user?.email}</p>
          <button
            type="button"
            aria-label="Sign out of FactoryMind"
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium transition-colors"
          >
            <LogOut className="w-4 h-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Open navigation menu"
              aria-expanded={sidebarOpen}
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="hidden sm:inline text-xs font-medium text-slate-500 dark:text-slate-400">
              Multi-Factory Smart Manufacturing Platform
            </span>
          </div>

          <div className="flex items-center gap-3">
            <div
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
                connected
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
              }`}
            >
              {connected ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              <span>{connected ? "Live Telemetry" : "Telemetry Standby"}</span>
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              aria-pressed={theme === "dark"}
              title="Toggle light/dark theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
