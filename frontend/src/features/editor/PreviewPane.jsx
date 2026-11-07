import { useState } from 'react';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import Switch from '../../shared/ui/Switch.jsx';

/** The draft as users will see it. */
export default function PreviewPane({ question }) {
  const [isShowingAnswers, setIsShowingAnswers] = useState(true);
  return (
    <div className="preview-pane">
      <Switch checked={isShowingAnswers} onChange={setIsShowingAnswers}>
        Show answers
      </Switch>
      <QuestionCard
        key={`${question.type}-${isShowingAnswers}`}
        question={question}
        isRevealedByDefault={isShowingAnswers}
        isExplanationOpen
      />
    </div>
  );
}
