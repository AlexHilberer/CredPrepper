import { useEffect, useState } from 'react';

export default function useFetch(load, dependencies) {
  const [state, setState] = useState({ data: null, error: null, isLoading: true });
  useEffect(() => {
    let isCurrent = true;
    setState(previous => ({ ...previous, error: null, isLoading: true }));
    load()
      .then(data => isCurrent && setState({ data, error: null, isLoading: false }))
      .catch(error => isCurrent && setState({ data: null, error, isLoading: false }));
    return () => { isCurrent = false; };
  }, dependencies);
  return state;
}
