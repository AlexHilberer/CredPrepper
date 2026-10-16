import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../auth.jsx';

function initials(username) {
  return username.split(/[\s._-]+/).filter(Boolean).slice(0, 2).map(part => part[0].toUpperCase()).join('') || '?';
}

export default function UserMenu() {
  const { user, logout } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const container = useRef(null);
  const location = useLocation();
  const canReview = user.is_admin || user.maintained_exams.length > 0;

  useEffect(() => setIsOpen(false), [location.pathname]);

  useEffect(() => {
    if (!isOpen) return undefined;
    container.current.querySelector('[role="menuitem"]')?.focus();
    const closeOnOutsideClick = event => !container.current.contains(event.target) && setIsOpen(false);
    function handleKey(event) {
      const items = [...container.current.querySelectorAll('[role="menuitem"]')];
      const index = items.indexOf(document.activeElement);
      if (event.key === 'Escape') {
        setIsOpen(false);
        container.current.querySelector('.user-button').focus();
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        items[(index + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length]?.focus();
      }
    }
    document.addEventListener('mousedown', closeOnOutsideClick);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick);
      document.removeEventListener('keydown', handleKey);
    };
  }, [isOpen]);

  return (
    <div className="user-menu" ref={container}>
      {isOpen && (
        <div className="user-menu-panel" role="menu" aria-label="Account">
          <div className="user-menu-identity">
            <strong>{user.display_name}</strong>
            {user.display_name !== user.username && <span>{user.username}</span>}
            <span>{user.role}</span>
          </div>
          <Link to="/settings" role="menuitem" className="user-menu-item">Settings</Link>
          <Link to="/flags" role="menuitem" className="user-menu-item">
            My flags{user.unseen_flags > 0 && <span className="user-menu-badge" title="New answers">{user.unseen_flags}</span>}
          </Link>
          {canReview && (
            <Link to="/review" role="menuitem" className="user-menu-item">
              Review{user.review_count + user.flag_review_count > 0 && <span className="user-menu-badge">{user.review_count + user.flag_review_count}</span>}
            </Link>
          )}
          {user.is_admin && <Link to="/admin" role="menuitem" className="user-menu-item">Admin</Link>}
          <button type="button" role="menuitem" className="user-menu-item is-danger" onClick={logout}>Log out</button>
        </div>
      )}
      <button type="button" className="user-button" onClick={() => setIsOpen(!isOpen)} aria-expanded={isOpen} aria-haspopup="menu">
        <span className="avatar-initials" aria-hidden="true">{initials(user.display_name)}</span>
        <span className="user-button-text">
          <span className="user-button-name">{user.display_name}</span>
          <span className="user-button-role">{user.role}</span>
        </span>
      </button>
    </div>
  );
}
