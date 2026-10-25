import { useState } from 'react';
import Switch from '../Switch.jsx';
import QuestionCard from '../QuestionCard.jsx';

export default function PreviewDrawer({ question, onClose }) {
  const [isShowingAnswers, setIsShowingAnswers] = useState(true);
  return (
    <aside className="preview-drawer" aria-label="Preview">
      <div className="preview-drawer-header">
        <h2 className="panel-title">Preview</h2>
        <Switch checked={isShowingAnswers} onChange={setIsShowingAnswers}>Show answers</Switch>
        <button type="button" className="row-remove" onClick={onClose} aria-label="Close preview">×</button>
      </div>
      <QuestionCard key={`${question.type}-${isShowingAnswers}`} question={question} isRevealedByDefault={isShowingAnswers} />
    </aside>
  );
}
