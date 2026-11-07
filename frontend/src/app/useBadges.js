import { useAuth } from '../shared/session/auth.jsx';
import { readBadges } from './badges.js';

/** The review and "My flags" counts, refreshed by `refreshUser()`. */
export default function useBadges() {
  const { user, badges } = useAuth();
  return readBadges(badges, user);
}
