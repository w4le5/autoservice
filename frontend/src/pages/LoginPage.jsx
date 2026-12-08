import { useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../AuthContext.jsx";
import { getErrorMessage } from "../api.js";
import StateView from "../components/StateView.jsx";

export default function LoginPage() {
  const { login } = useAuth();
  const [form, setForm] = useState({ username: "", password: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  function handleChange(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      // On success GuestRoute redirects to the right page.
      await login(form.username, form.password);
    } catch (err) {
      setError(
        err.response?.status === 401
          ? "Invalid username or password."
          : getErrorMessage(err),
      );
      setSubmitting(false);
    }
  }

  return (
    <article>
      <h2>Log in</h2>
      <StateView error={error} />
      <form onSubmit={handleSubmit}>
        <label>
          Username
          <input
            name="username"
            autoComplete="username"
            value={form.username}
            onChange={handleChange}
            required
          />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            autoComplete="current-password"
            value={form.password}
            onChange={handleChange}
            required
          />
        </label>
        <button type="submit" disabled={submitting} aria-busy={submitting}>
          {submitting ? "Logging in…" : "Log in"}
        </button>
      </form>
      <p>
        No account yet? <Link to="/register">Register</Link>
      </p>
    </article>
  );
}
