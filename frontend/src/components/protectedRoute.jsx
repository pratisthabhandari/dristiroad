import { Navigate } from "react-router-dom";
import { HOME_BY_ROLE, getToken, getUser } from "../lib/api";

// UX guard only: the backend is what really protects the data.
export default function ProtectedRoute({ role, children }) {
  const user = getUser();
  if (!getToken() || !user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) {
    return <Navigate to={HOME_BY_ROLE[user.role] ?? "/login"} replace />;
  }
  return children;
}