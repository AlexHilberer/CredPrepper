export default function Status({ isLoading, error }) {
  if (error) return <p className="message message-error" role="alert">{error.message}</p>;
  if (isLoading) return <div className="spinner" role="status" aria-label="Loading" />;
  return null;
}
