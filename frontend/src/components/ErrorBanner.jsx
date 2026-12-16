export default function ErrorBanner({ message, onClose }) {
  if (!message) return null;
  return (
    <div className="banner error" role="alert">
      <span>{message}</span>
      {onClose && (
        <button className="banner-close" onClick={onClose} aria-label="Dismiss error">×</button>
      )}
    </div>
  );
}
