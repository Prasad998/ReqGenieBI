// src/components/Genie/Dropdown.jsx
import React, { useState, useRef, useEffect } from "react";

export default function Dropdown({
  value,
  onChange,
  options = [],
  placeholder = "Select...",
  disabled = false,
  className = "",
  id
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    function close(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener("mousedown", close);
    document.addEventListener("touchstart", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("touchstart", close);
    };
  }, []);

  const select = (option) => {
    onChange(option);
    setOpen(false);
  };

  return (
    <div ref={ref} className={`relative ${className}`} id={id}>
      <button
        type="button"
        disabled={disabled}
        className={`flex items-center justify-between w-full h-10 rounded-lg px-3 border bg-white text-sm 
        transition-all duration-200
        ${disabled ? "opacity-60 cursor-not-allowed border-gray-300" : 
          "cursor-pointer border-gray-300 hover:border-blue-500 focus:border-blue-500 focus:ring-2 focus:ring-blue-200"}
        ${open ? "border-blue-500 ring-2 ring-blue-200" : ""}`}
        onClick={() => !disabled && setOpen(!open)}
      >
        <span className={`${value ? "text-gray-800" : "text-gray-500"} truncate`}>
          {value || placeholder}
        </span>

        <svg width="16" height="16" viewBox="0 0 24 24"
          className={`transition-transform duration-200 ${open ? "rotate-180" : ""} text-gray-600`}>
          <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {open && (
        <div className="absolute z-50 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-auto">
          <div className="py-1">
            {options.length === 0 ? (
              <div className="px-3 py-2 text-sm text-gray-500">No options available</div>
            ) : (
              options.map((option, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => select(option)}
                  className={`w-full px-3 py-2 text-left text-sm transition 
                  ${value === option ? "bg-blue-50 text-blue-700 font-medium" : "hover:bg-gray-50"}
                  ${idx === 0 ? "rounded-t-lg" : ""}
                  ${idx === options.length - 1 ? "rounded-b-lg" : ""}`}
                >
                  <div className="flex justify-between items-center">
                    <span className="truncate">{option}</span>
                    {value === option && (
                      <svg width="16" height="16" viewBox="0 0 24 24" className="text-blue-700">
                        <path d="M20 6L9 17l-5-5" stroke="currentColor" strokeWidth="2" fill="none" />
                      </svg>
                    )}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
