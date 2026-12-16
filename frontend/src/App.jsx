import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './AuthContext.jsx';
import Header from './components/Header.jsx';
import Spinner from './components/Spinner.jsx';
import Login from './pages/Login.jsx';
import Register from './pages/Register.jsx';
import AdminGuides from './pages/AdminGuides.jsx';
import StudentDocs from './pages/StudentDocs.jsx';
import Chat from './pages/Chat.jsx';

const homeFor = (user) => (user.role === 'ADMIN' ? '/admin' : '/student/chat');

function Protected({ role, children }) {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Checking your spellbook…" page />;
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) return <Navigate to={homeFor(user)} replace />;
  return (
    <div className="app">
      <Header />
      <main className="app-main">{children}</main>
    </div>
  );
}

function Public({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Checking your spellbook…" page />;
  if (user) return <Navigate to={homeFor(user)} replace />;
  return children;
}

export default function App() {
  const { user, loading } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={<Public><Login /></Public>} />
      <Route path="/register" element={<Public><Register /></Public>} />
      <Route path="/admin" element={<Protected role="ADMIN"><AdminGuides /></Protected>} />
      <Route path="/student/chat" element={<Protected role="STUDENT"><Chat /></Protected>} />
      <Route path="/student/docs" element={<Protected role="STUDENT"><StudentDocs /></Protected>} />
      <Route
        path="*"
        element={loading ? <Spinner label="Loading…" page /> : <Navigate to={user ? homeFor(user) : '/login'} replace />}
      />
    </Routes>
  );
}
