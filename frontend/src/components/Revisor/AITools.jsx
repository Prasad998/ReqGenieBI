// src/components/Revisor/AITools.jsx

export default function AITools({ setContent, content }) {
  const improveWriting = () =>
    setContent(content + "<p><i>✨ Improved writing suggestion...</i></p>");

  return (
    <div className="bg-white rounded-xl border border-blue-200 shadow-sm p-4">
      <h3 className="font-semibold text-gray-700 mb-3">AI Tools</h3>

      <button
        className="w-full py-2 bg-blue-50 border border-blue-300 text-blue-600 rounded-md text-sm mb-2"
        onClick={improveWriting}
      >
        Improve Writing
      </button>

      <button className="w-full py-2 bg-blue-50 border border-blue-300 text-blue-600 rounded-md text-sm mb-2">
        Summarize Section
      </button>

      <button className="w-full py-2 bg-blue-50 border border-blue-300 text-blue-600 rounded-md text-sm">
        Generate Missing Content
      </button>
    </div>
  );
}
