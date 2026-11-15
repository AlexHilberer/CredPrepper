import AnswerSelect from './AnswerSelect.jsx';
import AnswerRows from './AnswerRows.jsx';
import Template from './Template.jsx';

export default function Dropdown({ question, response, onChange, isRevealed }) {
  const { blanks, template, templateMode } = question.payload;
  const blanksById = Object.fromEntries(blanks.map(blank => [blank.id, blank]));

  const renderBlank = (blank, index) => (
    <AnswerSelect
      options={blank.options}
      value={response[blank.id]}
      answer={blank.answer}
      isRevealed={isRevealed}
      label={blank.label || `Answer ${index + 1}`}
      onChange={value => onChange({ ...response, [blank.id]: value })}
    />
  );

  if (template) {
    return (
      <Template
        template={template}
        mode={templateMode}
        renderBlank={id => blanksById[id] && renderBlank(blanksById[id], blanks.indexOf(blanksById[id]))}
      />
    );
  }
  return (
    <AnswerRows
      rows={blanks.map((blank, index) => ({
        key: blank.id,
        label: blank.label || `Answer ${index + 1}`,
        control: renderBlank(blank, index),
      }))}
    />
  );
}
