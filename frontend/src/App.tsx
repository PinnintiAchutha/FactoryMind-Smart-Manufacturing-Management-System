import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { WebSocketProvider } from "./context/WebSocketContext";
import { Layout } from "./components/Layout";
import { LoadingState } from "./components/UI";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ProductionPage } from "./pages/ProductionPage";
import { MachinesPage } from "./pages/MachinesPage";
import { InventoryPage } from "./pages/InventoryPage";
import { QualityPage } from "./pages/QualityPage";
import { WorkforcePage } from "./pages/WorkforcePage";
import { CustomersPage } from "./pages/CustomersPage";
import { EnergyPage } from "./pages/EnergyPage";
import { LogisticsPage } from "./pages/LogisticsPage";
import { FinancePage } from "./pages/FinancePage";
import { IntelligencePage } from "./pages/IntelligencePage";
import { ReportsPage } from "./pages/ReportsPage";
import { MrpPage } from "./pages/MrpPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { AdminPage } from "./pages/AdminPage";

const ProtectedRoutes: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <LoadingState label="Initializing FactoryMind session..." />
      </div>
    );
  }
  if (!user) {
    return <LoginPage />;
  }
  return (
    <WebSocketProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/production" element={<ProductionPage />} />
          <Route path="/mrp" element={<MrpPage />} />
          <Route path="/machines" element={<MachinesPage />} />
          <Route path="/inventory" element={<InventoryPage />} />
          <Route path="/quality" element={<QualityPage />} />
          <Route path="/workforce" element={<WorkforcePage />} />
          <Route path="/customers" element={<CustomersPage />} />
          <Route path="/logistics" element={<LogisticsPage />} />
          <Route path="/energy" element={<EnergyPage />} />
          <Route path="/finance" element={<FinancePage />} />
          <Route path="/intelligence" element={<IntelligencePage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </WebSocketProvider>
  );
};

export const App: React.FC = () => (
  <ThemeProvider>
    <AuthProvider>
      <BrowserRouter>
        <ErrorBoundary><ProtectedRoutes /></ErrorBoundary>
      </BrowserRouter>
    </AuthProvider>
  </ThemeProvider>
);

export default App;
