import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../AuthContext.jsx';
import Logo from '../components/Logo.jsx';
import ErrorBanner from '../components/ErrorBanner.jsx';

export default function Register() {
  const { register } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError('');
    if (password.length < 12) return setError('Your password needs at least 12 characters.');
    setLoading(true);
    try {
      await register(name.trim(), email.trim(), password);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  }

  return (
    <div className="auth-screen">
      <form className="auth-card" onSubmit={submit}>
        <div className="auth-logo"><Logo size={84} /></div>
        <h1>Join the Study Wizard</h1>
        <p className="muted center">Create a student account to start asking questions.</p>
        <ErrorBanner message={error} />
        <label className="field">Name
          <input required maxLength={120} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="field">Email
          <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">Password
          <input type="password" required minLength={12} maxLength={1024} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <span className="muted small">At least 12 characters.</span>
        </label>
        <button className="btn primary block" disabled={loading}>{loading ? 'Creating account…' : 'Create account'}</button>
        <p className="muted center small">Already have an account? <Link to="/login">Sign in</Link></p>
      </form>
    </div>
  );
}
