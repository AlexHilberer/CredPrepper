import { useSearchParams } from 'react-router-dom';
import { ADMIN_TABS, tabFromParams } from '../../adminTabs.js';
import Tabs, { tabPanelProps } from '../../components/Tabs.jsx';
import useCounter from '../../hooks/useCounter.js';
import ActivityLog from './ActivityLog.jsx';
import AreasManager from './AreasManager.jsx';
import CatalogManager from './CatalogManager.jsx';
import DeletedItems from './DeletedItems.jsx';
import ExportsManager from './ExportsManager.jsx';
import Overview from './Overview.jsx';
import UsersTable from './UsersTable.jsx';
import PageTitle from '../../components/PageTitle.jsx';

export default function Admin() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [version, changed] = useCounter();
  const tab = tabFromParams(searchParams);

  return (
    <>
      <PageTitle>Admin</PageTitle>
      <p className="editor-intro">How the question banks are growing, and who can do what.</p>
      <Tabs
        idPrefix="admin"
        label="Admin sections"
        tabs={ADMIN_TABS}
        activeId={tab}
        onChange={id => setSearchParams(id === ADMIN_TABS[0].id ? {} : { tab: id })}
      />
      <div {...tabPanelProps('admin', tab)}>
        {tab === 'overview' && <Overview version={version} />}
        {tab === 'activity' && <ActivityLog />}
        {tab === 'catalog' && (
          <>
            <CatalogManager onChanged={changed} />
            <AreasManager onChanged={changed} />
          </>
        )}
        {tab === 'pdfs' && <ExportsManager />}
        {tab === 'users' && <UsersTable examsVersion={version} />}
        {tab === 'deleted' && <DeletedItems onChanged={changed} />}
      </div>
    </>
  );
}
