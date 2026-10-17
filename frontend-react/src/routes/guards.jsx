/**
 * src/routes/guards.jsx
 * ---------------------------------------------------------------------------
 * Role-aware routing:
 *  • Unauthenticated  → /login
 *  • Wrong role       → bounced to that user's own home (server remains the
 *                       authority; the UI never mixes role permissions).
 *  • Already signed in on /login|/register → redirected to the role home.
 *
 * The backend returns React routes directly (e.g. /restaurant, or
 * /customer/menu?restaurant=1&branch=2&resource=3 when restoring a customer
 * ordering session). mapServerRedirect() validates the route client-side;
 * customer routes pass through verbatim so their query-string context is
 * preserved.
 */
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { Loading } from '../components/states.jsx';

/** Map a server-provided redirect to a React route (null if unrecognized). */
export function mapServerRedirect(redirect) {
  if (!redirect) return null;
  if (redirect.startsWith('/admin')) return '/admin';
  if (redirect.startsWith('/restaurant')) return '/restaurant';
  if (redirect.startsWith('/branch')) return '/branch';
  if (redirect.startsWith('/customer')) return redirect; // may carry query params
  return null;
}

/** Home route for the CURRENT user (always a React route). */
export function homeHrefFor(user) {
  if (!user) return '/login';
  if (user.user_type === 'admin') return '/admin';
  if (user.user_type === 'restaurant_user') {
    return user.role === 'BRANCH_USER' ? '/branch' : '/restaurant';
  }
  if (user.user_type === 'customer') return '/customer';
  return '/login';
}

/**
 * Guard wrapper. `roles`: array of predicates over the auth user, e.g.
 *   <RequireRole roles={[a => a.isAdmin]} /> or custom checks.
 * If no roles are provided, any authenticated user is allowed.
 */
export function RequireRole({ roles, children }) {
  const { status, user } = useAuth();
  const location = useLocation();

  if (status === 'checking') return <Loading />;
  if (status !== 'authenticated' || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (roles && !roles.some((check) => check(user))) {
    // Same bounce semantics as before: send the user to their OWN home.
    return <Navigate to={homeHrefFor(user)} replace />;
  }
  return children;
}

/** Wraps public auth pages: an already-authenticated user never sees them. */
export function RedirectIfAuthenticated({ children }) {
  const { status, user } = useAuth();
  if (status === 'checking') return <Loading />;
  if (status === 'authenticated' && user) {
    return <Navigate to={homeHrefFor(user)} replace />;
  }
  return children;
}
