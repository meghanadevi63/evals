import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { evaluationsApi } from "../services/api";
import { useApp } from "../context/AppContext";

const TERMINAL_STATUSES = new Set(["completed", "completed_with_errors", "failed"]);

const EvaluationProgress = () => {
  const { evaluationId } = useParams();
  const navigate = useNavigate();
  const { activeEvaluation, setActiveEvaluation } = useApp();

  const [evaluation, setEvaluation] = useState(activeEvaluation);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!evaluationId) return;
    let active = true;
    let timerId = null;

    const poll = async () => {
      try {
        const data = await evaluationsApi.get(evaluationId);
        if (!active) return;
        setEvaluation(data);
        setActiveEvaluation(data);

        if (!TERMINAL_STATUSES.has(data.status)) {
          timerId = setTimeout(poll, 2000);
        }
      } catch (err) {
        if (!active) return;
        setError(
          err?.response?.data?.error_message ||
            err.message ||
            "Failed to fetch evaluation status."
        );
      }
    };

    poll();
    return () => {
      active = false;
      if (timerId) clearTimeout(timerId);
    };
  }, [evaluationId, setActiveEvaluation]);

  const total = evaluation?.total_records || 0;
  const completed = evaluation?.completed_records || 0;
  const failed = evaluation?.failed_records || 0;
  const processed = completed + failed;
  const pct = total > 0 ? Math.min(100, Math.round((processed / total) * 100)) : 0;
  const isDone = evaluation && TERMINAL_STATUSES.has(evaluation.status);

  return (
    <div className="bg-white rounded-lg shadow p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Evaluation Progress</h1>
          {evaluation && (
            <p className="mt-1 text-sm text-gray-600">
              Run: <span className="font-semibold text-gray-900">{evaluation.name}</span> · Status:{" "}
              <span className="font-semibold uppercase text-blue-700">{evaluation.status}</span>
            </p>
          )}
        </div>

        {isDone && evaluation.status !== "failed" && (
          <button
            type="button"
            onClick={() => navigate(`/results/${evaluation.id}`)}
            className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 cursor-pointer"
          >
            View Results →
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="space-y-2">
        <div className="flex justify-between text-sm text-gray-700">
          <span>
            Processed {processed} of {total} records
          </span>
          <span className="font-semibold">{pct}%</span>
        </div>
        <div className="w-full h-3 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-600 transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      <div className="grid grid-cols-3 gap-4 text-center">
        <div className="rounded-md border border-gray-200 p-3">
          <div className="text-xs text-gray-500">Total Records</div>
          <div className="mt-1 text-xl font-bold text-gray-900">{total}</div>
        </div>
        <div className="rounded-md border border-gray-200 p-3">
          <div className="text-xs text-gray-500">Completed</div>
          <div className="mt-1 text-xl font-bold text-emerald-700">{completed}</div>
        </div>
        <div className="rounded-md border border-gray-200 p-3">
          <div className="text-xs text-gray-500">Failed</div>
          <div className="mt-1 text-xl font-bold text-red-600">{failed}</div>
        </div>
      </div>

      {evaluation?.error_message && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {evaluation.error_message}
        </div>
      )}
    </div>
  );
};

export default EvaluationProgress;