import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { searchExams } from '../../shared/lib/search.js';

const MAX_RESULTS = 8;

export default function ExamSearch({ exams }) {
  const [search, setSearch] = useState('');
  const navigate = useNavigate();
  const term = search.trim().toLowerCase();
  const results = term && exams ? searchExams(exams, term).slice(0, MAX_RESULTS) : [];

  function handleSubmit(event) {
    event.preventDefault();
    if (results[0]) navigate(`/${results[0].provider}/${results[0].slug}`);
  }

  return (
    <form className="exam-search" role="search" onSubmit={handleSubmit}>
      <svg className="exam-search-icon" viewBox="0 0 24 24" aria-hidden="true">
        <path
          d={
            'M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79' +
            'l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z'
          }
        />
      </svg>
      <input
        type="search"
        placeholder="Find your exam, e.g. AZ-900 or Cloud Architect"
        value={search}
        onChange={event => setSearch(event.target.value)}
        aria-label="Find your exam"
      />
      {term && (
        <ul className="exam-search-results">
          {results.map(exam => (
            <li key={exam.slug}>
              <Link to={`/${exam.provider}/${exam.slug}`}>
                <span className="exam-code">{exam.code}</span>
                <span className="exam-search-title">{exam.title}</span>
                <span className="card-subtitle">{exam.provider_name}</span>
              </Link>
            </li>
          ))}
          {results.length === 0 && <li className="message">No exams match “{search}”.</li>}
        </ul>
      )}
    </form>
  );
}
