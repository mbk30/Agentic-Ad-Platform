import React, { useState } from "react";
import { FiLogIn } from "react-icons/fi";
import { api } from "../api";

export default function LoginPage({ onLoggedIn }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const user = await api.login(username, password);
      onLoggedIn(user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-brand">
          <div className="brand-mark">AA</div>
          <div className="brand-text">
            <div className="brand-title">Ad Activation</div>
            <div className="brand-sub">Agentic &middot; Teknosys</div>
          </div>
        </div>

        <div className="login-title">Sign in</div>
        <div className="login-sub">
          Internal Jazz/agency accounts see every business. A business's own login
          sees only its own campaigns.
        </div>

        <form onSubmit={submit} className="login-form">
          <div className="field">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin"
            />
          </div>
          <div className="field">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          {error && <div className="plan-note">{error}</div>}
          <button className="btn" type="submit" disabled={loading || !username || !password}>
            <FiLogIn size={14} />
            {loading ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="login-demo-creds">
          <div className="login-demo-title">Demo logins</div>
          <div><strong>admin</strong> / admin123 — sees every business</div>
          <div><strong>urbanthreads</strong> / urban123 — UrbanThreads only</div>
          <div><strong>quickbite</strong> / quick123 — QuickBite Express only</div>
          <div><strong>techhub</strong> / tech123 — TechHub Mobile only</div>
        </div>
      </div>
    </div>
  );
}
