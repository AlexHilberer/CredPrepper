import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api.js';
import ExamCard from '../components/ExamCard.jsx';
import ProviderLogo from '../components/ProviderLogo.jsx';
import { searchExams } from '../search.js';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';

export default function ExamList() {
  const { providerSlug } = useParams();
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
          <ProviderLogo provider={{ slug: providerSlug, name: providerSlug.toUpperCase() }} />
          <h1 className="capitalize">{providerSlug} exams</h1>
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
          {matchingExams.length === 0 && <p className="message">No exams match “{search}”.</p>}
        </>
      )}
    </>
  );
}
