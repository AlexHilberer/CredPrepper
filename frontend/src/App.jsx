import { Link, Route, Routes } from 'react-router-dom';
import ThemeToggle from './components/ThemeToggle.jsx';
import Home from './pages/Home.jsx';
import ExamList from './pages/ExamList.jsx';
import ExamRunner from './pages/ExamRunner.jsx';

export default function App() {
  return (
    <>
      <header className="app-bar">
        <Link to="/" className="brand">
          exam-preparer
        </Link>
        <ThemeToggle />
      </header>
      <main className="page">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/:providerSlug" element={<ExamList />} />
          <Route path="/:providerSlug/:examSlug" element={<ExamRunner />} />
          <Route path="*" element={<p className="message">Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}
