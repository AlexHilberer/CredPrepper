import { useState } from 'react';
import QuestionCard from '../QuestionCard.jsx';

export default function PreviewDrawer({ question, onClose }) {
  const [isShowingAnswers, setIsShowingAnswers] = useState(true);
  return (
    <aside className="preview-drawer" aria-label="Preview">
      <div className="preview-drawer-header">
        <h2 className="panel-title">Preview</h2>
        <label className="switch">
          <input type="checkbox" checked={isShowingAnswers} onChange={event => setIsShowingAnswers(event.target.checked)} />
          <span className="switch-track" aria-hidden="true" />
          show answers
        </label>
        <button type="button" className="row-remove" onClick={onClose} aria-label="Close preview">×</button>
      </div>
      <QuestionCard key={`${question.type}-${isShowingAnswers}`} question={question} isRevealedByDefault={isShowingAnswers} />
    </aside>
  );
}
