import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Icon from '../../shared/ui/Icon.jsx';

const SHOW_AFTER = 400;

/** A button at the bottom right, shown once the list is scrolled, that goes back to the exam page. */
export default function BackToExam({ to }) {
  const [isShown, setIsShown] = useState(false);
  useEffect(() => {
    const update = () => setIsShown(window.scrollY > SHOW_AFTER);
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);
  if (!isShown) return null;
  return (
    <Link to={to} className="button button-secondary back-to-exam">
      <Icon name="arrow-left" />
      Exam page
    </Link>
  );
}
