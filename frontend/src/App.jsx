import React from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import Header from "./components/Header/Header";
import GenieMain from "./components/Genie/GenieMain";
import PreviewPanel from "./components/Genie/PreviewPanel";
import RevisorPage from "./components/Revisor/RevisorPage";
import EvalPanel from "./components/EvalPanel/EvalPanel";

export default function App() {
  return (
    <BrowserRouter>
      <Header />
      <Routes>
        <Route path="/" element={<GenieMain />} />
        <Route path="/preview" element={<PreviewPanel />} />
        <Route path="/revisor/:docId" element={<RevisorPage />} />
        <Route path="/eval-panel" element={<EvalPanel />} />
      </Routes>
    </BrowserRouter>
  );
}
