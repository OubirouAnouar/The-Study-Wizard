import { NavLink } from 'react-router-dom';
import { useAuth } from '../AuthContext.jsx';
import Logo from './Logo.jsx';

export default function Header() {
  const { user, logout } = useAuth();
  const isAdmin = user.role === 'ADMIN';
  return (
    <header className="header">
      <div className="header-inner">
        <div className="brand">
          <Logo size={34} />
          <span>The Study Wizard</span>
        </div>
        <nav className="nav">
          {isAdmin ? (
            <NavLink to="/admin">University guides</NavLink>
          ) : (
            <>
              <NavLink to="/student/chat">Chat</NavLink>
              <NavLink to="/student/docs">My PDFs</NavLink>
            </>
          )}
        </nav>
        <div className="who">
          <span className="who-name">{user.name || user.email}</span>
          <span className={`pill ${isAdmin ? 'gold' : 'mint'}`}>{isAdmin ? 'Admin' : 'Student'}</span>
          <button className="btn ghost" onClick={logout}>Log out</button>
        </div>
      </div>
    </header>
  );
}
