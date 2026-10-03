// src/components/Header/Header.jsx
import React from "react";
import { Link, useLocation } from "react-router-dom";
import AxtriaLogo from "../../assets/Axtria_logo.png";
import QuantumStudio from "../../assets/QuantumStudio_Logo.png";
import IconButton from "./IconButton";
import chevronDown from "../../assets/chevron-down.svg";
import home from "../../assets/home.svg";
import info from "../../assets/info.svg";
import settings from "../../assets/settings.svg";

import UserMenu from "./UserMenu";

export default function Header() {
  // Toggle behavior: if we're already on /eval-panel, this link should
  // take you back to the main page instead of just re-navigating to
  // itself (which would do nothing and feel broken). The label changes
  // to match, so it's clear what clicking it will do either way.
  const location = useLocation();
  const isOnEvalPanel = location.pathname === "/eval-panel";
  const evalPanelLinkTarget = isOnEvalPanel ? "/" : "/eval-panel";
  const evalPanelLinkLabel = isOnEvalPanel ? "← Back to Main" : "Eval Panel";

  return (
    <header className="w-full shadow-md px-6 py-3 flex items-center justify-between text-white" style={{
      background: "linear-gradient(0deg, rgba(0, 52, 106, 0.5015) 2.39%, rgba(1, 30, 87, 0.85) 82.98%)",
    }}>
      <div className="flex items-center gap-3">
        <img src={AxtriaLogo} alt="Axtria" className="h-8" />
        <div className="h-8 w-[2px] bg-white opacity-60 rounded-full"></div>
        <img src={QuantumStudio} alt="Quantum" className="h-6" />
      </div>

      <div className="flex-1" />

      <div className="flex items-center gap-3">
        <Link
          to={evalPanelLinkTarget}
          className="text-sm font-medium px-3 py-1.5 rounded-lg border border-white/40 hover:bg-white/10 transition"
        >
          {evalPanelLinkLabel}
        </Link>
        <div className="h-8 w-[2px] bg-white opacity-70 rounded-full" />
        <UserMenu />
        <div className="h-8 w-[2px] bg-white opacity-70 rounded-full" />
        <div className="flex items-center gap-1">
          <IconButton src={home} alt="Home" />
          <IconButton src={info} alt="Info" />
          <IconButton src={settings} alt="Settings" />
        </div>
      </div>
    </header>
  );
}
