import { loginUrl } from "../lib/auth";

const PROVIDER_LABELS = {
  google: "Continue with Google",
  github: "Continue with GitHub",
};

/**
 * Login — renders sign-in buttons for the providers the server has configured.
 * Each button is a full-page navigation that starts the OAuth flow. Anonymous
 * users can still browse the catalog (view-only) without signing in.
 */
export default function Login({ providers = [], error = false }) {
  return (
    <section className="card login-card">
      <h2>Sign in</h2>
      <p className="login-sub">
        Sign in to run intents. You can browse the catalog without signing in.
      </p>

      {error && (
        <p className="form-server-error" role="alert">
          Sign-in failed or was cancelled. Please try again.
        </p>
      )}

      {providers.length === 0 ? (
        <p className="login-empty">
          No sign-in providers are configured on this server. Add OAuth
          credentials in <code>.env</code> (see <code>.env.example</code>).
        </p>
      ) : (
        <div className="login-buttons">
          {providers.map((provider) => (
            <a
              key={provider}
              className={`login-btn login-btn-${provider}`}
              href={loginUrl(provider)}
            >
              {PROVIDER_LABELS[provider] ?? `Continue with ${provider}`}
            </a>
          ))}
        </div>
      )}
    </section>
  );
}
