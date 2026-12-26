import { useEffect } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home";
import SearchPage from "./pages/SearchPage";
import EntryPage from "./pages/EntryPage";
import AdminPage from "./pages/AdminPage";
import CuratePage from "./pages/CuratePage";
import ExhibitionPage from "./pages/ExhibitionPage";
import GamesPage from "./pages/GamesPage";
import NotFound from "./pages/NotFound";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [pathname]);
  return null;
}

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/entry/:id" element={<EntryPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/curate" element={<CuratePage />} />
        <Route path="/exhibition" element={<ExhibitionPage />} />
        <Route path="/games" element={<GamesPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
