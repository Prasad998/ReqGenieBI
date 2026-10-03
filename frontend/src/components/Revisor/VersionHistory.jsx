// src/components/Revisor/VersionHistory.jsx

export default function VersionHistory({ versions }) {
  return (
    <div className="bg-white rounded-xl border border-blue-200 shadow-sm p-4 overflow-auto">
      <h3 className="font-semibold text-gray-700 mb-3">Version History</h3>

      <ul className="space-y-3">
        {versions.map((v, idx) => (
          <li key={idx} className="border rounded-md p-3 bg-white shadow-sm">
            <p className="text-sm font-medium text-gray-800">
              Edited Section: {v.section}
            </p>
            <p className="text-xs text-gray-500">{v.timestamp}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
