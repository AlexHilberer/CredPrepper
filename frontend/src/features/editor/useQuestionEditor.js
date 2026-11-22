import useLeaveWarning from '../../shared/hooks/useLeaveWarning.js';
import { analytics } from '../../shared/lib/usageEvents.js';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { draftToSubmission, emptyDraft, questionToDraft } from '../../domain/question/draftConvert.js';
import { saveEdit } from './saveEdit.js';
import { isDirty } from './draftDirty.js';
import { problemList } from '../question-form/editorProblems.js';
import { validateDraft } from '../question-form/draftValidate.js';
import { focusFirstProblem } from './focusField.js';
import useFetch from '../../shared/hooks/useFetch.js';

/**
 * Everything the question editor page needs: loading, the draft, validation, the save flow and the
 * unsaved-changes guard.
 */
export default function useQuestionEditor() {
  const { providerSlug, examSlug, questionId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const isFromReview = useSearchParams()[0].get('review') === '1';
  const exam = useFetch(() => api.exam(examSlug), [examSlug]);
  const knownVersion = useRef(null);
  const existing = useFetch(() => (questionId ? api.question(questionId) : Promise.resolve(null)), [questionId]);
  const [initial, setInitial] = useState(emptyDraft);
  const [draft, setDraft] = useState(emptyDraft);
  const [errors, setErrors] = useState({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [hasTriedSaving, setHasTriedSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const update = patch => setDraft(current => ({ ...current, ...patch }));
  const landingUrl = `/${providerSlug}/${examSlug}`;
  const isEditing = Boolean(questionId);
  const returnUrl =
    location.state?.from ?? (isFromReview ? '/review' : isEditing ? `${landingUrl}/questions` : landingUrl);
  const areas = exam.data?.areas.filter(area => area.id !== 'none') ?? [];
  const hasChanges = isDirty(initial, draft);
  const shouldWarn = hasChanges && !isSaved;
  const liveProblems = useMemo(() => problemList(validateDraft(draft)), [draft]);

  useEffect(() => {
    if (!existing.data) return;
    knownVersion.current = null;
    const loaded = questionToDraft(existing.data);
    setInitial(loaded);
    setDraft(loaded);
  }, [existing.data]);

  useEffect(() => {
    if (hasTriedSaving) setErrors(validateDraft(draft));
  }, [draft, hasTriedSaving]);

  useLeaveWarning(shouldWarn);

  /** `shouldProceed` runs after validation passes and can hold the save back (return false). */
  async function save({ andUnverify = false } = {}, shouldProceed = () => true) {
    const draftErrors = validateDraft(draft);
    setHasTriedSaving(true);
    setErrors(draftErrors);
    if (Object.keys(draftErrors).length) {
      focusFirstProblem(draftErrors);
      return;
    }
    if (!shouldProceed()) return;
    setIsSubmitting(true);
    try {
      if (!isEditing) {
        const question = await api.submitQuestion(examSlug, draftToSubmission(draft));
        setIsSaved(true);
        analytics.trackEvent('question_submitted', { type: draft.type });
        navigate(landingUrl, {
          state: {
            notice: `Question #${question.number} submitted. It stays unverified until a maintainer reviews it.`,
          },
        });
        return;
      }
      knownVersion.current ??= { version: existing.data?.version };
      const question = await saveEdit(api, questionId, draftToSubmission(draft), knownVersion.current, andUnverify);
      analytics.trackEvent('question_edited', { unverified: andUnverify });
      const outcome = andUnverify ? 'saved and set to unverified' : 'saved and verified';
      setIsSaved(true);
      navigate(returnUrl, { state: { notice: `Question #${question.number} ${outcome}.` } });
    } catch (submitError) {
      const submitErrors = submitError.fields ?? { form: submitError.message };
      setErrors(submitErrors);
      setIsSubmitting(false);
      focusFirstProblem(submitErrors);
    }
  }

  return {
    providerSlug,
    examSlug,
    questionId,
    isEditing,
    isFromReview,
    exam,
    existing,
    draft,
    setDraft,
    update,
    errors,
    liveProblems,
    problems: problemList(errors),
    areas,
    isSubmitting,
    isDirty: hasChanges,
    returnUrl,
    canVerify: isEditing && Boolean(existing.data?.can_verify),
    save,
    leave: () => navigate(returnUrl),
  };
}
