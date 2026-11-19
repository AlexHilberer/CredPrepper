/** The loading screen may go once the sign-in has settled and, on the start page, its data has arrived. */
export const loaderReady = ({ isSettled, pathname, startDataReady }) =>
  isSettled && (pathname !== '/' || startDataReady);
