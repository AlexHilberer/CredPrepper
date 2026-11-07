import { questionToDraft } from '../../../domain/question/draftConvert.js';

const EMPTY_PAYLOAD = {
  choices: [],
  answers: [],
  blanks: [],
  statements: [],
  columns: [],
  slots: [],
  items: [],
  template: '',
  templateMode: '',
  reuse: false,
};

/** The draft with the assistant's proposed question in it; the case study or scenario and, without a new area, the area stay. */
export function applyProposal(draft, question) {
  const proposed = questionToDraft({ ...question, payload: { ...EMPTY_PAYLOAD, ...question.payload }, panel: null });
  return {
    ...proposed,
    areaId: question.area_id ? String(question.area_id) : draft.areaId,
    panelMode: draft.panelMode,
    panelId: draft.panelId,
    newPanel: draft.newPanel,
  };
}
