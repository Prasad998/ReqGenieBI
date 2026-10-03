import React from "react";

/**
 * Reusable container used to render Genie or Revisor view inside the same
 * bordered/rounded container (matches reference UI).
 */
export default function UseCaseWrapper({ children }) {
  return (
    <div className="w-full flex justify-center px-4">
      <div
        className="w-full max-w-[1400px] mx-auto my-6 p-6 rounded-2xl"
        style={{ background: "#FFFFFFD9", border: "1px solid #8636CD" }}
      >
        {children}
      </div>
    </div>
  );
}
