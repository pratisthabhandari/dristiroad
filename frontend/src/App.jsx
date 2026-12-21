import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import Landing from "./components/landing/landing";
import Login from "./components/auth/login";
import Register from "./components/auth/register";
import SuperAdmin from "./pages/SuperAdmin";
import ComingSoon from "./pages/ComingSoon";
import Officer from "./pages/officer";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route path="/superadmin" element={<ProtectedRoute role="superadmin"><SuperAdmin /></ProtectedRoute>} />
        <Route path="/officer" element={<ProtectedRoute role="officer"><Officer /></ProtectedRoute>} />
        <Route path="/uploader" element={<ProtectedRoute role="uploader"><ComingSoon title="Upload dashboard" /></ProtectedRoute>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}