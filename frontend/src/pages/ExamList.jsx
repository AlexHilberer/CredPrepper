import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import ConfirmDeleteDialog from '../components/admin/ConfirmDeleteDialog.jsx';
import NewExamDialog from '../components/admin/NewExamDialog.jsx';
import ExamCard from '../components/ExamCard.jsx';
import ProviderLogo from '../components/ProviderLogo.jsx';
import { searchExams } from '../search.js';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';

export default function ExamList() {
  const { providerSlug } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null);
  const notice = useLocation().state?.notice;
  const providers = useFetch(api.providers, []);
  const knownProvider = providers.data?.find(item => item.slug === providerSlug);
  const provider = knownProvider ?? { slug: providerSlug, name: providerSlug };
  const { data: exams, error, isLoading } = useFetch(() => api.exams(providerSlug), [providerSlug]);
  const [search, setSearch] = useState('');
  const matchingExams = exams && searchExams(exams, search);
  const activeExams = matchingExams?.filter(exam => !exam.is_retired);
  const retiredExams = matchingExams?.filter(exam => exam.is_retired);

  return (
    <>
      <nav className="breadcrumbs"><Link to="/">Providers</Link> / <span className="capitalize">{providerSlug}</span></nav>
      <div className="page-heading">
        <div className="provider-heading">
          <ProviderLogo provider={provider} />
          <h1 className="capitalize">{provider.name} exams</h1>
          {user.is_admin && knownProvider && <button type="button" className="icon-button" onClick={() => setDialog('create')} aria-label="New exam" title="New exam">+</button>}
          {user.is_admin && knownProvider && <button type="button" className="icon-button is-danger" onClick={() => setDialog('delete')} aria-label="Delete provider" title="Delete provider"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M9 3h6l1 2h4v2H4V5h4l1-2zm-3 6h12l-1 12H7L6 9z" /></svg></button>}
        </div>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exams" />
      </div>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={isLoading && !exams} error={error} />
      {matchingExams && (
        <>
          <div className="card-grid">
            {activeExams.map(exam => <ExamCard key={exam.slug} exam={exam} providerSlug={providerSlug} />)}
          </div>
          {retiredExams.length > 0 && (
            <section className="retired-exams">
              <h2 className="section-title">Retired ({retiredExams.length})</h2>
              <div className="card-grid">
                {retiredExams.map(exam => <ExamCard key={exam.slug} exam={exam} providerSlug={providerSlug} />)}
              </div>
            </section>
          )}
          {matchingExams.length === 0 && <p className="message">{search ? `No exams match “${search}”.` : 'No exams yet.'}</p>}
        </>
      )}
      {dialog === 'delete' && (
        <ConfirmDeleteDialog title={`Delete ${provider.name}?`} confirmText={provider.name} warning="It is hidden for everyone. An admin can restore it on the Admin page, under Deleted." onClose={() => setDialog(null)}
          onConfirm={async () => { await api.deleteProvider(providerSlug); navigate('/', { state: { notice: `${provider.name} deleted.` } }); }}>
          <p>This hides <strong>{provider.name}</strong> with its {provider.exam_count} exams and {provider.question_count} questions.</p>
        </ConfirmDeleteDialog>
      )}
      {dialog === 'create' && <NewExamDialog provider={provider} onClose={() => setDialog(null)} onCreated={exam => navigate(`/${providerSlug}/${exam.slug}`)} />}
    </>
  );
}
