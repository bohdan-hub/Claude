import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import AssetPage from "./pages/AssetPage";
import CatalogPage from "./pages/CatalogPage";
import GlossaryPage from "./pages/GlossaryPage";
import "./styles.css";

function App() {
  return (
    <BrowserRouter>
      <header className="topbar">
        <span className="brand">Data Governance</span>
        <nav>
          <NavLink to="/" end>
            Каталог
          </NavLink>
          <NavLink to="/glossary">Глосарій</NavLink>
          <a href="/api/docs" target="_blank" rel="noreferrer">
            API
          </a>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<CatalogPage />} />
          <Route path="/assets/:id" element={<AssetPage />} />
          <Route path="/glossary" element={<GlossaryPage />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
