import HelpTip from '../../shared/ui/HelpTip.jsx';
import { ADMIN_HELP } from './adminHelp.js';
import { useState } from 'react';
import Chip from '../../shared/ui/Chip.jsx';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';
import { summaryStates } from '../../domain/exam/exportOptions.js';
import StateChip from '../../domain/exam/StateChip.jsx';
import VariantTable from '../../domain/exam/VariantTable.jsx';
import AdminSection from './AdminSection.jsx';
import CollapsibleRow from './CollapsibleRow.jsx';
import useRebuildQueue from './useRebuildQueue.js';
import { finishedMessage } from './rebuildProgress.js';
import { searchExams } from '../../shared/lib/search.js';
import Icon from '../../shared/ui/Icon.jsx';
import ProgressBar from '../../shared/ui/ProgressBar.jsx';

function Summary({ variants }) {
  const states = summaryStates(variants);
  return states.length === 0 ? (
    <Chip tone="success">All up to date</Chip>
  ) : (
    states.map(([state, count]) => <StateChip key={state} state={state} count={count} />)
  );
}

function ExamExports({ exam, isBusy, onRebuild, onBuildOne }) {
  return (
    <CollapsibleRow
      isOpen={exam.variants.some(variant => variant.state === 'failed') || undefined}
      name={
        <>
          <span className="exam-code">{exam.code}</span> <span className="catalog-title">{exam.title}</span>
        </>
      }
      meta={<Summary variants={exam.variants} />}
      actions={[
        ['outdated', 'Build outdated'],
        ['all', 'Rebuild all'],
      ].map(([scope, label]) => (
        <button
          key={scope}
          type="button"
          className="card-action"
          disabled={isBusy}
          onClick={event => {
            event.preventDefault();
            onRebuild(scope, exam.slug);
          }}
        >
          <Icon name="refresh" />
          {label}
        </button>
      ))}
    >
      <VariantTable variants={exam.variants} onBuild={key => onBuildOne(exam.slug, key)} />
    </CollapsibleRow>
  );
}

function ProgressBanner({ queue, progress }) {
  if (queue) {
    return (
      <div className="rebuild-banner" role="status">
        <strong>
          Queuing exams {queue.done} of {queue.total}…
        </strong>
        <ProgressBar done={queue.done} total={queue.total} label="Queuing exams" />
      </div>
    );
  }
  if (progress.isRunning) {
    return (
      <div className="rebuild-banner" role="status">
        <strong>
          Building {progress.done} of {progress.total} PDFs…
        </strong>
        <ProgressBar done={progress.done} total={progress.total} label="Building PDFs" />
        <span className="hint">You can leave this page; the worker keeps going.</span>
      </div>
    );
  }
  return null;
}

export default function ExportsManager() {
  const [search, setSearch] = useState('');
  const [isConfirmingAll, setIsConfirmingAll] = useState(false);
  const { exams, rows, counts, queue, finished, progress, error, rebuild, buildOne } = useRebuildQueue();
  const toBuild = counts.outdated + counts.missing + counts.failed;
  const visible = search.trim()
    ? searchExams(
        rows.map(exam => ({ ...exam, provider_name: exam.provider })),
        search,
      )
    : rows;
  const isBusy = queue !== null;
  const variantTotal = rows.reduce((total, exam) => total + exam.variants.length, 0);

  return (
    <AdminSection
      title="PDF exports"
      help={<HelpTip label="PDF variants">{ADMIN_HELP.pdfs}</HelpTip>}
      search={search}
      onSearch={setSearch}
      searchLabel="Search exports"
      actions={
        <>
          <button
            type="button"
            className="button button-primary"
            onClick={() => rebuild('outdated')}
            disabled={isBusy || !toBuild}
          >
            {isBusy ? 'Queuing…' : `Build ${toBuild || 'nothing'} outdated`}
          </button>
          <button
            type="button"
            className="button button-text"
            onClick={() => setIsConfirmingAll(true)}
            disabled={isBusy}
          >
            Rebuild everything
          </button>
        </>
      }
    >
      <p className="hint">
        Everything is rebuilt every Sunday. A PDF turns outdated when a question of its exam is added, edited, verified
        or deleted. {counts.outdated} outdated, {counts.missing} not built, {counts.failed} failed, {counts.building}{' '}
        building.
      </p>
      <ProgressBanner queue={queue} progress={progress} />
      {finished && (
        <p className="notice" role="status">
          {finishedMessage(finished)}
        </p>
      )}
      <ErrorNote error={error} />
      <Status fetch={exams} />
      {exams.data &&
        visible.map(exam => (
          <ExamExports key={exam.slug} exam={exam} isBusy={isBusy} onRebuild={rebuild} onBuildOne={buildOne} />
        ))}
      {isConfirmingAll && (
        <ConfirmDialog
          title="Rebuild everything?"
          message={`Rebuild all ${variantTotal} PDFs? This keeps the worker busy for hours.`}
          confirmLabel="Rebuild everything"
          onConfirm={() => {
            rebuild('all');
          }}
          onClose={() => setIsConfirmingAll(false)}
        />
      )}
    </AdminSection>
  );
}
