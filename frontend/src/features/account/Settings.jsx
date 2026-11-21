import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../shared/session/auth.jsx';
import useAction from '../../shared/hooks/useAction.js';
import { PAGE_SIZES } from '../../shared/lib/pagination.js';
import Segmented from '../../shared/ui/Segmented.jsx';
import Switch from '../../shared/ui/Switch.jsx';
import useTheme from '../../shared/hooks/useTheme.js';
import PageTitle from '../../shared/ui/PageTitle.jsx';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import { SETTINGS_HELP } from './settingsHelp.js';
import ConnectedAssistants from './ConnectedAssistants.jsx';

export default function Settings() {
  const { user, authMode, savePreferences } = useAuth();
  const preferences = user.preferences;
  const { choice: themeChoice, select: selectTheme } = useTheme();
  const [isSaved, setIsSaved] = useState(false);
  const saving = useAction({ label: 'Saving the settings', success: 'Settings saved.' }, savePreferences);

  async function save(changes) {
    setIsSaved(false);
    setIsSaved(await saving.run(changes));
  }

  return (
    <>
      <PageTitle>Settings</PageTitle>
      <div className="page-heading">
        <p className="editor-intro">Your defaults are saved to your account and used everywhere.</p>
        <span className="settings-status" role="status">
          {saving.isBusy ? 'Saving…' : saving.error ? saving.error.message : isSaved ? 'Saved' : ''}
        </span>
      </div>
      <div className="settings-grid">
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Appearance</h2>
          <p className="setting-hint">
            Auto follows the light or dark setting of your browser or system. The Dark and Light buttons at the top of
            every page set it to one of them.
          </p>
          <Segmented
            label="Color theme"
            options={[
              ['auto', 'Auto'],
              ['dark', 'Dark'],
              ['light', 'Light'],
            ]}
            value={themeChoice}
            onChange={selectTheme}
          />
        </section>
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Practice defaults</h2>
          <p className="setting-hint">Used when you open an exam. You can still change them per session.</p>
          <div className="setting-row">
            <span className="setting-label">Questions per page</span>
            <select
              value={preferences.page_size}
              onChange={event => save({ page_size: Number(event.target.value) })}
              aria-label="Questions per page"
            >
              {PAGE_SIZES.map(size => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </div>
          <Switch checked={preferences.verified_only} onChange={verified_only => save({ verified_only })}>
            Show verified questions only
          </Switch>
          <Switch checked={preferences.reveal_solutions} onChange={reveal_solutions => save({ reveal_solutions })}>
            Show solutions immediately
          </Switch>
          <div className="switch-row">
            <Switch checked={preferences.track_progress} onChange={track_progress => save({ track_progress })}>
              Remember my progress and exam history
            </Switch>
            <HelpTip label="remembering progress">{SETTINGS_HELP.trackProgress}</HelpTip>
          </div>
        </section>
        {(user.is_admin || user.maintained_exams.length > 0) && (
          <section className="exam-panel settings-card">
            <h2 className="panel-title">Exam maintenance</h2>
            <p className="setting-hint">
              {user.review_count} question{user.review_count === 1 ? '' : 's'} waiting for verification in the exams you
              maintain.
            </p>
            <Link to="/review" className="button button-primary settings-link">
              Open exam maintenance
            </Link>
          </section>
        )}
        <ConnectedAssistants />
        <section className="exam-panel settings-card">
          <h2 className="panel-title">Account</h2>
          <p className="setting-hint">
            Signed in as <strong>{user.display_name}</strong>
            {user.display_name !== user.username && ` (${user.username})`}, {user.role}.
            {authMode === 'azure' && ' Your profile and password are managed in Microsoft Entra.'}
          </p>
        </section>
      </div>
    </>
  );
}
