import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../auth.jsx';

const PAGE_SIZES = [1, 5, 10, 25, 50];
const PLACEMENTS = [['appendix', 'In appendix'], ['inline', 'With each question']];

function Toggle({ checked, onChange, children }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} />
      <span className="switch-track" aria-hidden="true" />
      {children}
    </label>
  );
}

function Segmented({ label, value, choices, onChange }) {
  return (
    <div className="setting-row">
      <span className="setting-label">{label}</span>
      <div className="segmented" role="radiogroup" aria-label={label}>
        {choices.map(([choice, text]) => (
          <label key={choice} className={value === choice ? 'is-active' : ''}>
            <input type="radio" name={label} checked={value === choice} onChange={() => onChange(choice)} />
            {text}
          </label>
        ))}
      </div>
    </div>
  );
}

export default function Settings() {
  const { user, authMode, savePreferences } = useAuth();
  const preferences = user.preferences;
  const [status, setStatus] = useState(null);

  async function save(changes) {
    setStatus('Saving…');
    try {
      await savePreferences(changes);
      setStatus('Saved');
    } catch (saveError) {
      setStatus(saveError.message);
    }
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="editor-intro">Your defaults are saved to your account and used everywhere.</p>
        </div>
        {status && <span className="settings-status" role="status">{status}</span>}
      </div>
      <div className="settings-grid">
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Practice defaults</h2>
          <p className="setting-hint">Used when you open an exam. You can still change them per session.</p>
          <div className="setting-row">
            <span className="setting-label">Questions per page</span>
            <select value={preferences.page_size} onChange={event => save({ page_size: Number(event.target.value) })} aria-label="Questions per page">
              {PAGE_SIZES.map(size => <option key={size} value={size}>{size}</option>)}
            </select>
          </div>
          <Toggle checked={preferences.verified_only} onChange={verified_only => save({ verified_only })}>Show verified questions only</Toggle>
          <Toggle checked={preferences.reveal_solutions} onChange={reveal_solutions => save({ reveal_solutions })}>Show solutions immediately</Toggle>
        </section>
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Export defaults</h2>
          <p className="setting-hint">Preselected in the PDF export dialog.</p>
          <Toggle checked={preferences.solutions} onChange={solutions => save({ solutions })}>Include solutions</Toggle>
          <Toggle checked={preferences.explanations} onChange={explanations => save({ explanations })}>Include explanations</Toggle>
          <Segmented label="Order" value={preferences.order} choices={[['area', 'By area'], ['random', 'Random']]} onChange={order => save({ order })} />
          <Segmented label="Case studies" value={preferences.case_studies} choices={PLACEMENTS} onChange={case_studies => save({ case_studies })} />
          <Segmented label="Scenarios" value={preferences.scenarios} choices={PLACEMENTS} onChange={scenarios => save({ scenarios })} />
        </section>
        {(user.is_admin || user.maintained_exams.length > 0) && (
          <section className="exam-panel settings-card">
            <h2 className="panel-title">Review</h2>
            <p className="setting-hint">{user.review_count} question{user.review_count === 1 ? '' : 's'} waiting for verification in the exams you maintain.</p>
            <Link to="/review" className="button button-primary settings-link">Open review queue</Link>
          </section>
        )}
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Account</h2>
          <p className="setting-hint">Signed in as <strong>{user.display_name}</strong>{user.display_name !== user.username && ` (${user.username})`}, {user.role}.{authMode === 'entra' && ' Your profile and password are managed in your Microsoft account.'}</p>
        </section>
      </div>
    </>
  );
}
