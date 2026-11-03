import Tabs, { tabPanelProps } from '../Tabs.jsx';
import PreviewPane from './PreviewPane.jsx';
import SimilarPanel from './SimilarPanel.jsx';

/** Side panel with the similar-question check and the live preview. */
export default function EditorRail({ similar, question, examCode, tab, onTab }) {
  const count = similar.status === 'ready' ? similar.results.length : null;
  const tabs = [
    { id: 'similar', label: <>Compare{count !== null && <span className={`chip ${count > 0 ? 'chip-warning' : ''}`}>{count}</span>}</> },
    { id: 'preview', label: 'Preview' },
  ];
  return (
    <div className="editor-rail-content">
      <Tabs idPrefix="editor-rail" label="Side panel" tabs={tabs} activeId={tab} onChange={onTab} />
      <div {...tabPanelProps('editor-rail', tab)}>
        {tab === 'similar' ? <SimilarPanel similar={similar} examCode={examCode} draft={question} /> : <PreviewPane question={question} />}
      </div>
    </div>
  );
}
