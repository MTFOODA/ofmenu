/**
 * src/components/StatusBadge.jsx + DataTable.jsx
 * Small shared UI pieces styled with the existing classes
 * (.status-pill.<STATUS> from admin.css, .admin-table from admin.css).
 */
import { useI18n } from '../context/I18nContext.jsx';

export const STATUS_LABEL_KEYS = {
  PENDING: 'shared.pending',
  ACCEPTED: 'shared.accepted',
  PREPARING: 'shared.preparing',
  READY: 'shared.ready',
  COMPLETED: 'shared.completed',
  CANCELLED: 'shared.cancelled'
};

export function StatusBadge({ status }) {
  const { t } = useI18n();
  const label = t(STATUS_LABEL_KEYS[status] || status) || status;
  return <span className={`status-pill ${status}`}>{label}</span>;
}

export function Pill({ value, variant }) {
  return <span className={`status-pill ${variant || ''}`}>{value}</span>;
}

/** Wrap legacy admin-table markup. columns/rows are simple {key,label} + render. */
export function DataTable({ columns, rows, emptyMessage, loading, rowKey = (r) => r.id }) {
  const { t } = useI18n();
  return (
    <div className="admin-table-wrap">
      <table className="admin-table">
        <thead>
          <tr>
            {columns.map((c) => <th key={c.key}>{c.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {loading ? (
            <tr><td colSpan={columns.length}><div className="loading-state"><span className="spinner" /> {t('shared.loading')}</div></td></tr>
          ) : !rows || rows.length === 0 ? (
            <tr><td colSpan={columns.length}><div className="empty-state">{emptyMessage || t('shared.no_data')}</div></td></tr>
          ) : (
            rows.map((row) => (
              <tr key={rowKey(row)}>
                {columns.map((c) => (
                  <td key={c.key}>{c.render ? c.render(row) : (row[c.key] ?? '—')}</td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
