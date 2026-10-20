import { Link } from 'react-router-dom';
import RetiredChip from './RetiredChip.jsx';

export default function ExamCard({ exam, providerSlug, showProvider = false }) {
  return (
    <Link to={`/${providerSlug}/${exam.slug}`} className={`card exam-card ${exam.is_retired ? 'is-retired' : ''}`}>
      <span className="exam-card-top">
        <span className="exam-code">{exam.code}</span>
        <RetiredChip isRetired={exam.is_retired} />
      </span>
      <span className="card-title">{exam.title}</span>
      <span className="card-subtitle">
        {showProvider && `${exam.provider_name} · ${exam.level ? `${exam.level} · ` : ''}`}{exam.question_count} questions
      </span>
    </Link>
  );
}
