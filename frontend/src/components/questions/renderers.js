import AnswerReveal from './AnswerReveal.jsx';
import DragDrop from './DragDrop.jsx';
import Dropdown from './Dropdown.jsx';
import MultipleChoice from './MultipleChoice.jsx';
import Statements from './Statements.jsx';

export const RENDERERS = {
  multiple_choice: MultipleChoice,
  dropdown: Dropdown,
  drag_drop: DragDrop,
  statements: Statements,
  answer_reveal: AnswerReveal,
};
