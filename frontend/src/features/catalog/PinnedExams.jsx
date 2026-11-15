import PinButton from '../../domain/exam/PinButton.jsx';
import { useAuth } from '../../shared/session/auth.jsx';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import { CATALOG_HELP } from './catalogHelp.js';
import ExamCard from './ExamCard.jsx';

/** The exams the person pinned, in the order they pinned them; nothing is shown when there are none. */
export default function PinnedExams({ exams }) {
  const { user } = useAuth();
  const bySlug = new Map((exams ?? []).map(exam => [exam.slug, exam]));
  const pinned = (user.preferences.pinned_exams ?? []).map(slug => bySlug.get(slug)).filter(Boolean);
  if (pinned.length === 0) return null;
  return (
    <section className="section" aria-label="Pinned exams">
      <div className="section-heading">
        <h2 className="section-title">Pinned exams</h2>
        <HelpTip label="pinned exams">{CATALOG_HELP.pinned}</HelpTip>
      </div>
      <div className="card-grid">
        {pinned.map(exam => (
          <div key={exam.slug} className="pinned-card">
            <ExamCard exam={exam} providerSlug={exam.provider} />
            <PinButton examSlug={exam.slug} className="icon-button pin-toggle" isIconOnly />
          </div>
        ))}
      </div>
    </section>
  );
}
