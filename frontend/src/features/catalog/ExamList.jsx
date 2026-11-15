import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import Breadcrumbs from '../../shared/ui/Breadcrumbs.jsx';
import Notice from '../../shared/ui/Notice.jsx';
import ConfirmDeleteDialog from '../../domain/exam/ConfirmDeleteDialog.jsx';
import NewExamDialog from '../../domain/exam/NewExamDialog.jsx';
import LevelAccordions from './LevelAccordions.jsx';
import ProviderLogo from './ProviderLogo.jsx';
import { groupByLevel } from './levels.js';
import { searchExams } from '../../shared/lib/search.js';
import Status from '../../shared/ui/Status.jsx';
import useFetch from '../../shared/hooks/useFetch.js';
import useIsStale from '../../shared/hooks/useIsStale.js';

export default function ExamList() {
  const { providerSlug } = useParams();
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null);
  const providers = useFetch(api.providers, []);
  const knownProvider = providers.data?.find(item => item.slug === providerSlug);
  const provider = knownProvider ?? { slug: providerSlug, name: providerSlug };
  const examsFetch = useFetch(() => api.exams(providerSlug), [providerSlug]);
  const isSwitching = useIsStale(examsFetch.data, providerSlug);
  const exams = isSwitching ? null : examsFetch.data;
  const [search, setSearch] = useState('');
  const matchingExams = exams && searchExams(exams, search);
  const groups = matchingExams && groupByLevel(matchingExams, knownProvider?.levels);

  return (
    <>
      <Breadcrumbs providerSlug={providerSlug} />
      <div className="page-heading">
        <div className="provider-heading">
          <ProviderLogo provider={provider} />
          <h1 className="capitalize">{provider.name} exams</h1>
          {user.is_admin && knownProvider && (
            <button
              type="button"
              className="icon-button"
              onClick={() => setDialog('create')}
              aria-label="New exam"
              title="New exam"
            >
              +
            </button>
          )}
          {user.is_admin && knownProvider && (
            <button
              type="button"
              className="icon-button is-danger"
              onClick={() => setDialog('delete')}
              aria-label="Delete provider"
              title="Delete provider"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path fill="currentColor" d="M9 3h6l1 2h4v2H4V5h4l1-2zm-3 6h12l-1 12H7L6 9z" />
              </svg>
            </button>
          )}
        </div>
        <input
          className="search"
          type="search"
          placeholder="Search exams"
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search exams"
        />
      </div>
      <Notice />
      <Status isLoading={(examsFetch.isLoading && !examsFetch.data) || isSwitching} error={examsFetch.error} />
      {matchingExams && (
        <>
          {groups.length > 0 && (
            <LevelAccordions
              key={`${providerSlug}-${Boolean(knownProvider)}`}
              groups={groups}
              providerSlug={providerSlug}
              isSearching={Boolean(search.trim())}
            />
          )}
          {matchingExams.length === 0 && (
            <p className="message">{search ? `No exams match “${search}”.` : 'No exams yet.'}</p>
          )}
        </>
      )}
      {dialog === 'delete' && (
        <ConfirmDeleteDialog
          title={`Delete ${provider.name}?`}
          confirmText={provider.name}
          warning="It is hidden for everyone, with all its exams and their questions. Only continue if the provider should be gone."
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await api.deleteProvider(providerSlug);
            refreshUser();
            navigate('/', { state: { notice: `${provider.name} deleted.` } });
          }}
        >
          <p>
            This hides <strong>{provider.name}</strong> with its {provider.exam_count} exams and{' '}
            {provider.question_count} questions.
          </p>
        </ConfirmDeleteDialog>
      )}
      {dialog === 'create' && (
        <NewExamDialog
          provider={provider}
          onClose={() => setDialog(null)}
          onCreated={exam => navigate(`/${providerSlug}/${exam.slug}`)}
        />
      )}
    </>
  );
}
