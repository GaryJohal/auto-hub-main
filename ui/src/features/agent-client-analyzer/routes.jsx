import { Routes, Route } from 'react-router-dom';

// Pages
import ClientAnalyzerPage from './ClientAnalyzerPage';
import HaloPSAConfig from './pages/HaloPSAConfig';
import ConnectWiseConfig from './pages/ConnectWiseConfig';
import SharePointConfig from './pages/SharePointConfig';
import NableConfig from './pages/NableConfig';
import ClientDetailPage from './pages/ClientDetailPage';
import ClientReportPage from './pages/ClientReportPage';

export default function ClientAnalyzerRoutes() {
  return (
    <Routes>
      <Route index element={<ClientAnalyzerPage />} />
      <Route path="halo-psa" element={<HaloPSAConfig />} />
      <Route path="connectwise" element={<ConnectWiseConfig />} />
      <Route path="sharepoint" element={<SharePointConfig />} />
      <Route path="nable" element={<NableConfig />} />
      <Route path="clients/:clientId" element={<ClientDetailPage />} />
      <Route path="clients/:clientId/report" element={<ClientReportPage />} />
    </Routes>
  );
}
