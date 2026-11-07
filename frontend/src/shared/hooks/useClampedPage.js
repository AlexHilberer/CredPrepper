import { useEffect } from 'react';
import { clampPage } from '../lib/pagination.js';

/** Calls `goTo` with the last page once the data shows the current page is past the end. */
export default function useClampedPage({ page, pageCount, isLoaded, goTo }) {
  useEffect(() => {
    if (isLoaded && clampPage(page, pageCount) !== page) goTo(clampPage(page, pageCount));
  }, [isLoaded, page, pageCount]);
}
