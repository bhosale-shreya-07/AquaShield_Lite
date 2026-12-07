export default function StatCard({
  label,
  value,
  meta,
  icon: Icon,
  variant = "teal",
  statusNode = null,
}) {
  return (
    <div className="stat-card">
      <div className="stat-card-top">
        <span className="stat-card-label">{label}</span>
        {Icon ? (
          <span className={`stat-card-icon ${variant}`}>
            <Icon size={18} />
          </span>
        ) : null}
      </div>

      <div className="stat-card-value tabular-nums">{value}</div>

      <div className="stat-card-meta">
        <span>{meta}</span>
        {statusNode}
      </div>
    </div>
  );
}
