export const loadingState = previous => ({ ...previous, error: null, isLoading: true });

export const succeededState = data => ({ data, error: null, isLoading: false });

/** A failed refresh keeps the last good data, so lists stay on screen and polling can try again. */
export const failedState = (previous, error) => ({ data: previous.data, error, isLoading: false });
