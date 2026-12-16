export default function Spinner({ label = 'Loading…', page = false, small = false }) {
  return (
    <div className={`spinner-wrap${page ? ' page' : ''}${small ? ' small' : ''}`} role="status">
      <span className="spinner" aria-hidden="true">✦</span>
      <span>{label}</span>
    </div>
  );
}
