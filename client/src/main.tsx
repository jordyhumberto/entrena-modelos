import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import Classify from "./pages/Classify";
import DatasetRows from "./pages/DatasetRows";
import Guide from "./pages/Guide";
import ClassifyFile from "./pages/ClassifyFile";
import Datasets from "./pages/Datasets";
import Trainings from "./pages/Trainings";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <header>
        <strong>entrenaModelos</strong>
        <nav>
          <NavLink to="/guia">Guía</NavLink>
          <NavLink to="/datos">1. Datos</NavLink>
          <NavLink to="/entrenamientos">2. Entrenamientos</NavLink>
          <NavLink to="/clasificar">3. Clasificar</NavLink>
          <NavLink to="/clasificar-archivo">3b. Clasificar archivo</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/guia" element={<Guide />} />
          <Route path="/datos" element={<Datasets />} />
          <Route path="/datos/:id" element={<DatasetRows />} />
          <Route path="/entrenamientos" element={<Trainings />} />
          <Route path="/clasificar" element={<Classify />} />
          <Route path="/clasificar-archivo" element={<ClassifyFile />} />
          <Route path="*" element={<Navigate to="/datos" replace />} />
        </Routes>
      </main>
    </BrowserRouter>
  </StrictMode>,
);
