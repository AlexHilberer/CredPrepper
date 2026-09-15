import { Link } from 'react-router-dom';
import { api } from '../api.js';
import ExamSearch from '../components/ExamSearch.jsx';
import ProviderLogo from '../components/ProviderLogo.jsx';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';


const formatNumber = value => value.toLocaleString('en-US');

export default function Home() {
  const providers = useFetch(api.providers, []);
  const exams = useFetch(api.allExams, []);
  const questionTotal = providers.data?.reduce((total, provider) => total + provider.question_count, 0);

  return (
    <>
      <section className="hero">
        <h1>find your exam</h1>
        <p>search every provider, or pick one below</p>
        <ExamSearch exams={exams.data} />
      </section>

      {providers.data && (
        <section className="stats" aria-label="Statistics">
          <div><strong>{formatNumber(exams.data?.length ?? 0)}</strong><span>exams</span></div>
          <div><strong>{formatNumber(questionTotal)}</strong><span>questions</span></div>
          <div><strong>{providers.data.length}</strong><span>providers</span></div>
        </section>
      )}

      <section className="section">
        <h2 className="section-title">Exam providers</h2>
        <Status isLoading={providers.isLoading && !providers.data} error={providers.error} />
        {providers.data && (
          <div className="card-grid">
            {providers.data.map(provider => (
              <Link key={provider.slug} to={`/${provider.slug}`} className="card provider-card">
                <ProviderLogo provider={provider} />
                <span>
                  <span className="card-title">{provider.name}</span>
                  <span className="card-subtitle">{provider.exam_count} exams · {formatNumber(provider.question_count)} questions</span>
                </span>
              </Link>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
