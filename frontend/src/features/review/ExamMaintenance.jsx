import { useEffect, useState } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import FlagReview from './FlagReview.jsx';
import AreasTab from './AreasTab.jsx';
import PanelsManager from './PanelsManager.jsx';
import QuestionsTab from './QuestionsTab.jsx';
import Tabs, { tabPanelProps } from '../../shared/ui/Tabs.jsx';
import { useAuth } from '../../shared/session/auth.jsx';
import useFetch from '../../shared/hooks/useFetch.js';
import PageTitle from '../../shared/ui/PageTitle.jsx';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import { migrateKind } from './browse.js';
import { REVIEW_HELP } from './reviewHelp.js';

const KINDS = [
  {
    id: 'questions',
    label: 'Questions',
    intro: 'The questions of the exams you maintain. Pick what to look at, then verify, fix, retire or delete.',
  },
  {
    id: 'flags',
    label: 'Flags',
    intro:
      'Questions users flagged as retired or wrong. Accept or deny each flag; a denial needs ' +
      'an explanation the user will see.',
  },
  {
    id: 'cases',
    label: 'Cases & scenarios',
    intro:
      'The case studies and scenarios of the exams you maintain. Correct a title or text; the ' +
      'questions that use one stay linked to it.',
  },
  {
    id: 'areas',
    label: 'Areas',
    intro:
      'Rename, add or reorder the areas of an exam you maintain. Questions keep their area ' +
      'when it is renamed; only admins can remove an area.',
  },
];

export default function ExamMaintenance() {
  const [searchParams, setSearchParams] = useSearchParams();
  const migrated = migrateKind(searchParams);
  const kind = KINDS.find(item => item.id === searchParams.get('kind'))?.id ?? 'questions';
  const exam = searchParams.get('exam') ?? '';
  const { user, refreshUser } = useAuth();
  const [notice, setNotice] = useState(useLocation().state?.notice ?? null);
  const counts = useFetch(api.reviewCounts, []);
  const current = KINDS.find(item => item.id === kind);
  const help = { ...REVIEW_HELP, areas: REVIEW_HELP.areasFor(user.is_admin) }[kind];

  useEffect(() => {
    if (migrated) setSearchParams(migrated, { replace: true });
  }, [migrated?.toString()]);

  const changed = text => {
    if (text) setNotice(text);
    refreshUser();
    counts.reload();
  };
  const showTab = (id, nextExam) => setSearchParams({ kind: id, ...(nextExam ? { exam: nextExam } : {}) });
  const tabLabel = item =>
    item.id === 'flags' && counts.data ? `${item.label} (${counts.data.kinds.flags})` : item.label;

  return (
    <>
      <PageTitle>Exam maintenance</PageTitle>
      <Tabs
        idPrefix="review"
        label="What to maintain"
        tabs={KINDS.map(item => ({ id: item.id, label: tabLabel(item) }))}
        activeId={kind}
        onChange={id => showTab(id, '')}
      />
      <div {...tabPanelProps('review', kind)}>
        <p className="editor-intro">
          {current.intro}
          <HelpTip label={current.label}>{help}</HelpTip>
        </p>
        {notice && (
          <p className="notice" role="status">
            {notice}
          </p>
        )}
        {kind === 'questions' && !migrated && <QuestionsTab onChanged={changed} />}
        {kind === 'cases' && <PanelsManager exam={exam} onExamChange={next => showTab('cases', next)} />}
        {kind === 'areas' && (
          <AreasTab exam={exam} onExamChange={next => showTab('areas', next)} onChanged={() => changed()} />
        )}
        {kind === 'flags' && (
          <FlagReview exam={exam} onExamChange={next => showTab('flags', next)} onChanged={counts.reload} />
        )}
      </div>
    </>
  );
}
