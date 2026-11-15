import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { withId, withoutId } from '../lib/optimistic.js';
import { parsePage } from '../lib/pagination.js';
import useClampedPage from './useClampedPage.js';
import useFetch from './useFetch.js';

/**
 * A server-paged list whose state lives in the query string. `load({ get, getAll, page })` reads the
 * page; `update(changes)` sets params (arrays repeat a key, empty values drop it) and returns to page 1
 * unless `page` is given. `hide(id)` takes an item off the list at once and `restore(id)` brings it back;
 * the page is read again when every item on it was hidden. `search` is the text box for the `q` param:
 * it applies on `submit`, or after `searchDelay` ms without typing.
 */
export default function usePagedList({ load, pageSize = 10, searchKey = 'q', searchDelay = null }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const page = parsePage(searchParams.get('page'));
  const get = key => searchParams.get(key) ?? '';
  const getAll = key => searchParams.getAll(key);
  const found = useFetch(() => load({ get, getAll, page }), [searchParams.toString()]);

  const update = useCallback(
    (changes, options) =>
      setSearchParams(previous => {
        const next = new URLSearchParams(previous);
        for (const [key, value] of Object.entries({ page: 1, ...changes })) {
          next.delete(key);
          for (const item of [].concat(value ?? []))
            if (item !== '' && !(key === 'page' && item === 1)) next.append(key, String(item));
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

  const [hidden, setHidden] = useState(() => new Set());
  const results = found.data?.results ?? [];
  useEffect(() => setHidden(new Set()), [found.data]);
  useEffect(() => {
    if (results.length > 0 && hidden.size >= results.length) found.reload();
  }, [hidden]); // eslint-disable-line react-hooks/exhaustive-deps
  const hide = id => setHidden(previous => withId(previous, id));
  const restore = id => {
    setHidden(previous => withoutId(previous, id));
    found.reload();
  };

  const pageCount = Math.max(1, Math.ceil((found.data?.count ?? 0) / pageSize));
  useClampedPage({
    page,
    pageCount,
    isLoaded: Boolean(found.data),
    goTo: next => update({ page: next }, { replace: true }),
  });

  return {
    ...found,
    get,
    getAll,
    update,
    page,
    pageCount,
    items: results.filter(item => !hidden.has(item.id)),
    remaining: found.data ? found.data.count - hidden.size : 0,
    hiddenCount: hidden.size,
    hide,
    restore,
    search: { text, setText, submit, query },
  };
}
