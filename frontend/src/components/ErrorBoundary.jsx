import { Component } from "react";

/** Shows a way out if a screen crashes, instead of a blank page. */
export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="mx-auto max-w-xl space-y-3 p-8">
        <h1 className="text-2xl">This page stopped working</h1>
        <p>Your saved answers are safe. Reload the page to carry on.</p>
        <button type="button" className="rounded-md bg-brand px-4 py-2 font-semibold text-white" onClick={() => window.location.reload()}>
          Reload
        </button>
      </div>
    );
  }
}
