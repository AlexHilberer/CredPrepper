/** An admin card with a heading row: title, an optional search box and the main buttons (`actions`). */
export default function AdminSection({ title, search, onSearch, searchLabel, actions, children }) {
  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">{title}</h2>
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
