/** An admin card with a heading row: title (with an optional `help` tip beside it), a search box and the main buttons (`actions`). */
export default function AdminSection({ title, help, search, onSearch, searchLabel, actions, children }) {
  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className={`panel-title ${help ? 'with-tip' : ''}`}>
          {title}
          {help}
        </h2>
        <input
          className="search"
          type="search"
          placeholder="Search exams"
          value={search}
          onChange={event => onSearch(event.target.value)}
          aria-label={searchLabel}
        />
        {actions}
      </div>
      {children}
    </section>
  );
}
