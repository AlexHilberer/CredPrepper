import { Link, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth.jsx';
import Status from './components/Status.jsx';
import ThemeToggle from './components/ThemeToggle.jsx';
import Home from './pages/Home.jsx';
import ExamList from './pages/ExamList.jsx';
import ExamLanding from './pages/ExamLanding.jsx';
import ExamRunner from './pages/ExamRunner.jsx';
import Login from './pages/Login.jsx';
import Panel from './pages/panel/Panel.jsx';
import Review from './pages/Review.jsx';
import QuestionEditor from './pages/QuestionEditor.jsx';

export default function App() {
  const { user, logout } = useAuth();
  return (
    <>
      <header className="app-bar">
        <Link to="/" className="brand">
          exam-preparer
        </Link>
        <div className="app-bar-actions">
          {user && (
            <span className="session">
              {(user.is_admin || user.maintained_exams.length > 0) && <Link to="/review" className="app-link">review</Link>}
              {user.is_admin && <Link to="/panel" className="app-link">panel</Link>}
              {user.username}
              <button type="button" className="link-button" onClick={logout}>logout</button>
            </span>
          )}
          <ThemeToggle />
        </div>
      </header>
      <main className="page">
        {user === undefined && <Status isLoading />}
        {user === null && <Login />}
        {user && (
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/:providerSlug" element={<ExamList />} />
            <Route path="/:providerSlug/:examSlug" element={<ExamLanding />} />
            <Route path="/:providerSlug/:examSlug/questions" element={<ExamRunner />} />
            <Route path="/:providerSlug/:examSlug/new" element={<QuestionEditor />} />
            <Route path="/:providerSlug/:examSlug/questions/:questionId/edit" element={<QuestionEditor />} />
            <Route path="/review" element={<Review />} />
            <Route path="/panel" element={user.is_admin ? <Panel /> : <p className="message">Only admins can open the panel.</p>} />
            <Route path="*" element={<p className="message">Page not found.</p>} />
          </Routes>
        )}
      </main>
    </>
  );
}
