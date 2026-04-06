import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from '@/contexts/AuthContext';
import { ThemeProvider } from '@/app/ThemeProvider';
import ProtectedRoute from '@/components/ProtectedRoute';
import Layout from '@/components/ui/Layout';

// Feature Routes - These could be React.lazy() if the bundle scaled significantly
import Login from '@/features/auth/Login';
import AppsPage from '@/features/dashboard/AppsPage';
import AgentSettingsPage from '@/features/dashboard/AgentSettingsPage';
import SettingsPage from '@/features/settings/SettingsPage';
import ClientAnalyzerRoutes from '@/features/agent-client-analyzer/routes';
import QBRAnalyzerRoutes from './features/agent-digital-qbr/routes';
import ProjectManagerRoutes from './features/agent-project-manager/routes';
import QARoutes from './features/agent-digital-qa/routes';

function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            {/* Public Authentication Route */}
            <Route path="/login" element={<Login />} />

            {/* Protected Platform Routes */}
            <Route path="/" element={ <ProtectedRoute> <Layout /> </ProtectedRoute> }>
              {/* Central Dashboard */}
              <Route index element={<AppsPage />} />

              {/* Settings / User Management */}
              <Route path="settings" element={<SettingsPage />} />

              {/* Generic Agent Settings — must come BEFORE wildcard agent routes */}
              {/* Note: agent-digital-qa has its own settings page, so we exclude it here */}
              <Route path="agents/agent-client-analyzer/settings" element={<AgentSettingsPage />} />
              <Route path="agents/agent-digital-qbr/settings" element={<AgentSettingsPage />} />
              <Route path="agents/agent-project-manager/settings" element={<AgentSettingsPage />} />

              {/* Agent Feature Modules (To be configured per agent) */}
              <Route path="agents/agent-client-analyzer/*" element={<ClientAnalyzerRoutes />} />
              <Route path="agents/agent-digital-qbr/*" element={<QBRAnalyzerRoutes />} />
              <Route path="agents/agent-project-manager/*" element={<ProjectManagerRoutes />} />
              <Route path="agents/agent-digital-qa/*" element={<QARoutes />} />

              {/* Other apps can dynamically fall back, or be explicitly mapped */}
              <Route path="agents/:agentId" element={<div className="p-8 text-center text-xl mt-20">App Module UI Not Scaffolded Yet</div>} />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
