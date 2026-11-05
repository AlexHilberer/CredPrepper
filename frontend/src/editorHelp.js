/** The text behind the "?" next to each section of the question editor. */
export const EDITOR_HELP = {
  question:
    'The question as learners will see it. Pick the type that fits best, because the answer ' +
    'area below changes with it. Choose the exam area it belongs to: progress and exam mode ' +
    'spread questions over the areas. Write in Markdown and paste or drop screenshots straight ' +
    'into the text.',
  answers: {
    multiple_choice: 'Tick every correct choice. One tick is a normal question, several make it a "choose N" question.',
    dropdown:
      'Each dropdown has options and one correct one. Put the dropdowns one per row, inside ' +
      'code or inside a sentence by placing a placeholder where an answer goes.',
    drag_drop:
      'Items are dragged onto targets. Name targets "Step 1", "Step 2" … for an ordering ' +
      'question, and switch on reuse when one item fits several targets.',
    statements: 'Every statement is answered on its own, here with Yes or No.',
    answer_reveal:
      'For anything the other types cannot hold. It is not graded: the learner reveals your ' +
      'answer text or picture and judges themselves.',
  },
  explanation:
    'Why the answer is right, and why the others are not. It is shown after a learner checks ' +
    'an answer and printed in the PDFs with explanations. Links to the documentation are ' +
    'welcome.',
  panel:
    'A case study or scenario is background text shared by several questions, such as a ' +
    'company description and its requirements. Reuse an existing one or write a new one; ' +
    'learners read it above every question attached to it.',
};
