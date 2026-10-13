import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ADMIN_TABS, tabFromParams } from '../../adminTabs.js';
import AreasManager from './AreasManager.jsx';
import CatalogManager from './CatalogManager.jsx';
import DeletedItems from './DeletedItems.jsx';
import ExportsManager from './ExportsManager.jsx';
import QuestionProblems from './QuestionProblems.jsx';
import Overview from './Overview.jsx';
import UsersTable from './UsersTable.jsx';

export default function Admin() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [version, setVersion] = useState(0);
  const tab = tabFromParams(searchParams);
  const changed = () => setVersion(current => current + 1);

  return (
    <>
      <h1 className="page-title">Admin</h1>
      <p className="editor-intro">How the question banks are growing, and who can do what.</p>
      <div className="segmented review-tabs" role="tablist" aria-label="Admin sections">
        {ADMIN_TABS.map(item => (
          <button key={item.id} type="button" role="tab" aria-selected={item.id === tab} className={item.id === tab ? 'is-active' : ''} onClick={() => setSearchParams(item.id === ADMIN_TABS[0].id ? {} : { tab: item.id })}>
            {item.label}
          </button>
        ))}
      </div>
      {tab === 'overview' && <Overview version={version} />}
      {tab === 'catalog' && (
        <>
          <CatalogManager onChanged={changed} />
          <AreasManager onChanged={changed} />
        </>
      )}
      {tab === 'questions' && <QuestionProblems />}
      {tab === 'pdfs' && <ExportsManager />}
      {tab === 'users' && <UsersTable examsVersion={version} />}
      {tab === 'deleted' && <DeletedItems onChanged={changed} />}
    </>
  );
}
