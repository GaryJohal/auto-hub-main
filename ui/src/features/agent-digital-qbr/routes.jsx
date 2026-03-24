import { Routes, Route } from 'react-router-dom';

// Pages
import QBRDashboardPage from './pages/QBRDashboardPage';
import QBRCSATPage from './pages/QBRCSATPage';
import QBRPartnerInsightsPage from './pages/QBRPartnerInsightsPage';
import QBRIMSClientDashboardPage from './pages/QBRIMSClientDashboardPage';
import QBRIMSGenerateQBRPage from './pages/QBRIMSGenerateQBRPage';
import QBRMDEGenerateQBRPage from './pages/QBRMDEGenerateQBRPage';

export default function QBRAnalyzerRoutes() {
  return (
    <Routes>
      <Route index element={<QBRDashboardPage />} />
      <Route path="csat" element={<QBRCSATPage />} />
      <Route path="partners/:partnerSlug" element={<QBRPartnerInsightsPage />} />
      <Route path="mde/generate-qbr" element={<QBRMDEGenerateQBRPage />} />
      <Route path="ims/dashboard" element={<QBRIMSClientDashboardPage />} />
      <Route path="ims/generate-qbr" element={<QBRIMSGenerateQBRPage />} />
    </Routes>
  );
}
