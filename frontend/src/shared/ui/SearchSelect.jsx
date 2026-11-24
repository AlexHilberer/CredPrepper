import { useEffect, useMemo, useRef, useState } from 'react';
import usePopover from '../hooks/usePopover.js';
import Icon from './Icon.jsx';
import {
  MIN_SEARCHABLE,
  canSelectAll,
  filterOptions,
  groupOptions,
  isChecked,
  moveActive,
  selectAll,
  summarize,
  toggleValue,
} from '../lib/selection.js';

function Row({ option, multiple, checked, onPick, index, isActive }) {
  const body = (
    <>
      <span className="filter-label">
        {option.label}
        {option.hint && <small className="search-select-hint">{option.hint}</small>}
      </span>
      {option.count != null && <span className="filter-count">{option.count}</span>}
    </>
  );
  if (!multiple) {
    return (
      <button
        type="button"
        role="radio"
        aria-checked={checked}
        className={`filter-option search-select-row ${checked ? 'is-checked' : ''} ${isActive ? 'is-active' : ''}`}
        data-index={index}
        disabled={option.disabled}
        onClick={onPick}
      >
        {body}
      </button>
    );
  }
  return (
    <label className={`filter-option search-select-row ${isActive ? 'is-active' : ''}`} data-index={index}>
      <input type="checkbox" checked={checked} disabled={option.disabled} onChange={onPick} />
      {body}
    </label>
  );
}

/**
 * A button with a summary that opens a searchable list of options, as checkboxes (`multiple`) or single-choice
 * rows. With `emptyMeansAll` an empty array is "no restriction" and shows every option checked.
 */
export default function SearchSelect({
  label,
  options,
  value,
  onChange,
  multiple = false,
  allLabel,
  emptyMeansAll = true,
  summaryUnit,
  placeholder,
  searchable,
  showLabel = true,
  disabled = false,
  isLoading = false,
  className = '',
}) {
  const { isOpen, toggle, close, container } = usePopover();
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(-1);
  const byKeyboard = useRef(false);
  const values = useMemo(() => options.map(option => option.value), [options]);
  const hasSearch = searchable ?? options.length >= MIN_SEARCHABLE;
  const visible = useMemo(() => filterOptions(options, query), [options, query]);
  const selected = multiple ? value : [];
  const summary = summarize({ options, value, multiple, allLabel, emptyMeansAll, summaryUnit, placeholder });
  const isRestricted = multiple ? value.length > 0 : Boolean(value);

  useEffect(() => {
    if (!isOpen) return;
    container.current?.querySelector('.search-select-panel :is(input, button)')?.focus();
  }, [isOpen, container]);

  function open() {
    setQuery('');
    setActive(-1);
    toggle();
  }

  function pick(option) {
    if (multiple) return onChange(toggleValue(selected, option.value, values, emptyMeansAll));
    onChange(option.value);
    close();
  }

  const showClearRow = !multiple && allLabel && !query.trim();
  const rows = [
    ...(showClearRow ? [{ value: '', label: allLabel }] : []),
    ...groupOptions(visible).flatMap(item => item.options),
  ];

  // The arrow keys move through the rows while the focus follows; back above the first row is the search field.
  useEffect(() => {
    if (!isOpen || !byKeyboard.current) return;
    const panel = container.current?.querySelector('.search-select-panel');
    const target =
      active < 0 ? panel?.querySelector('input[type=search]') : panel?.querySelector(`[data-index="${active}"]`);
    const focusable = target?.matches('input, button') ? target : target?.querySelector('input, button');
    focusable?.focus();
    target?.scrollIntoView?.({ block: 'nearest' });
  }, [active, isOpen, container]);

  function handleKey(event) {
    const inSearch = event.target.matches('input[type=search]');
    const isMove = ['ArrowDown', 'ArrowUp'].includes(event.key) || (['Home', 'End'].includes(event.key) && !inSearch);
    if (isMove) {
      event.preventDefault();
      byKeyboard.current = true;
      setActive(current => moveActive(current, event.key, rows.length, hasSearch));
    } else if (event.key === 'Enter' && rows[active] && (inSearch || event.target.matches('input[type=checkbox]'))) {
      event.preventDefault();
      pick(rows[active]);
    }
  }

  return (
    <div className={`field search-select ${className}`} ref={container}>
      {showLabel && <span className="search-select-caption">{label}</span>}
      <div className="filter-menu search-select-wrap">
        <button
          type="button"
          className={`filter-button search-select-trigger ${isRestricted ? 'is-active' : ''}`}
          onClick={open}
          disabled={disabled}
          aria-expanded={isOpen}
          aria-haspopup="dialog"
          aria-label={`${label}: ${summary}`}
        >
          <span className="search-select-summary">{summary}</span>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 10l5 5 5-5z" />
          </svg>
        </button>
        {!multiple && allLabel && value && !disabled && (
          <button
            type="button"
            className="search-select-clear"
            aria-label={`Clear ${label}`}
            title={`Clear: ${allLabel}`}
            onClick={() => onChange('')}
          >
            <Icon name="close" />
          </button>
        )}
        {isOpen && (
          <div className="filter-panel search-select-panel" role="dialog" aria-label={label} onKeyDown={handleKey}>
            {hasSearch && (
              <input
                className="editor-input"
                type="search"
                value={query}
                onChange={event => {
                  byKeyboard.current = false;
                  setQuery(event.target.value);
                  setActive(event.target.value.trim() ? 0 : -1);
                }}
                placeholder="Search"
                aria-label={`Search ${label}`}
              />
            )}
            {multiple && (
              <div className="search-select-actions">
                <button
                  type="button"
                  className="link-button"
                  disabled={!canSelectAll(selected, values, emptyMeansAll)}
                  onClick={() => onChange(selectAll(values, emptyMeansAll))}
                >
                  Select all
                </button>
                {!emptyMeansAll && (
                  <button
                    type="button"
                    className="link-button"
                    disabled={value.length === 0}
                    onClick={() => onChange([])}
                  >
                    Clear
                  </button>
                )}
              </div>
            )}
            <div className="search-select-list" role={multiple ? 'group' : 'radiogroup'} aria-label={label}>
              {showClearRow && (
                <Row
                  option={rows[0]}
                  multiple={false}
                  checked={!value}
                  index={0}
                  isActive={active === 0}
                  onPick={() => pick(rows[0])}
                />
              )}
              {isLoading && <p className="hint">Loading…</p>}
              {groupOptions(visible).map(({ group, options: members }) => (
                <div key={group} className="search-select-group">
                  {group && <div className="search-select-heading">{group}</div>}
                  {members.map(option => (
                    <Row
                      key={option.value}
                      option={option}
                      multiple={multiple}
                      checked={multiple ? isChecked(selected, option.value, emptyMeansAll) : option.value === value}
                      index={rows.indexOf(option)}
                      isActive={rows.indexOf(option) === active}
                      onPick={() => pick(option)}
                    />
                  ))}
                </div>
              ))}
              {!isLoading && visible.length === 0 && <p className="hint">Nothing matches</p>}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
