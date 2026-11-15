/** The question as a viewer sees it: no edit, delete or verify actions. */
export const readOnlyQuestion = question => ({ ...question, can_edit: false, can_delete: false, can_verify: false });
