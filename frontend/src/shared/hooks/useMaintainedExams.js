import { useMemo } from 'react';
import { api } from '../lib/api.js';
import { useAuth } from '../session/auth.jsx';
import useFetch from './useFetch.js';
import { maintainedExams } from './maintained.js';

/** `mine`: the exams the person maintains (admins: all), narrowed by `filter` (pass a stable function). */
export default function useMaintainedExams({ filter } = {}) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(() => maintainedExams(exams.data ?? [], user, filter), [exams.data, user, filter]);
  return {
    mine,
    all: exams.data ?? [],
    isLoading: exams.isLoading && !exams.data,
    error: exams.error,
    isLoaded: Boolean(exams.data),
  };
}
