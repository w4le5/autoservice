import { getErrorMessage } from "../api.js";

/**
 * Shared loading / error / empty handling for every screen.
 *
 * Props:
 *  - loading: show a spinner
 *  - error: string or axios error, shown as an alert
 *  - empty: true when the request succeeded but returned no data
 *  - emptyMessage: text for the empty state
 *  - children: rendered only when none of the states above applies
 */
export default function StateView({
  loading = false,
  error = null,
  empty = false,
  emptyMessage = "Nothing to show yet.",
  children = null,
}) {
  if (loading) {
    return (
      <article aria-busy="true" aria-live="polite">
        Loading…
      </article>
    );
  }

  if (error) {
    const message = typeof error === "string" ? error : getErrorMessage(error);
    return (
      <article role="alert">
        <strong>Something went wrong.</strong>
        <p>{message}</p>
      </article>
    );
  }

  if (empty) {
    return (
      <article>
        <p>{emptyMessage}</p>
      </article>
    );
  }

  return children;
}
