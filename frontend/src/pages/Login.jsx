import { Eye, EyeOff, Lock, LogIn, Mail, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import logoSvg from "../assets/logo.svg";
import { loginUser } from "../services/authService";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!email.trim() || !password) {
      setError("Please enter both your email address and password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginUser({ email: email.trim(), password });
      navigate("/", { replace: true });
    } catch (err) {
      setError(err?.message || "Unable to sign in. Please verify your credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <img src={logoSvg} alt="AquaShield Lite logo" />
          <div>
            <h1>AquaShield Lite</h1>
            <p>IoT Water Monitoring & Leakage Intelligence</p>
          </div>
        </div>

        <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
          <Link to="/login" className="auth-tab active">
            Log In
          </Link>
          <Link to="/register" className="auth-tab">
            Sign Up / Register
          </Link>
        </div>

        <h2 className="auth-heading">Sign in to your dashboard</h2>
        <p className="auth-subheading">
          Monitor live ESP32 flow telemetry, water tank status, and critical leak alerts.
        </p>

        {error ? (
          <div className="banner error" role="alert" style={{ marginBottom: 14 }}>
            <div className="banner-left">
              <ShieldAlert size={17} />
              <span>{error}</span>
            </div>
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="auth-form" noValidate>
          <div className="form-field">
            <label htmlFor="login-email">Email Address</label>
            <div className="auth-input-wrap">
              <Mail size={16} className="auth-input-icon" />
              <input
                id="login-email"
                type="email"
                className="input auth-input"
                placeholder="operator@example.com"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </div>

          <div className="form-field">
            <label htmlFor="login-password">Password</label>
            <div className="auth-input-wrap">
              <Lock size={16} className="auth-input-icon" />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                className="input auth-input"
                placeholder="Enter your password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <button
                type="button"
                className="auth-eye-btn"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="icon-button teal auth-submit-btn"
            disabled={submitting}
          >
            <LogIn size={16} />
            <span>{submitting ? "Signing in..." : "Log In"}</span>
          </button>
        </form>

        <div className="auth-footer">
          <span>New to AquaShield Lite?</span>{" "}
          <Link to="/register" className="auth-link">
            Create an account
          </Link>
        </div>
      </div>
    </div>
  );
}
