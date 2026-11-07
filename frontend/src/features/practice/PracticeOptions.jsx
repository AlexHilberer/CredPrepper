import { analytics } from '../../shared/lib/analytics.js';
import usePopover from '../../shared/hooks/usePopover.js';
import { activeOptionCount, newSeed } from './preferences.js';
import FilterMenu from './FilterMenu.jsx';
import HelpTip from '../../shared/ui/HelpTip.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Switch from '../../shared/ui/Switch.jsx';

/**
 * One menu for everything that shapes the practice list: filter, retired, verified, solutions, and
 * the two shuffles (question order, answer options).
 */
export default function PracticeOptions({
  groups,
  filters,
  retired,
  retiredCount,
  isVerifiedOnly,
  isRevealed,
  random,
  mix,
  onChange,
  onRevealChange,
}) {
  const { isOpen, toggle, container } = usePopover();
  const active = activeOptionCount({ filters, retired, isVerifiedOnly, isRevealed, random, mix });
  const shuffle = (key, isOn, isAgain = false) => {
    if (isOn && !isAgain) analytics.trackEvent(key === 'random' ? 'random_practice_started' : 'mixed_practice_started');
    onChange({ [key]: isOn ? newSeed() : '' });
  };

  return (
    <div className="practice-options" ref={container}>
      <button
        type="button"
        className={`button button-text ${active ? 'is-active' : ''}`}
        onClick={toggle}
        aria-expanded={isOpen}
        aria-haspopup="true"
      >
        <Icon name="sliders" />
        Practice settings
      </button>
      {isOpen && (
        <div className="practice-options-panel" role="group" aria-label="Practice settings">
          <h3 className="settings-title">Practice settings</h3>
          <section className="settings-group" aria-label="Which questions">
            <h4 className="settings-group-title">Which questions</h4>
            {groups?.length > 0 && (
              <div className="setting-block">
                <HelpTip label="Filter">
                  Show only questions of the chosen areas and of case studies, scenarios or standalone questions. The
                  number next to each choice is how many questions it holds.
                </HelpTip>
                <FilterMenu
                  groups={groups}
                  selected={filters}
                  onChange={(key, values) => onChange({ filters: { ...filters, [key]: values } })}
                />
              </div>
            )}
            {(retiredCount > 0 || retired !== 'hide') && (
              <div className="setting-block">
                <HelpTip label="Retired questions">
                  Retired questions are no longer valid, for example because the exam changed. They are hidden by
                  default; show them with the rest or practise only those.
                </HelpTip>
                <label className="field">
                  Retired questions
                  <select value={retired} onChange={event => onChange({ retired: event.target.value })}>
                    <option value="hide">Hide</option>
                    <option value="show">Show with the rest ({retiredCount})</option>
                    <option value="only">Only retired ({retiredCount})</option>
                  </select>
                </label>
              </div>
            )}
            <div className="setting-row">
              <Switch checked={isVerifiedOnly} onChange={verifiedOnly => onChange({ verifiedOnly })}>
                Verified only
              </Switch>
              <HelpTip label="Verified only">
                Leave out questions that no maintainer has checked yet, so they may still contain mistakes.
              </HelpTip>
            </div>
          </section>
          <section className="settings-group" aria-label="Order">
            <h4 className="settings-group-title">Order</h4>
            <div className="setting-row">
              <Switch checked={Boolean(random)} onChange={isOn => shuffle('random', isOn)}>
                Random question order
              </Switch>
              <HelpTip label="Random question order">
                Go through the questions in a random order instead of by number. The order stays the same while you
                page, until you shuffle again.
              </HelpTip>
            </div>
            {random && (
              <button
                type="button"
                className="button button-text settings-again"
                onClick={() => shuffle('random', true, true)}
              >
                <Icon name="swap" />
                Shuffle again
              </button>
            )}
            <div className="setting-row">
              <Switch checked={Boolean(mix)} onChange={isOn => shuffle('mix', isOn)}>
                Mix answer options
              </Switch>
              <HelpTip label="Mix answer options">
                Shuffle the answer options of each question where their order means nothing, so you learn the answer and
                not its position. Your answers are still saved, by the option you picked, not by its position.
              </HelpTip>
            </div>
            {mix && (
              <button
                type="button"
                className="button button-text settings-again"
                onClick={() => shuffle('mix', true, true)}
              >
                <Icon name="swap" />
                Mix again
              </button>
            )}
          </section>
          <section className="settings-group" aria-label="Answers">
            <h4 className="settings-group-title">Answers</h4>
            <div className="setting-row">
              <Switch checked={isRevealed} onChange={onRevealChange}>
                Show solutions immediately
              </Switch>
              <HelpTip label="Show solutions immediately">
                Show the correct answer and the explanation with every question without checking first.
              </HelpTip>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
