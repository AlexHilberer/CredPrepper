import { Link } from 'react-router-dom';
import { useAuth } from '../../shared/session/auth.jsx';
import useBadges from '../../shared/session/useBadges.js';
import Icon from '../../shared/ui/Icon.jsx';

const Badge = ({ count, label }) =>
  count > 0 ? (
    <span className="action-badge" title={label}>
      {count}
    </span>
  ) : null;

/** The shortcuts of the start page: PDF import, exam maintenance (for those who have it) and the person's flags. */
export default function QuickActions() {
  const { user } = useAuth();
  const { flagReviewCount, unseenFlags } = useBadges();
  const canReview = user.is_admin || user.maintained_exams.length > 0;
  return (
    <nav className="quick-actions" aria-label="Shortcuts">
      <Link to="/import" className="button button-primary">
        <Icon name="upload" />
        Import questions (PDF)
      </Link>
      {canReview && (
        <Link to="/review" className="button button-secondary">
          <Icon name="verify" />
          Exam maintenance
          <Badge count={(user.review_count ?? 0) + flagReviewCount} label="Waiting for review" />
        </Link>
      )}
      <Link to="/flags" className="button button-secondary">
        <Icon name="flag" />
        My flags
        <Badge count={unseenFlags} label="New answers" />
      </Link>
    </nav>
  );
}
