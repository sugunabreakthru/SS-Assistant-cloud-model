import React, { useState, useRef } from "react";
import { Eye, EyeOff, AlertCircle, Sun, Moon } from "lucide-react";
import SakthiLogo from "./SakthiLogo";

export default function LoginPage({ onLogin, theme = "light", onToggleTheme }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [shake, setShake] = useState(false);
  const [isSignUpMode, setIsSignUpMode] = useState(false);
  const [name, setName] = useState("");

  const emailInputRef = useRef(null);
  const passwordInputRef = useRef(null);
  const nameInputRef = useRef(null);

  const triggerShake = () => {
    setShake(true);
    setTimeout(() => setShake(false), 500);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setError("");
    setEmailError("");
    setPasswordError("");

    let hasError = false;

    if (isSignUpMode && !name.trim()) {
      hasError = true;
      setError("Please input your full name");
      nameInputRef.current?.focus();
      triggerShake();
      return;
    }

    if (!email.trim()) {
      hasError = true;
      setEmailError("Please enter your email address");
      setError("Email address is required to sign in.");
      emailInputRef.current?.focus();
      triggerShake();
      return;
    }

    // Basic email format check
    if (!email.includes("@") || !email.includes(".")) {
      hasError = true;
      setEmailError("Please enter a valid email address (e.g. user@example.com)");
      setError("Please enter a valid email address.");
      emailInputRef.current?.focus();
      triggerShake();
      return;
    }

    if (!password.trim()) {
      hasError = true;
      setPasswordError("Please enter your password");
      setError("Password is required to sign in.");
      passwordInputRef.current?.focus();
      triggerShake();
      return;
    }

    if (password.length < 3) {
      hasError = true;
      setPasswordError("Password must be at least 3 characters long");
      setError("Password is too short.");
      passwordInputRef.current?.focus();
      triggerShake();
      return;
    }

    setIsSubmitting(true);

    // Dynamic login with user-provided credentials
    setTimeout(() => {
      setIsSubmitting(false);

      const cleanEmail = email.trim().toLowerCase();
      const namePart = cleanEmail.split("@")[0];
      const formattedName = isSignUpMode && name.trim()
        ? name.trim()
        : namePart
            .replace(/[._-]/g, " ")
            .replace(/\b\w/g, (c) => c.toUpperCase()) || "User";

      const user = {
        name: formattedName,
        email: cleanEmail,
        role: cleanEmail.includes("admin") ? "Enterprise Admin" : "AI User",
        rememberMe,
      };

      if (onLogin) {
        onLogin(user);
      }
    }, 300);
  };

  return (
    <div className={`login-page-container ${theme === "dark" ? "is-dark" : "is-light"}`}>
      {/* 1. Background Flowing Waves (Contour Vector Lines) */}
      <div className="login-bg-waves" aria-hidden="true">
        <svg
          className="login-wave-svg"
          viewBox="0 0 1440 900"
          preserveAspectRatio="none"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M-80 260 C260 210, 520 310, 840 260 C1160 210, 1340 330, 1540 290"
            stroke="url(#cyan-grad-1)"
            strokeWidth="1.6"
            strokeOpacity="0.55"
          />
          <path
            d="M-80 390 C220 440, 560 360, 880 430 C1200 500, 1380 410, 1540 450"
            stroke="url(#cyan-grad-2)"
            strokeWidth="1.6"
            strokeOpacity="0.45"
          />
          <path
            d="M-80 580 C280 520, 600 640, 940 570 C1260 500, 1400 620, 1540 590"
            stroke="url(#cyan-grad-1)"
            strokeWidth="1.4"
            strokeOpacity="0.35"
          />
          <defs>
            <linearGradient id="cyan-grad-1" x1="0" y1="0" x2="1440" y2="0" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#06b6d4" stopOpacity="0.2" />
              <stop offset="45%" stopColor="#22d3ee" stopOpacity="0.8" />
              <stop offset="70%" stopColor="#14b8a6" stopOpacity="0.75" />
              <stop offset="100%" stopColor="#06b6d4" stopOpacity="0.2" />
            </linearGradient>
            <linearGradient id="cyan-grad-2" x1="0" y1="0" x2="1440" y2="0" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.2" />
              <stop offset="50%" stopColor="#06b6d4" stopOpacity="0.7" />
              <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.2" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      {/* 2. Top Header Bar */}
      <header className="login-top-header">
        <div className="login-brand-group">
          <div className="login-logo-box">
            <SakthiLogo size={24} />
          </div>
          <span className="login-brand-name">SAKTHI SUGARS LIMITED</span>
        </div>

        {onToggleTheme && (
          <button
            className={`theme-toggle-pill ${theme === "dark" ? "is-dark" : "is-light"}`}
            onClick={onToggleTheme}
            title={`Switch to ${theme === "dark" ? "Light" : "Dark"} Mode`}
            type="button"
          >
            <div className="theme-toggle-indicator">
              {theme === "dark" ? (
                <Sun size={14} className="theme-toggle-icon sun" />
              ) : (
                <Moon size={14} className="theme-toggle-icon moon" />
              )}
            </div>
            <span className="theme-toggle-text">
              {theme === "dark" ? "Light Mode" : "Dark Mode"}
            </span>
          </button>
        )}
      </header>

      {/* 3. Main Central Content */}
      <main className="login-main-stage">
        <h1 className="login-hero-title">BUSINESS INTELLIGENCE AI</h1>

        <h2 className="login-card-title">
          {isSignUpMode ? "Create your account" : "Sign in to your account"}
        </h2>

        <div className={`login-card-wrapper animate-fade-in ${shake ? "shake" : ""}`}>
          <form className="login-card-form" onSubmit={handleSubmit} noValidate={false}>
            {error && (
              <div className="login-error-alert animate-fade-in">
                <AlertCircle size={15} className="error-icon" />
                <span>{error}</span>
              </div>
            )}

            {isSignUpMode && (
              <div className="login-form-field">
                <label htmlFor="login-name" className="login-field-label">
                  <span className="login-required-asterisk">*</span>Full Name
                </label>
                <div className="login-input-wrap">
                  <input
                    ref={nameInputRef}
                    id="login-name"
                    type="text"
                    required
                    className="login-text-input"
                    placeholder="Enter your name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    autoFocus
                  />
                </div>
              </div>
            )}

            {/* Email Field */}
            <div className="login-form-field">
              <label htmlFor="login-email" className="login-field-label">
                <span className="login-required-asterisk">*</span>Email
              </label>
              <div className="login-input-wrap">
                <input
                  ref={emailInputRef}
                  id="login-email"
                  type="email"
                  required
                  className={`login-text-input ${emailError ? "has-error" : ""}`}
                  placeholder="Please input email"
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (emailError) setEmailError("");
                    if (error) setError("");
                  }}
                  autoComplete="email"
                  autoFocus={!isSignUpMode}
                />
              </div>
              {emailError && (
                <span className="login-field-error-msg animate-fade-in">
                  <AlertCircle size={12} /> {emailError}
                </span>
              )}
            </div>

            {/* Password Field */}
            <div className="login-form-field">
              <label htmlFor="login-password" className="login-field-label">
                <span className="login-required-asterisk">*</span>Password
              </label>
              <div className="login-input-wrap password-wrap">
                <input
                  ref={passwordInputRef}
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  required
                  className={`login-text-input password-input ${passwordError ? "has-error" : ""}`}
                  placeholder="Please input password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (passwordError) setPasswordError("");
                    if (error) setError("");
                  }}
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  className="login-pwd-toggle-btn"
                  onClick={() => setShowPassword(!showPassword)}
                  title={showPassword ? "Hide password" : "Show password"}
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
              {passwordError && (
                <span className="login-field-error-msg animate-fade-in">
                  <AlertCircle size={12} /> {passwordError}
                </span>
              )}
            </div>

            {/* Remember Me */}
            <div className="login-form-row">
              <label className="login-checkbox-label">
                <input
                  type="checkbox"
                  className="login-checkbox-input"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                />
                <span className="login-checkbox-text">Remember me</span>
              </label>
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              className="login-submit-btn"
              disabled={isSubmitting}
            >
              <span>{isSubmitting ? "Signing in..." : isSignUpMode ? "Sign up" : "Sign in"}</span>
            </button>

            {/* Footer Sign-up Link */}
            <div className="login-card-footer">
              <span className="login-footer-text">
                {isSignUpMode ? "Already have an account? " : "Don't have an account? "}
              </span>
              <button
                type="button"
                className="login-signup-link"
                onClick={() => {
                  setError("");
                  setEmailError("");
                  setPasswordError("");
                  setIsSignUpMode(!isSignUpMode);
                }}
              >
                {isSignUpMode ? "Sign in" : "Sign up"}
              </button>
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
