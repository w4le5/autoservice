import { useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../AuthContext.jsx";
import { getErrorMessage } from "../api.js";
import StateView from "../components/StateView.jsx";

const INITIAL = {
  username: "",
  email: "",
  password: "",
  first_name: "",
  last_name: "",
};

export default function RegisterPage() {
  const { register } = useAuth();
  const [form, setForm] = useState(INITIAL);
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
      // Registers and logs in; GuestRoute then redirects to the right page.
      await register(form);
    } catch (err) {
      setError(getErrorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <article>
      <h2>Register</h2>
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
          Email
          <input
            name="email"
            type="email"
            autoComplete="email"
            value={form.email}
            onChange={handleChange}
            required
          />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            autoComplete="new-password"
            value={form.password}
            onChange={handleChange}
            required
          />
        </label>
        <div className="grid">
          <label>
            First name
            <input
              name="first_name"
              autoComplete="given-name"
              value={form.first_name}
              onChange={handleChange}
            />
          </label>
          <label>
            Last name
            <input
              name="last_name"
              autoComplete="family-name"
              value={form.last_name}
              onChange={handleChange}
            />
          </label>
        </div>
        <button type="submit" disabled={submitting} aria-busy={submitting}>
          {submitting ? "Creating account…" : "Register"}
        </button>
      </form>
      <p>
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </article>
  );
}
