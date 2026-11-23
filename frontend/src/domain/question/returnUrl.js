/** The address of the page the person is on, asking it to scroll to question `number`; the editor returns there. */
export function returnUrl(location, number) {
  const params = new URLSearchParams(location.search);
  params.set('focus', number);
  return `${location.pathname}?${params}`;
}
