import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useFetch from '../../shared/hooks/useFetch.js';
import FlagDialog from './FlagDialog.jsx';

/**
 * The person's own flags of one exam and the dialog to flag a question. `cardProps(question)` gives a
 * `QuestionCard` its `myFlags` and `onFlag`; render `dialog` once on the page.
 */
export default function useQuestionFlags(examSlug) {
  const myFlags = useFetch(() => api.myFlags({ exam: examSlug }), [examSlug]);
  const [flagging, setFlagging] = useState(null);

  return {
    cardProps: question => ({
      myFlags: myFlags.data?.results.filter(flag => flag.number === question.number),
      onFlag: () => setFlagging(question),
    }),
    dialog: flagging && (
      <FlagDialog
        question={flagging}
        openKinds={(myFlags.data?.results ?? [])
          .filter(flag => flag.number === flagging.number && flag.status === 'open')
          .map(flag => flag.kind)}
        onClose={() => setFlagging(null)}
        onFlagged={() => {
          setFlagging(null);
          myFlags.reload();
        }}
      />
    ),
  };
}
