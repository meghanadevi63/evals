import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { evaluationsApi } from "../services/api";

const Results = () => {
  const { evaluationId } = useParams();

  const [evaluation, setEvaluation] = useState(null);
  const [results, setResults] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [expandedRow, setExpandedRow] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!evaluationId) return;
    let active = true;

    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [summary, rows] = await Promise.all([
          evaluationsApi.get(evaluationId),
          evaluationsApi.getResults(evaluationId, 500, 0),
        ]);
        if (!active) return;
        setEvaluation(summary);
        setResults(rows);
      } catch (err) {
        if (!active) return;
        setError(
          err?.response?.data?.error_message ||
            err.message ||
            "Failed to load evaluation results."
        );
      } finally {
        if (active) setLoading(false);
      }
    };

    load();
    return () => {
      active = false;
    };
  }, [evaluationId]);

  const handleExportJson = () => {
    if (!evaluation) return;
    const blob = new Blob(
      [JSON.stringify({ summary: evaluation, results }, null, 2)],
      { type: "application/json" }
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${evaluation.name.replace(/\s+/g, "_").toLowerCase()}_results.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportCsv = () => {
    if (!evaluation || results.length === 0) return;
    const metricKeys = evaluation.metric_keys || [];
    const headers = ["row_index", "query", "response", ...metricKeys];
    const escapeCsv = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;

    const lines = [
      headers.join(","),
      ...results.map((r) =>
        [
          r.row_index,
          escapeCsv(r.query),
          escapeCsv(r.response),
          ...metricKeys.map((k) => r.scores?.[k] ?? ""),
        ].join(",")
      ),
    ];

    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${evaluation.name.replace(/\s+/g, "_").toLowerCase()}_results.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <p className="text-sm text-gray-600">Loading evaluation results...</p>
      </div>
    );
  }

  if (error || !evaluation) {
    return (
      <div className="bg-white rounded-lg shadow p-6 space-y-3">
        <p className="text-sm text-red-700">{error || "Evaluation not found."}</p>
        <Link to="/history" className="text-sm text-blue-600 hover:underline">
          ← Back to Evaluation History
        </Link>
      </div>
    );
  }

  const metricKeys = evaluation.metric_keys || [];
  const aggregateScores = evaluation.aggregate_scores || {};

  const chartData = metricKeys.map((key) => ({
    metric: key,
    score: Number(((aggregateScores[key] ?? 0) * 100).toFixed(1)),
  }));

  const filteredResults = results.filter((row) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      row.query?.toLowerCase().includes(q) ||
      row.response?.toLowerCase().includes(q)
    );
  });

  const formatScoreBadge = (val) => {
    if (val === undefined || val === null) return "bg-gray-100 text-gray-600";
    if (val >= 0.8) return "bg-emerald-100 text-emerald-800";
    if (val >= 0.5) return "bg-amber-100 text-amber-800";
    return "bg-red-100 text-red-800";
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{evaluation.name}</h1>
            <p className="mt-1 text-sm text-gray-600">
              Status: <span className="font-semibold uppercase">{evaluation.status}</span> ·{" "}
              Completed: {evaluation.completed_records}/{evaluation.total_records} records
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleExportCsv}
              className="rounded-md border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 cursor-pointer"
            >
              Export CSV
            </button>
            <button
              type="button"
              onClick={handleExportJson}
              className="rounded-md bg-gray-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-gray-900 cursor-pointer"
            >
              Export JSON
            </button>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {metricKeys.map((key) => {
            const rawScore = aggregateScores[key];
            const pct = rawScore !== undefined ? `${(rawScore * 100).toFixed(1)}%` : "N/A";
            return (
              <div key={key} className="rounded-lg border border-gray-200 p-4">
                <div className="text-xs font-medium text-gray-500 uppercase">{key}</div>
                <div className="mt-1 text-2xl font-bold text-gray-900">{pct}</div>
                {rawScore !== undefined && (
                  <div className="text-xs text-gray-500 mt-0.5">
                    Mean score: {rawScore.toFixed(4)}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {chartData.length > 0 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">
            Aggregate Metric Scores (%)
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 24, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v) => [`${v}%`, "Score"]} />
                <Bar dataKey="score" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="bg-white rounded-lg shadow p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-lg font-semibold text-gray-900">
            Per-Record Breakdown ({filteredResults.length})
          </h2>
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter by query or response..."
            className="w-full max-w-xs rounded-md border border-gray-300 px-3 py-1.5 text-sm text-gray-900"
          />
        </div>

        <div className="overflow-x-auto border border-gray-200 rounded-md">
          <table className="min-w-full divide-y divide-gray-200 text-xs">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">#</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Query</th>
                <th className="px-3 py-2 text-left font-semibold text-gray-700">Response</th>
                {metricKeys.map((key) => (
                  <th
                    key={key}
                    className="px-3 py-2 text-left font-semibold text-gray-700 whitespace-nowrap"
                  >
                    {key}
                  </th>
                ))}
                <th className="px-3 py-2 text-right font-semibold text-gray-700">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 bg-white">
              {filteredResults.map((row) => {
                const isExpanded = expandedRow === row.id;
                return (
                  <React.Fragment key={row.id}>
                    <tr className="hover:bg-gray-50">
                      <td className="px-3 py-2 text-gray-500">{row.row_index + 1}</td>
                      <td className="px-3 py-2 text-gray-900 max-w-xs truncate" title={row.query}>
                        {row.query}
                      </td>
                      <td
                        className="px-3 py-2 text-gray-700 max-w-xs truncate"
                        title={row.response}
                      >
                        {row.response}
                      </td>
                      {metricKeys.map((key) => {
                        const val = row.scores?.[key];
                        return (
                          <td key={key} className="px-3 py-2 whitespace-nowrap">
                            <span
                              className={`rounded-full px-2 py-0.5 font-medium ${formatScoreBadge(
                                val
                              )}`}
                            >
                              {val !== undefined ? val.toFixed(2) : "—"}
                            </span>
                          </td>
                        );
                      })}
                      <td className="px-3 py-2 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setExpandedRow(isExpanded ? null : row.id)}
                          className="text-blue-600 hover:underline font-medium cursor-pointer"
                        >
                          {isExpanded ? "Hide" : "Inspect"}
                        </button>
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr className="bg-gray-50">
                        <td colSpan={4 + metricKeys.length} className="p-4 space-y-3">
                          <div>
                            <div className="font-semibold text-gray-700">Full Query:</div>
                            <p className="text-gray-900 whitespace-pre-wrap mt-0.5">{row.query}</p>
                          </div>
                          <div>
                            <div className="font-semibold text-gray-700">Full Response:</div>
                            <p className="text-gray-900 whitespace-pre-wrap mt-0.5">
                              {row.response}
                            </p>
                          </div>
                          <div>
                            <div className="font-semibold text-gray-700">Judge Reasoning:</div>
                            <ul className="mt-1 space-y-1">
                              {metricKeys.map((key) => (
                                <li key={key} className="text-gray-700">
                                  <span className="font-medium text-gray-900">{key}:</span>{" "}
                                  {row.reasoning?.[key] || "No reasoning recorded."}
                                </li>
                              ))}
                            </ul>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default Results;