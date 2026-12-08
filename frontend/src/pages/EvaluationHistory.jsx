import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { evaluationsApi } from "../services/api";

const EvaluationHistory = () => {
  const [evaluations, setEvaluations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const list = await evaluationsApi.list();
        if (active) setEvaluations(list);
      } catch (err) {
        if (active) {
          setError(
            err?.response?.data?.error_message ||
              err.message ||
              "Failed to load evaluation history."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  const statusBadge = (status) => {
    switch (status) {
      case "completed":
        return "bg-emerald-100 text-emerald-800";
      case "completed_with_errors":
        return "bg-amber-100 text-amber-800";
      case "failed":
        return "bg-red-100 text-red-800";
      default:
        return "bg-blue-100 text-blue-800";
    }
  };

  return (
    <div className="bg-white rounded-lg shadow p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Evaluation History</h1>
          <p className="mt-1 text-sm text-gray-600">
            Review past and active RAG evaluation runs and compare aggregate metric scores.
          </p>
        </div>
        <Link
          to="/metrics"
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          + New Evaluation
        </Link>
      </div>

      {error && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-gray-600">Loading evaluation runs...</p>
      ) : evaluations.length === 0 ? (
        <p className="text-sm text-gray-500">
          No evaluation runs recorded yet. Upload a dataset and configure an LLM to start your first run.
        </p>
      ) : (
        <div className="overflow-x-auto border border-gray-200 rounded-md">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs">
              <tr>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Run Name</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Status</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Records</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">
                  Aggregate Scores
                </th>
                <th className="px-4 py-3 text-right font-semibold text-gray-700">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 bg-white">
              {evaluations.map((ev) => {
                const isRunning = ev.status === "running" || ev.status === "queued";
                return (
                  <tr key={ev.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-medium text-gray-900">{ev.name}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium uppercase ${statusBadge(
                          ev.status
                        )}`}
                      >
                        {ev.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-600">
                      {ev.completed_records}/{ev.total_records}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1.5">
                        {Object.entries(ev.aggregate_scores || {}).length === 0 ? (
                          <span className="text-xs text-gray-400">—</span>
                        ) : (
                          Object.entries(ev.aggregate_scores).map(([k, v]) => (
                            <span
                              key={k}
                              className="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-800"
                            >
                              {k}: <strong>{(v * 100).toFixed(0)}%</strong>
                            </span>
                          ))
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={isRunning ? `/progress/${ev.id}` : `/results/${ev.id}`}
                        className="text-blue-600 hover:underline font-medium text-xs"
                      >
                        {isRunning ? "Track Progress →" : "View Results →"}
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default EvaluationHistory;