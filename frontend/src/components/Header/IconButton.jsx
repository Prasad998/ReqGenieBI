// src/components/Header/IconButton.jsx
import React from "react";
export default function IconButton({ src, alt }) {
  return (
    <button className="p-2 hover:bg-white/10 rounded-full transition" aria-label={alt} type="button">
      <img src={src} alt={alt} className="h-4 w-4" />
    </button>
  );
}
