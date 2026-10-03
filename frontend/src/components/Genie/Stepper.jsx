// src/components/Genie/Stepper.jsx
import React from "react";

export default function Stepper({ step, canGoToPreview, onStepChange }) {
  const go = (target) => {
    if (target === 2 && !canGoToPreview) return;
    onStepChange?.(target);
  };

  return (
    <div className="flex justify-center mt-4">
      <div className="flex items-center gap-4">
        {/* ----------------- STEP 1 ----------------- */}
        <button
          type="button"
          onClick={() => go(1)}
          className="flex items-center gap-2 focus:outline-none"
        >
          <div
            className={`flex h-5 w-5 items-center justify-center rounded-full border text-[11px] font-semibold
              ${
                step === 1
                  ? "bg-[#171717] text-white border-[#171717]"
                  : "bg-[#ABABAB] text-white border-[#ABABAB]"
              }
            `}
          >
            1
          </div>

          <span
            className={`text-sm font-semibold ${
              step === 1 ? "text-[#171717]" : "text-[#ABABAB]"
            }`}
          >
            Details
          </span>
        </button>

        {/* ----------------- CONNECTOR ----------------- */}
        <div className="flex items-center">
          <div
            className={`h-2 w-2 rounded-full ${
              step === 1 ? "bg-[#171717]" : "bg-[#ABABAB]"
            }`}
          />
          <div className="h-px w-12 border-t border-dashed border-[#171717]" />
          <div
            className={`h-2 w-2 rounded-full ${
              step === 2 ? "bg-[#171717]" : "bg-[#ABABAB]"
            }`}
          />
        </div>

        {/* ----------------- STEP 2 ----------------- */}
        <button
          type="button"
          onClick={() => go(2)}
          className={`flex items-center gap-2 focus:outline-none ${
            !canGoToPreview ? "cursor-not-allowed" : ""
          }`}
          disabled={!canGoToPreview}
        >
          <div
            className={`flex h-5 w-5 items-center justify-center rounded-full border text-[11px] font-semibold
              ${
                step === 2
                  ? "bg-[#171717] text-white border-[#171717]"
                  : "bg-[#ABABAB] text-white border-[#ABABAB]"
              }
            `}
          >
            2
          </div>

          <span
            className={`text-sm font-semibold ${
              step === 2 ? "text-[#171717]" : "text-[#ABABAB]"
            }`}
          >
            Preview
          </span>
        </button>
      </div>
    </div>
  );
}
