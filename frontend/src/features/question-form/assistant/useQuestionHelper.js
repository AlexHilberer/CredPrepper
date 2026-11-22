import { useEffect, useRef, useState } from 'react';
import { analytics } from '../../../shared/lib/usageEvents.js';
import { api } from '../../../shared/lib/api.js';
import { draftToSubmission } from '../../../domain/question/draftConvert.js';
import { applyProposal } from './helperApply.js';
import { historyForRequest, loadMessages, newId, pruneSessions, saveMessages } from './helperHistory.js';

/** An id for a question being added: new for every visit to the page, the same after a reload of it. */
export function useNewSessionId() {
  const [id] = useState(() => window.history.state?.helperSession ?? newId());
  useEffect(() => {
    if (window.history.state?.helperSession !== id) {
      window.history.replaceState({ ...window.history.state, helperSession: id }, '');
    }
  }, [id]);
  return id;
}

/**
 * The question assistant for one session (one question): the conversation kept in this browser, sending a message
 * with the pictures and the draft, applying the proposed question with an undo.
 */
export default function useQuestionHelper({ examSlug, sessionKey, draft, setDraft, context = {} }) {
  const [conversation, setConversation] = useState(() => ({
    key: sessionKey,
    messages: loadMessages(localStorage, sessionKey),
  }));
  const [undoStack, setUndoStack] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const latest = useRef({ draft, conversation, isSending, context });
  latest.current = { draft, conversation, isSending, context };

  if (conversation.key !== sessionKey) {
    setConversation({ key: sessionKey, messages: loadMessages(localStorage, sessionKey) });
    setUndoStack([]);
  }

  useEffect(() => pruneSessions(localStorage), []);
  useEffect(() => {
    if (conversation.key === sessionKey) saveMessages(localStorage, sessionKey, conversation.messages);
  }, [conversation, sessionKey]);

  const append = message => setConversation(current => ({ ...current, messages: [...current.messages, message] }));

  async function send({ text = '', files = [] }) {
    const message = text.trim();
    if (latest.current.isSending || (!message && files.length === 0)) return false;
    setIsSending(true);
    setError('');
    try {
      const images = [];
      for (const file of files) images.push((await api.uploadImage(file)).url);
      const earlier = latest.current.conversation.messages;
      append({ id: newId(), role: 'user', content: message, images });
      const answer = await api.helperTurn(examSlug, {
        message,
        images,
        draft: draftToSubmission(latest.current.draft),
        history: historyForRequest(earlier),
        ...latest.current.context,
      });
      const reply = {
        id: newId(),
        role: 'assistant',
        content: answer.reply,
        images: [],
        changed: Boolean(answer.question),
      };
      if (answer.question) {
        const before = latest.current.draft;
        setUndoStack(stack => [...stack, { id: reply.id, draft: before }]);
        setDraft(applyProposal(before, answer.question));
      }
      append(reply);
      analytics.trackEvent('helper_turn', {
        pictures: images.length,
        changed: Boolean(answer.question),
        tokens: answer.tokens ?? 0,
      });
      return true;
    } catch (failure) {
      setError(failure.message);
      return false;
    } finally {
      setIsSending(false);
    }
  }

  /** Puts the draft back as it was before the assistant's last change. */
  function undo() {
    const last = undoStack.at(-1);
    if (!last) return;
    setDraft(last.draft);
    setUndoStack(stack => stack.slice(0, -1));
    setConversation(current => ({
      ...current,
      messages: current.messages.map(item => (item.id === last.id ? { ...item, changed: false, undone: true } : item)),
    }));
  }

  function clear() {
    setConversation(current => ({ ...current, messages: [] }));
    setUndoStack([]);
    setError('');
  }

  return {
    messages: conversation.messages,
    isSending,
    error,
    send,
    undo,
    clear,
    undoableId: undoStack.at(-1)?.id ?? null,
  };
}
