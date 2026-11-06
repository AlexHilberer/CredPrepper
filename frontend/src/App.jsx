import { useEffect } from 'react';
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { analytics } from './analytics.js';
import { useAuth } from './auth.jsx';
import Banners from './components/Banners.jsx';
import ErrorBoundary from './components/ErrorBoundary.jsx';
import Status from './components/Status.jsx';
import UserMenu from './components/UserMenu.jsx';
import ThemeToggle from './components/ThemeToggle.jsx';
import Admin from './pages/admin/Admin.jsx';
import Home from './pages/Home.jsx';
import ImportJob from './pages/ImportJob.jsx';
import Imports from './pages/Imports.jsx';
import ExamList from './pages/ExamList.jsx';
import ExamLanding from './pages/ExamLanding.jsx';
import ExamMode from './pages/ExamMode.jsx';
import ExamRunner from './pages/ExamRunner.jsx';
import Login from './pages/Login.jsx';
import MyFlags from './pages/MyFlags.jsx';
import ExamMaintenance from './pages/ExamMaintenance.jsx';
import QuestionEditor from './pages/QuestionEditor.jsx';
import Settings from './pages/Settings.jsx';
import VoicePractice from './pages/VoicePractice.jsx';

export default function App() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  useEffect(() => {
    analytics.trackPage(pathname);
  }, [pathname]);
  return (
    <>
      <header className="app-bar">
        <Link to="/" className="brand">
          CertPrepper
        </Link>
        <ThemeToggle />
      </header>
      <main className="page">
        {user === undefined && <Status isLoading />}
        {user === null && <Login />}
        {user && (
          <ErrorBoundary resetKey={pathname}>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/:providerSlug" element={<ExamList />} />
              <Route path="/:providerSlug/:examSlug" element={<ExamLanding />} />
              <Route path="/:providerSlug/:examSlug/questions" element={<ExamRunner />} />
              <Route path="/:providerSlug/:examSlug/exam" element={<ExamMode />} />
              <Route path="/:providerSlug/:examSlug/new" element={<QuestionEditor />} />
              <Route path="/:providerSlug/:examSlug/questions/:questionId/edit" element={<QuestionEditor />} />
              <Route path="/import" element={<Imports />} />
              <Route path="/import/:jobId" element={<ImportJob />} />
              <Route path="/review" element={<ExamMaintenance />} />
              <Route path="/flags" element={<MyFlags />} />
              <Route path="/settings" element={<Settings />} />
              <Route
                path="/admin"
                element={user.is_admin ? <Admin /> : <p className="message">Only admins can open the admin page.</p>}
              />
              <Route
                path="/voice"
                element={
                  user.is_admin ? <VoicePractice /> : <p className="message">Only admins can open voice practice.</p>
                }
              />
              <Route path="/panel" element={<Navigate to="/admin" replace />} />
              <Route path="*" element={<p className="message">Page not found.</p>} />
            </Routes>
          </ErrorBoundary>
        )}
      </main>
      <Banners />
      {user && <UserMenu />}
    </>
  );
}
