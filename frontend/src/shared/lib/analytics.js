/**
 * Page views and errors for Application Insights: no cookies or browser storage, no user or session
 * ids, no query strings. The SDK is loaded only when a connection string was built in.
 */

export const isEnabled = connectionString =>
  typeof connectionString === 'string' && connectionString.includes('InstrumentationKey=');

/** The page as it is reported: the path only, never the query or the fragment. */
export const pageName = location =>
  (typeof location === 'string' ? location : (location?.pathname ?? '/')).split(/[?#]/)[0] || '/';

export const SDK_CONFIG = {
  disableCookiesUsage: true,
  isStorageUseDisabled: true,
  disableAjaxTracking: true,
  disableFetchTracking: true,
  autoTrackPageVisitTime: false,
  enableAutoRouteTracking: false,
};

/** Drops the anonymous ids the SDK would add, so a report says what happened and not who it happened to. */
export function anonymize(envelope) {
  for (const tag of ['ai.user.id', 'ai.user.accountId', 'ai.user.authUserId', 'ai.session.id'])
    delete envelope.tags?.[tag];
  return true;
}

/**
 * Event properties are plain short strings and numbers (counts, kinds); anything else is dropped so
 * no text a person typed is ever sent.
 */
export function safeProperties(properties = {}) {
  return Object.fromEntries(
    Object.entries(properties).filter(
      ([, value]) =>
        (typeof value === 'number' && Number.isFinite(value)) ||
        (typeof value === 'string' && value.length <= 40 && !/\s{2,}/.test(value)),
    ),
  );
}

export function createAnalytics(connectionString, loadSdk = () => import('@microsoft/applicationinsights-web')) {
  if (!isEnabled(connectionString))
    return {
      trackPage: () => Promise.resolve(),
      trackError: () => Promise.resolve(),
      trackEvent: () => Promise.resolve(),
    };
  let client = null;
  const insights = () => {
    client ??= loadSdk()
      .then(({ ApplicationInsights }) => {
        const sdk = new ApplicationInsights({ config: { connectionString, ...SDK_CONFIG } });
        sdk.loadAppInsights();
        sdk.addTelemetryInitializer(anonymize);
        return sdk;
      })
      .catch(() => null); // Workaround: telemetry must never break the page; a blocked or failed SDK means no reports. See frontend/src/shared/lib/README.md
    return client;
  };
  return {
    trackPage: path => insights().then(sdk => sdk?.trackPageView({ name: pageName(path), uri: pageName(path) })),
    trackEvent: (name, properties) => insights().then(sdk => sdk?.trackEvent({ name }, safeProperties(properties))),
    trackError: (error, source) =>
      insights().then(sdk =>
        sdk?.trackException({
          exception: error instanceof Error ? error : new Error(String(error)),
          properties: { source },
        }),
      ),
  };
}

export const analytics = createAnalytics(import.meta.env.VITE_APPINSIGHTS_CONNECTION_STRING);
