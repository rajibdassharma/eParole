import { Route, Routes } from 'react-router';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      {/* Phase 1: /signup, /dashboard, /apply/new, /apply/:id */}
    </Routes>
  );
}
