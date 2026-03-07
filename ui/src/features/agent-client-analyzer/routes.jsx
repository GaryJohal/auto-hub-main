import { Routes, Route } from 'react-router-dom';

// Pages
import ClientAnalyzerPage from './ClientAnalyzerPage';
import HaloPSAConfig from './pages/HaloPSAConfig';
import ConnectWiseConfig from './pages/ConnectWiseConfig';
import SharePointConfig from './pages/SharePointConfig';

export default function ClientAnalyzerRoutes() {
  return (
    <Routes>
      <Route index element={<ClientAnalyzerPage />} />
      <Route path="halo-psa" element={<HaloPSAConfig />} />
      <Route path="connectwise" element={<ConnectWiseConfig />} />
      <Route path="sharepoint" element={<SharePointConfig />} />
    </Routes>
  );
}
