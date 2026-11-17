import { useEffect, useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import ConfirmDeleteDialog from '../../domain/exam/ConfirmDeleteDialog.jsx';
import { FieldError } from '../../shared/ui/FormBits.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Status from '../../shared/ui/Status.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { isUserChanged } from './userDraft.js';
import MaintainedExamsField from './MaintainedExamsField.jsx';

import HelpTip from '../../shared/ui/HelpTip.jsx';
import { ADMIN_HELP } from './adminHelp.js';

const ROLES = ['user', 'maintainer', 'admin'];

function UserRow({ user: initialUser, exams, isSelf, onDeleted }) {
  const [user, setUser] = useState(initialUser);
  const [isDeleting, setIsDeleting] = useState(false);
  const [draft, setDraft] = useState({ role: user.role, maintained_exams: user.maintained_exams });
  const [isSaved, setIsSaved] = useState(false);
  const isChanged = isUserChanged(user, draft);
  useEffect(() => setIsSaved(false), [draft]);
  const save = useAction(async () => {
    setIsSaved(false);
    setUser(await api.updateUser(user.id, draft));
    setIsSaved(true);
  });

  return (
    <tr>
      <td className="user-name">
        {user.display_name}
        {isSelf && <span className="you-tag"> (you)</span>}
        {user.display_name !== user.username && <span className="user-login">{user.username}</span>}
      </td>
      <td>
        <select
          value={draft.role}
          onChange={event => setDraft({ ...draft, role: event.target.value })}
          disabled={isSelf}
          aria-label={`Role of ${user.display_name}`}
        >
          {ROLES.map(role => (
            <option key={role} value={role}>
              {role}
            </option>
          ))}
        </select>
      </td>
      <td>{user.last_seen_at ? formatDateTime(user.last_seen_at) : <span className="hint">Never</span>}</td>
      <td>
        {draft.role === 'maintainer' ? (
          <MaintainedExamsField
            exams={exams}
            selected={draft.maintained_exams}
            onChange={slugs => setDraft({ ...draft, maintained_exams: slugs })}
            label={`Exams ${user.display_name} maintains`}
          />
        ) : (
          <span className="hint">{draft.role === 'admin' ? 'Maintains every exam' : 'Can add questions'}</span>
        )}
        <FieldError message={save.error?.message} />
      </td>
      <td>
        <button type="button" className="button button-text" onClick={save.run} disabled={!isChanged || save.isBusy}>
          <Icon name="check" />
          {save.isBusy ? 'Saving…' : isSaved ? 'Saved ✓' : 'Save'}
        </button>
        <button
          type="button"
          className="button button-text is-danger"
          onClick={() => setIsDeleting(true)}
          disabled={isSelf}
          title={isSelf ? 'You cannot delete yourself' : undefined}
        >
          <Icon name="trash" />
          Delete
        </button>
        {isDeleting && (
          <ConfirmDeleteDialog
            title={`Delete ${user.display_name}?`}
            confirmText={user.username}
            actionLabel="Delete user"
            warning="This cannot be undone."
            onConfirm={async () => {
              await api.deleteUser(user.id);
              onDeleted(user.id);
            }}
            onClose={() => setIsDeleting(false)}
          >
            <p>
              The account, the progress, the exam history and the connected assistants of{' '}
              <strong>{user.display_name}</strong> are deleted.
            </p>
            <p>Questions they added or verified, their flags and the case studies stay.</p>
            <p>
              With Microsoft sign-in the person is registered again, as a plain user without any data, the next time
              they sign in or use the app while still signed in.
            </p>
          </ConfirmDeleteDialog>
        )}
      </td>
    </tr>
  );
}

export default function UsersTable({ examsVersion }) {
  const { user: currentUser } = useAuth();
  const users = useFetch(api.users, []);
  const [removed, setRemoved] = useState(() => new Set());
  const exams = useFetch(api.allExams, [examsVersion]);
  return (
    <section className="exam-panel admin-card admin-users">
      <h2 className="panel-title with-tip">
        Users &amp; roles
        <HelpTip label="roles">{ADMIN_HELP.roles}</HelpTip>
      </h2>
      <p className="hint">Set what each person may do.</p>
      <Status isLoading={(users.isLoading || exams.isLoading) && !users.data} error={users.error ?? exams.error} />
      {users.data && exams.data && (
        <table className="users-table">
          <thead>
            <tr>
              <th>User</th>
              <th>Role</th>
              <th>Last active</th>
              <th>Maintains</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {users.data
              .filter(user => !removed.has(user.id))
              .map(user => (
                <UserRow
                  key={user.id}
                  user={user}
                  exams={exams.data}
                  isSelf={user.username === currentUser.username}
                  onDeleted={id => setRemoved(previous => new Set(previous).add(id))}
                />
              ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
