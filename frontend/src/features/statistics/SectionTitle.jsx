import Icon from '../../shared/ui/Icon.jsx';

/** A panel heading with an icon in front. */
export default function SectionTitle({ icon, children }) {
  return (
    <h2 className="panel-title with-icon">
      <Icon name={icon} />
      {children}
    </h2>
  );
}
