import { useEffect, useState } from 'react';

const SLOW_START_MS = 15000;

/** Spinner and error line for a request: pass `fetch` (a useFetch result) or `isLoading` and `error`. */
export default function Status({
  fetch,
  isLoading = fetch ? fetch.isLoading && !fetch.data : false,
  error = fetch?.error,
}) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    if (!isLoading) return setIsSlow(false);
    const timer = setTimeout(() => setIsSlow(true), SLOW_START_MS);
    return () => clearTimeout(timer);
  }, [isLoading]);

  if (error)
    return (
      <p className="message message-error" role="alert">
        {error.message}
      </p>
    );
  if (!isLoading) return null;
  return (
    <>
      <div className="spinner" role="status" aria-label="Loading" />
      {isSlow && <p className="message">Waking up the server after a quiet spell. This takes a few seconds.</p>}
    </>
  );
}
