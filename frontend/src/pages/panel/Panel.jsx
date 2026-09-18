import { useState } from 'react';
import ExamForm from './ExamForm.jsx';
import ProviderForm from './ProviderForm.jsx';
import UsersTable from './UsersTable.jsx';

export default function Panel() {
  const [providersVersion, setProvidersVersion] = useState(0);
  const [examsVersion, setExamsVersion] = useState(0);
  return (
    <>
      <h1>panel</h1>
      <p className="editor-intro">Create providers and exams, and decide who maintains what.</p>
      <div className="panel-grid">
        <ProviderForm onCreated={() => setProvidersVersion(version => version + 1)} />
        <ExamForm providersVersion={providersVersion} onCreated={() => setExamsVersion(version => version + 1)} />
      </div>
      <UsersTable examsVersion={examsVersion} />
    </>
  );
}
