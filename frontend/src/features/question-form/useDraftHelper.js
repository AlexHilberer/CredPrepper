import useQuestionHelper from './assistant/useQuestionHelper.js';
import usePasteImage from './assistant/usePasteImage.js';

/** The assistant for the draft being edited, plus sending a picture that is pasted onto the page to it. */
export default function useDraftHelper({ onPaste, isEnabled, ...options }) {
  const helper = useQuestionHelper(options);
  usePasteImage(file => {
    onPaste?.();
    helper.send({ files: [file] });
  }, isEnabled);
  return helper;
}
