import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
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
  const [isCreating, setIsCreating] = useState(false);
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
          {user.is_admin && knownProvider && <button type="button" className="icon-button" onClick={() => setIsCreating(true)} aria-label="New exam" title="New exam">+</button>}
        </div>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exams" />
      </div>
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
      {isCreating && <NewExamDialog provider={provider} onClose={() => setIsCreating(false)} onCreated={exam => navigate(`/${providerSlug}/${exam.slug}`)} />}
    </>
  );
}
