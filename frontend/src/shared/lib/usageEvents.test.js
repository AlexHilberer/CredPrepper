import { describe, expect, it, vi } from 'vitest';
import { anonymize, createAnalytics, isEnabled, pageName, safeProperties, SDK_CONFIG } from './usageEvents.js';

const CONNECTION = 'InstrumentationKey=abc;IngestionEndpoint=https://westeurope-5.in.applicationinsights.azure.com/';

function fakeSdk() {
  const calls = { config: null, page: [], events: [], exception: [], initializers: [], loaded: 0 };
  class ApplicationInsights {
    constructor({ config }) {
      calls.config = config;
    }
    loadAppInsights() {
      calls.loaded += 1;
    }
    addTelemetryInitializer(initializer) {
      calls.initializers.push(initializer);
    }
    trackPageView(view) {
      calls.page.push(view);
    }
    trackException(report) {
      calls.exception.push(report);
    }
    trackEvent(event, properties) {
      calls.events.push([event, properties]);
    }
  }
  return { calls, load: vi.fn(() => Promise.resolve({ ApplicationInsights })) };
}

describe('configuration', () => {
  it('needs a connection string with a key', () => {
    expect(isEnabled(CONNECTION)).toBe(true);
    for (const value of [undefined, '', 'nope', null, 42]) expect(isEnabled(value)).toBe(false);
  });
  it('turns off cookies, storage and request tracking', () => {
    expect(SDK_CONFIG).toMatchObject({
      disableCookiesUsage: true,
      isStorageUseDisabled: true,
      disableAjaxTracking: true,
      disableFetchTracking: true,
      enableAutoRouteTracking: false,
    });
  });
  it('reports the path without query or fragment', () => {
    expect(pageName('/microsoft/az-104/questions?page=3&area=1#top')).toBe('/microsoft/az-104/questions');
    expect(pageName({ pathname: '/review', search: '?kind=flags' })).toBe('/review');
    expect(pageName(undefined)).toBe('/');
    expect(pageName('?x=1')).toBe('/');
  });
  it('removes the ids of the user and the session', () => {
    const envelope = {
      tags: { 'ai.user.id': 'u', 'ai.session.id': 's', 'ai.user.authUserId': 'a', 'ai.cloud.role': 'web' },
    };
    expect(anonymize(envelope)).toBe(true);
    expect(envelope.tags).toEqual({ 'ai.cloud.role': 'web' });
  });
});

describe('createAnalytics', () => {
  it('does nothing and loads nothing without a connection string', async () => {
    const sdk = fakeSdk();
    const analytics = createAnalytics('', sdk.load);
    await analytics.trackPage('/');
    await analytics.trackError(new Error('x'), 'react');
    expect(sdk.load).not.toHaveBeenCalled();
  });
  it('loads the SDK once, on the first report, with the safe configuration', async () => {
    const sdk = fakeSdk();
    const analytics = createAnalytics(CONNECTION, sdk.load);
    expect(sdk.load).not.toHaveBeenCalled();
    await analytics.trackPage('/review?kind=flags');
    await analytics.trackPage('/admin');
    expect(sdk.load).toHaveBeenCalledTimes(1);
    expect(sdk.calls.loaded).toBe(1);
    expect(sdk.calls.config).toMatchObject({ connectionString: CONNECTION, disableCookiesUsage: true });
    expect(sdk.calls.page.map(view => view.name)).toEqual(['/review', '/admin']);
    expect(sdk.calls.initializers).toHaveLength(1);
  });
  it('reports an error with its source, also when something other than an Error was thrown', async () => {
    const sdk = fakeSdk();
    const analytics = createAnalytics(CONNECTION, sdk.load);
    const failure = new Error('boom');
    await analytics.trackError(failure, 'react');
    await analytics.trackError('text', 'react');
    expect(sdk.calls.exception[0]).toEqual({ exception: failure, properties: { source: 'react' } });
    expect(sdk.calls.exception[1].exception).toBeInstanceOf(Error);
  });
  it('never breaks the page when the SDK cannot be loaded', async () => {
    const analytics = createAnalytics(CONNECTION, () => Promise.reject(new Error('blocked')));
    await expect(analytics.trackPage('/')).resolves.toBeUndefined();
    await expect(analytics.trackError(new Error('x'), 'react')).resolves.toBeUndefined();
  });
});

describe('events', () => {
  it('keeps only numbers and short single-line strings', () => {
    expect(
      safeProperties({
        kind: 'pdf',
        count: 3,
        note: 'a'.repeat(41),
        nested: { a: 1 },
        flag: true,
        bad: NaN,
        text: 'two  spaces',
      }),
    ).toEqual({ kind: 'pdf', count: 3 });
  });
  it('reports an event with its safe properties and does nothing when off', async () => {
    const sdk = fakeSdk();
    await createAnalytics(CONNECTION, sdk.load).trackEvent('import_committed', {
      added: 12,
      exam: 'dp-700',
      note: { x: 1 },
    });
    expect(sdk.calls.events).toEqual([[{ name: 'import_committed' }, { added: 12, exam: 'dp-700' }]]);
    const off = fakeSdk();
    await createAnalytics('', off.load).trackEvent('x');
    expect(off.load).not.toHaveBeenCalled();
  });
});
