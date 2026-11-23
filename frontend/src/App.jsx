import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Landing from "./components/landing/landing";
import Login from "./components/auth/login";
import Register from "./components/auth/register";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}