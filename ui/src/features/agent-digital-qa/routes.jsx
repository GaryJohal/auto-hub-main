import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';

function SuperadminRoute({ children }) {
  const { user } = useAuth();
  if (!user?.isSuperadmin) return <Navigate to="/agents/agent-digital-qa/ticket-qa" replace />;
  return children;
}

import QADashboardPage        from './pages/QADashboardPage';
import TicketQAPage           from './pages/TicketQAPage';
import FlaggedProjectsPage    from './pages/FlaggedProjectsPage';
import ServiceCallQAPage  from './pages/ServiceCallQAPage';
import TicketAuditPage    from './pages/TicketAuditPage';
import AuditDetailPage    from './pages/AuditDetailPage';
import AuditListPage      from './pages/AuditListPage';
import BoardsPage         from './pages/BoardsPage';
import BoardDetailPage    from './pages/BoardDetailPage';
import ParametersPage     from './pages/ParametersPage';
import ThresholdsPage     from './pages/ThresholdsPage';
import PartnersPage       from './pages/PartnersPage';
import PartnerDetailPage  from './pages/PartnerDetailPage';
import TechniciansPage    from './pages/TechniciansPage';
import LiveQAPage         from './pages/LiveQAPage';
import QASettingsPage     from './pages/QASettingsPage';
import QAChatButton       from './components/QAChatButton';

export default function QARoutes() {
  return (
    <>
      <Routes>
        <Route index element={<QADashboardPage />} />
        <Route path="ticket-qa" element={<TicketQAPage />} />
        <Route path="ticket-qa/settings" element={<Navigate to="/agents/agent-digital-qa/settings" replace />} />
        <Route path="service-call-qa" element={<ServiceCallQAPage />} />
        <Route path="ticket-audit" element={<TicketAuditPage />} />
        <Route path="audits" element={<AuditListPage />} />
        <Route path="audits/:auditId" element={<AuditDetailPage />} />
        <Route path="boards" element={<BoardsPage />} />
        <Route path="boards/:boardName" element={<BoardDetailPage />} />
        <Route path="partners" element={<PartnersPage />} />
        <Route path="partners/:clientName" element={<PartnerDetailPage />} />
        <Route path="technicians" element={<TechniciansPage />} />
        <Route path="settings/parameters" element={<ParametersPage />} />
        <Route path="settings" element={<SuperadminRoute><QASettingsPage /></SuperadminRoute>} />
        <Route path="thresholds" element={<SuperadminRoute><ThresholdsPage /></SuperadminRoute>} />
        <Route path="flagged-projects" element={<FlaggedProjectsPage />} />
        <Route path="live-qa" element={<LiveQAPage />} />
        <Route path="live-qa/settings" element={<Navigate to="/agents/agent-digital-qa/settings" replace />} />
      </Routes>
      {/* Chat assistant — available on ALL QA pages */}
      <QAChatButton />
    </>
  );
}
