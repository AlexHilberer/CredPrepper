import { analytics } from '../analytics.js';
import usePopover from '../hooks/usePopover.js';
import { activeOptionCount, newSeed } from '../preferences.js';
import FilterMenu from './FilterMenu.jsx';
import Icon from './Icon.jsx';
import Switch from './Switch.jsx';

/** One menu for everything that shapes the practice list: filter, retired, verified, solutions, and the two shuffles (question order, answer options). */
export default function PracticeOptions({ groups, filters, retired, retiredCount, isVerifiedOnly, isRevealed, random, mix, onChange, onRevealChange }) {
  const { isOpen, toggle, container } = usePopover();
  const active = activeOptionCount({ filters, retired, isVerifiedOnly, isRevealed, random, mix });
  const shuffle = (key, isOn, isAgain = false) => {
    if (isOn && !isAgain) analytics.trackEvent(key === 'random' ? 'random_practice_started' : 'mixed_practice_started');
    onChange({ [key]: isOn ? newSeed() : '' });
  };

  return (
    <div className="practice-options" ref={container}>
      <button type="button" className={`button button-text ${active ? 'is-active' : ''}`} onClick={toggle} aria-expanded={isOpen} aria-haspopup="true">
        <Icon name="sliders" />Options{active > 0 && <span className="options-badge" aria-label={`${active} on`}>{active}</span>}
      </button>
      {isOpen && (
        <div className="practice-options-panel" role="group" aria-label="Practice options">
          {groups?.length > 0 && <FilterMenu groups={groups} selected={filters} onChange={(key, values) => onChange({ filters: { ...filters, [key]: values } })} />}
          {(retiredCount > 0 || retired !== 'hide') && (
            <label className="field">
              Retired questions
              <select value={retired} onChange={event => onChange({ retired: event.target.value })}>
                <option value="hide">Hide</option>
                <option value="show">Show with the rest ({retiredCount})</option>
                <option value="only">Only retired ({retiredCount})</option>
              </select>
            </label>
          )}
          <Switch checked={isVerifiedOnly} onChange={verifiedOnly => onChange({ verifiedOnly })}>Verified only</Switch>
          <Switch checked={isRevealed} onChange={onRevealChange}>Show solutions immediately</Switch>
          <div className="options-row">
            <Switch checked={Boolean(random)} onChange={isOn => shuffle('random', isOn)}>Random question order</Switch>
            {random && <button type="button" className="button button-text" onClick={() => shuffle('random', true, true)}><Icon name="swap" />Shuffle again</button>}
          </div>
          <div className="options-row">
            <Switch checked={Boolean(mix)} onChange={isOn => shuffle('mix', isOn)}>Mix answer options</Switch>
            {mix && <button type="button" className="button button-text" onClick={() => shuffle('mix', true, true)}><Icon name="swap" />Mix again</button>}
          </div>
        </div>
      )}
    </div>
  );
}
