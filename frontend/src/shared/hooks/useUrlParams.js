import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { paramValues } from '../lib/query.js';

/**
 * The query string as list state: `get`/`getAll` read a param, `update(changes)` sets params (arrays
 * repeat a key, empty values drop it) and returns to page 1 unless `page` is given. `search` is the text
 * box for the `searchKey` param: it applies on `submit`, or after `searchDelay` ms without typing.
 */
export default function useUrlParams({ searchKey = 'q', searchDelay = null } = {}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const get = key => searchParams.get(key) ?? '';
  const getAll = key => searchParams.getAll(key);

  const update = useCallback(
    (changes, options) =>
      setSearchParams(previous => {
        const next = new URLSearchParams(previous);
        for (const [key, value] of Object.entries({ page: 1, ...changes })) {
          next.delete(key);
          for (const item of paramValues(value)) if (!(key === 'page' && item === 1)) next.append(key, String(item));
        }
        return next;
      }, options),
    [setSearchParams],
  );

  const query = get(searchKey);
  const [text, setText] = useState(query);
  useEffect(() => setText(query), [query]);
  const submit = () => update({ [searchKey]: text.trim() });
  useEffect(() => {
    if (searchDelay === null || text.trim() === query) return undefined;
    const timer = setTimeout(submit, searchDelay);
    return () => clearTimeout(timer);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps

  return { searchParams, get, getAll, update, search: { text, setText, submit, query } };
}
