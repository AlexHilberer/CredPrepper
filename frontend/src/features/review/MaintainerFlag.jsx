import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { formatDateTime, pluralize } from '../../shared/lib/format.js';
import FlagReason from '../../domain/question/FlagReason.jsx';
import FlagThread from './FlagThread.jsx';
import ReplyForm from './ReplyForm.jsx';

/** One flagger inside a review card: the appeal, the conversation so far and a box to write back. */
export default function MaintainerFlag({ flag: initial, examSlug }) {
  const [flag, setFlag] = useState(initial);
  const count = (flag.messages ?? []).length;
  return (
    <li className="flag-item">
      <div className="flag-item-head">
        <strong>{flag.username}</strong>
        <span className="hint">{formatDateTime(flag.created_at)}</span>
        <Link to={`/flags/${examSlug}/${flag.id}`} className="flag-open-link">
          Open conversation
        </Link>
      </div>
      <FlagReason flag={flag} />
      <details className="flag-conversation-fold" open={count > 0}>
        <summary>{count ? pluralize(count, 'message') : 'Write to the flagger'}</summary>
        {count > 0 && <FlagThread flag={flag} isOwner={false} skipAppeal />}
        <ReplyForm
          label={`Write to ${flag.username}`}
          send={text => api.flagMessage(examSlug, flag.id, text)}
          onSent={sent => setFlag({ ...sent, username: flag.username })}
        />
      </details>
    </li>
  );
}
