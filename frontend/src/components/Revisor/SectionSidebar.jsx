// src/components/Revisor/SectionSidebar.jsx

export default function SectionSidebar({ active, onChange }) {
  const sections = [
    { id: "project_background", label: "Project Background" },
    { id: "definitions", label: "Definitions & Acronyms" },
    { id: "in_scope", label: "In Scope" },
    { id: "out_of_scope", label: "Out of Scope" },
    { id: "business_rules", label: "Business Rules" },
    { id: "functional_requirements", label: "Functional Requirements" },
    { id: "non_functional_requirements", label: "Non-Functional Requirements" },
    { id: "traceability", label: "Traceability Matrix" }
  ];

  return (
    <div className="bg-white/90 rounded-xl border border-blue-200 shadow-sm p-4">
      <h3 className="font-semibold text-gray-700 mb-4">Sections</h3>

      <ul className="space-y-2">
        {sections.map((sec) => (
          <li key={sec.id}>
            <button
              className={`w-full text-left px-3 py-2 text-sm rounded-md ${
                active === sec.id
                  ? "bg-blue-100 text-blue-700 font-semibold border border-blue-300"
                  : "hover:bg-gray-100 text-gray-700"
              }`}
              onClick={() => onChange(sec.id)}
            >
              {sec.label}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
