// src/components/Header/UserMenu.jsx
import React, { useRef, useState, useEffect } from "react";
import chevronDown from "../../assets/chevron-down.svg";

export default function UserMenu() {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    function onDoc(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    window.addEventListener("mousedown", onDoc);
    return () => window.removeEventListener("mousedown", onDoc);
  }, []);
  return (
    <div ref={ref} className="relative flex items-center gap-2">
      <div className="flex flex-col">
        <span className="text-sm font-bold">Welcome</span>
        <span className="text-sm font-medium leading-none">Demo User</span>
      </div>
      <div className="p-[1.5px] rounded-full" style={{ background: "linear-gradient(180deg, #A044A9 0%, #2B7CE8 100%)" }}>
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#FFFFFFCC] text-[rgb(1,30,87)] font-semibold text-xs">
          DM
        </div>
      </div>
      <button onClick={() => setOpen(v => !v)} className="p-1">
        <img src={chevronDown} className={`h-6 w-6 transition-transform ${open ? "rotate-180" : ""}`} alt="expand" />
      </button>

      {open && (
        <div className="absolute top-full right-0 mt-2 w-36 bg-white text-gray-800 border rounded-lg shadow-lg z-50">
          <ul className="py-1 text-sm">
            <li className="px-4 py-2 hover:bg-gray-100 cursor-pointer">Logout</li>
          </ul>
        </div>
      )}
    </div>
  );
}
