import { candidateQuestion } from './importStatus.js';
import QuestionCompareDialog from '../../domain/question/QuestionCompareDialog.jsx';

/** A candidate of an import next to one existing question, to see how alike they are. */
export default function CompareDialog({ item, match, onClose }) {
  return (
    <QuestionCompareDialog
      title={`Question #${item.index + 1} of the import and existing question #${match.question.number}`}
      before={candidateQuestion(item)}
      after={match.question}
      beforeTitle="From the import"
      afterTitle={`Existing question #${match.question.number}`}
      onClose={onClose}
    />
  );
}
