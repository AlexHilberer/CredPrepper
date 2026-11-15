/** The values of one query parameter as a list: an array is each of its items; '', null, undefined and false are dropped. */
export const paramValues = value => [].concat(value ?? []).filter(item => item !== '' && item !== false);

/** `?a=1&b=2` for `params` (arrays repeat the key; '', null, undefined and false are skipped), or '' when nothing is left. */
export function queryString(params) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) for (const item of paramValues(value)) query.append(key, item);
  const text = query.toString();
  return text ? `?${text}` : '';
}
