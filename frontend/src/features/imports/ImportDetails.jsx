import HelpTip from '../../shared/ui/HelpTip.jsx';
import { IMPORT_HELP } from './importHelp.js';
import { useState } from 'react';
import { analytics } from '../../shared/lib/analytics.js';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import { emptyChoice, isChoiceReady } from './examChoice.js';
import { emptyOptions, startBody, startWarning } from './startOptions.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import SectionCard from '../question-form/SectionCard.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Status from '../../shared/ui/Status.jsx';
import { AREAS_HINT, AreasField, ExamFields } from './ExamChoice.jsx';

/**
 * Step 2: which exam the questions belong to, an existing one or a new one that an admin approves
 * later (with its areas, which a PDF needs).
 */
export default function ImportDetails({ job, onStarted }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const providers = useFetch(api.providers, []);
  const [choice, setChoice] = useState(emptyChoice());
  const [options, setOptions] = useState(emptyOptions());
  const [isConfirming, setIsConfirming] = useState(false);
  const [isStarted, setIsStarted] = useState(false);
  const isPdf = job.kind === 'pdf';
  const isReady = isChoiceReady(choice, isPdf);
  const warning = startWarning(options, choice.exam);
  const send = async () => {
    analytics.trackEvent('import_started', { kind: job.kind, mode: choice.mode });
    await api.startImport(job.id, startBody(choice, options, user.is_admin));
    setIsStarted(true); // the form stays locked until the page shows the running job
    onStarted();
  };
  const startLabels = {
    label: 'Starting the import',
    success: 'Processing started. You can leave this page; it carries on in the background.',
  };
  const start = useAction(startLabels, send);

  return (
    <form
      className="import-details"
      onSubmit={event => {
        event.preventDefault();
        if (!isReady) return;
        if (user.is_admin && warning) setIsConfirming(true);
        else start.run();
      }}
    >
      <SectionCard number={1} title="Which exam are these questions for?" isDone={isChoiceReady(choice, false)}>
        <Status fetch={choice.mode === 'existing' ? exams : providers} />
        <ExamFields value={choice} onChange={setChoice} exams={exams.data} providers={providers.data} />
        {choice.mode === 'new' && !user.is_admin && (
          <p className="hint">
            An admin approves a new exam, and a new provider, before its questions are added. You can review and edit
            the questions meanwhile.
          </p>
        )}
      </SectionCard>
      {choice.mode === 'new' && (
        <SectionCard
          number={2}
          title="Areas of the exam"
          description={AREAS_HINT}
          isOptional={!isPdf}
          isDone={choice.areas.some(name => name.trim())}
        >
          <AreasField value={choice} onChange={setChoice} isRequired={isPdf} />
        </SectionCard>
      )}
      {choice.mode === 'existing' && (
        <div className="import-option-row">
          <label className="import-option">
            <input
              type="checkbox"
              checked={options.onlyNew && !options.replace}
              disabled={options.replace}
              onChange={event => setOptions({ ...options, onlyNew: event.target.checked })}
            />
            Add only the questions the exam does not have yet (skip the ones it already has)
          </label>
          <HelpTip label="add only new questions">{IMPORT_HELP.onlyNew}</HelpTip>
        </div>
      )}
      {user.is_admin && (
        <fieldset className="import-admin-options">
          <legend>Admin options</legend>
          <div className="import-option-row">
            <label className="import-option">
              <input
                type="checkbox"
                checked={options.autoApprove}
                onChange={event => setOptions({ ...options, autoApprove: event.target.checked })}
              />
              Approve every question automatically
            </label>
            <HelpTip label="automatic approval">{IMPORT_HELP.autoApprove}</HelpTip>
          </div>
          <div className="import-option-row">
            <label className="import-option">
              <input
                type="checkbox"
                checked={options.replace}
                onChange={event => setOptions({ ...options, replace: event.target.checked, onlyNew: false })}
              />
              Replace the questions of this exam
            </label>
            <HelpTip label="replacing the questions">{IMPORT_HELP.replace}</HelpTip>
          </div>
        </fieldset>
      )}
      <ErrorNote error={start.error} />
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={!isReady || start.isBusy || isStarted}>
          <Icon name="arrow-right" />
          {start.isBusy || isStarted ? 'Starting…' : 'Start processing'}
        </button>
      </div>
      {isConfirming && (
        <ConfirmDialog
          title="Start with these options?"
          message={warning}
          confirmLabel="Start processing"
          actionLabel={startLabels.label}
          successMessage={startLabels.success}
          onConfirm={send}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </form>
  );
}
