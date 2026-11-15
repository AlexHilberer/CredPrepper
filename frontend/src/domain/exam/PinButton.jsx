import { useAuth } from '../../shared/session/auth.jsx';
import useAction from '../../shared/hooks/useAction.js';
import Icon from '../../shared/ui/Icon.jsx';

/** Pins or unpins an exam for the signed-in person; pinned exams show on the start page. */
export default function PinButton({ examSlug, className = 'button button-text', isIconOnly = false }) {
  const { user, savePreferences } = useAuth();
  const pinned = user.preferences.pinned_exams ?? [];
  const isPinned = pinned.includes(examSlug);
  const label = isPinned ? 'Unpin exam' : 'Pin exam';
  const toggle = useAction({ label: isPinned ? 'Unpinning the exam' : 'Pinning the exam' }, () =>
    savePreferences({ pinned_exams: isPinned ? pinned.filter(slug => slug !== examSlug) : [...pinned, examSlug] }),
  );
  return (
    <button
      type="button"
      className={`${className} ${isPinned ? 'is-pinned' : ''}`}
      aria-pressed={isPinned}
      aria-label={isIconOnly ? label : undefined}
      title={label}
      onClick={toggle.run}
      disabled={toggle.isBusy}
    >
      <Icon name="pin" />
      {!isIconOnly && label}
    </button>
  );
}
