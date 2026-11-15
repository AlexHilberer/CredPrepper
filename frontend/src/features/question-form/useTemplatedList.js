import { insertAt, nextId, removeAt as withoutIndex, removePlaceholder, replaceAt } from '../../shared/lib/listOps.js';

/**
 * Edits a list of placeholder items (dropdown blanks, drag and drop targets) that can also sit in a
 * template as `{{id}}`: `set(patch)` changes the part of the draft in `draftKey`, `setItem` one item,
 * `add(position)` appends an item (and its placeholder at `position` when given), `removeAt` removes
 * one with its placeholder, and `templateProps` wire a `TemplateField`.
 */
export default function useTemplatedList({ draft, update, draftKey, listKey, prefix, factory }) {
  const state = draft[draftKey];
  const list = state[listKey];
  const { layout, template } = state;
  const set = patch => update({ [draftKey]: { ...state, ...patch } });

  const changeLayout = nextLayout => {
    const needsTemplate = nextLayout !== 'rows' && !template.trim();
    set({
      layout: nextLayout,
      ...(needsTemplate ? { template: list.map(item => `{{${item.id}}}`).join(' ') } : {}),
    });
  };

  const add = position => {
    const id = nextId(prefix, list);
    set({
      [listKey]: [...list, factory(id)],
      ...(position === undefined ? {} : { template: insertAt(template, position, `{{${id}}}`) }),
    });
  };

  return {
    list,
    layout,
    template,
    set,
    setItem: (index, patch) => set({ [listKey]: replaceAt(list, index, { ...list[index], ...patch }) }),
    changeLayout,
    add,
    removeAt: index =>
      set({ [listKey]: withoutIndex(list, index), template: removePlaceholder(template, list[index].id) }),
    templateProps: { layout, value: template, onChange: value => set({ template: value }), onInsert: add },
  };
}
