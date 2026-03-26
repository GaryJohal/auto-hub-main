import { Routes, Route } from 'react-router-dom';
import ProjectsPage from './pages/ProjectsPage';

export default function ProjectManagerRoutes() {
  return (
    <Routes>
      <Route index element={<ProjectsPage />} />
    </Routes>
  );
}
