import { compareCue } from '../../similarity.js';
import Tabs, { tabPanelProps } from '../Tabs.jsx';
import HelperPanel from './HelperPanel.jsx';
import PreviewPane from './PreviewPane.jsx';
import SimilarPanel from './SimilarPanel.jsx';

/** Side panel with the similar-question check and the live preview. */
export default function EditorRail({ similar, question, examCode, tab, onTab, helper }) {
  const { count, level } = compareCue(similar);
  const tabs = [
    { id: 'preview', label: 'Preview' },
    {
      id: 'similar',
      label: (
        <>
          Compare
          {count !== null && (
            <span className={`chip ${level === 'strong' ? 'chip-danger is-alert' : count > 0 ? 'chip-warning' : ''}`}>
              {count}
            </span>
          )}
        </>
      ),
    },
    { id: 'assistant', label: 'Assistant' },
  ];
  return (
    <div className="editor-rail-content">
      <Tabs idPrefix="editor-rail" label="Side panel" tabs={tabs} activeId={tab} onChange={onTab} />
      <div {...tabPanelProps('editor-rail', tab)}>
        {tab === 'similar' && <SimilarPanel similar={similar} examCode={examCode} draft={question} />}
        {tab === 'assistant' && <HelperPanel helper={helper} />}
        {tab !== 'similar' && tab !== 'assistant' && <PreviewPane question={question} />}
      </div>
    </div>
  );
}
