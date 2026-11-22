import { Component } from 'react';
import { analytics } from '../lib/usageEvents.js';

/** Shows a message instead of a blank page when a component throws; `resetKey` (e.g. the path) clears it. */
export default class ErrorBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error('The page crashed', error, info.componentStack);
    analytics.trackError(error, 'react');
  }

  componentDidUpdate(previous) {
    if (this.state.error && previous.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <section className="message message-error" role="alert">
        <h1>Something went wrong</h1>
        <p>This page could not be shown. Reloading usually fixes it.</p>
        <button type="button" className="button button-primary" onClick={() => window.location.reload()}>
          Reload page
        </button>
      </section>
    );
  }
}
