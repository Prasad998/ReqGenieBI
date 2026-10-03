//C:\Users\A8144\OneDrive - Axtria\Documents\GenAIproject\27-1\Requirement_genie_bi\frontend\src\components\Genie\GenieMain.jsx
import React from "react";
import Genie from "./Genie";
import { Sparkles } from "lucide-react";

export default function GenieMain() {
  return (
    <div className="w-full flex justify-center px-4">
      <div
        className="w-full max-w-[1400px] mx-auto my-6 p-8 rounded-2xl"
        style={{ background: "#FFFFFFD9", border: "1px solid #8636CD" }}
      >
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#2465EC]" />
            <div className="text-xl font-bold text-gray-800">
              Requirement Genie
            </div>
            <div
              className="ml-2 px-4 py-1 rounded-full text-sm text-[#2465EC]"
              style={{ background: "#E9EFFC" }}
            >
              BI
            </div>
          </div>
        </div>

        <Genie />
      </div>
    </div>
  );
}
