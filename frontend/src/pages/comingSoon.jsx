import { useNavigate } from "react-router-dom";
import { getUser, logout } from "../lib/api";

export default function ComingSoon({ title }) {
  const navigate = useNavigate();
  const user = getUser();

  return (
    <div className="grid min-h-screen place-items-center bg-white px-5 font-sans text-[#1a1a1a] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      <div className="max-w-md rounded-3xl border border-red-100 bg-white p-8 text-center dark:border-[#3a2326] dark:bg-[#1a1114]">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <p className="mb-6 mt-2 text-[#5f6368] dark:text-[#b9a9ab]">
          Welcome{user ? `, ${user.name}` : ""}. This dashboard is coming soon.
        </p>
        <button
          onClick={() => { logout(); navigate("/login"); }}
          className="rounded-xl border-2 border-red-300 px-5 py-2.5 font-semibold text-red-600 hover:bg-red-50 dark:border-[#3a2326] dark:text-red-400 dark:hover:bg-[#201416]"
        >
          Log out
        </button>
      </div>
    </div>
  );
}