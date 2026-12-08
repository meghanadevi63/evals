import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { datasetsApi, evaluationsApi, llmApi } from "../services/api";

const Dashboard = () => {
  const [datasets, setDatasets] = useState([]);
  const [llmConfigs, setLlmConfigs] = useState([]);
  const [evaluations, setEvaluations] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const loadOverview = async () => {
      setLoading(true);
      try {
        const [dsList, cfgList, evalList] = await Promise.all([
          datasetsApi.list(),
          llmApi.listConfigs(),
          evaluationsApi.list(),
        ]);
        if (!active) return;
        setDatasets(dsList);
        setLlmConfigs(cfgList);
        setEvaluations(evalList);
      } catch {
        // Keep dashboard resilient even if backend is still starting
      } finally {
        if (active) setLoading(false);
      }
    };
    loadOverview();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h1 className="text-2xl font-bold text-gray-900">RAG Evaluation Framework</h1>
        <p className="mt-1 text-sm text-gray-600">
          Ingest RAG datasets, map fields, configure LiteLLM judge models, and benchmark retrieval and generation quality.
        </p>

        <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="rounded-lg border border-gray-200 p-4">
            <div className="text-xs font-medium text-gray-500 uppercase">Datasets</div>
            <div className="mt-1 text-3xl font-bold text-gray-900">
              {loading ? "—" : datasets.length}
            </div>
            <Link
              to="/upload"
              className="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline"
            >
              Upload dataset →
            </Link>
          </div>

          <div className="rounded-lg border border-gray-200 p-4">
            <div className="text-xs font-medium text-gray-500 uppercase">LLM Configs</div>
            <div className="mt-1 text-3xl font-bold text-gray-900">
              {loading ? "—" : llmConfigs.length}
            </div>
            <Link
              to="/llm-config"
              className="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline"
            >
              Manage models →
            </Link>
          </div>

          <div className="rounded-lg border border-gray-200 p-4">
            <div className="text-xs font-medium text-gray-500 uppercase">Evaluation Runs</div>
            <div className="mt-1 text-3xl font-bold text-gray-900">
              {loading ? "—" : evaluations.length}
            </div>
            <Link
              to="/metrics"
              className="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline"
            >
              Launch run →
            </Link>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-gray-900">Recent Datasets</h2>
            <Link to="/upload" className="text-xs font-medium text-blue-600 hover:underline">
              + Upload
            </Link>
          </div>

          {datasets.length === 0 ? (
            <p className="text-sm text-gray-500">No datasets uploaded yet.</p>
          ) : (
            <ul className="divide-y divide-gray-200 text-sm">
              {datasets.slice(0, 5).map((ds) => (
                <li key={ds.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <span className="font-medium text-gray-900">{ds.name}</span>
                    <span className="ml-2 text-xs text-gray-500">
                      ({ds.row_count} rows · {ds.file_format.toUpperCase()})
                    </span>
                  </div>
                  <Link
                    to={`/mapping/${ds.id}`}
                    className="text-xs font-medium text-blue-600 hover:underline"
                  >
                    {ds.has_mapping ? "Edit Mapping" : "Map Fields"}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="bg-white rounded-lg shadow p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-gray-900">Recent Evaluations</h2>
            <Link to="/history" className="text-xs font-medium text-blue-600 hover:underline">
              View all
            </Link>
          </div>

          {evaluations.length === 0 ? (
            <p className="text-sm text-gray-500">No evaluations run yet.</p>
          ) : (
            <ul className="divide-y divide-gray-200 text-sm">
              {evaluations.slice(0, 5).map((ev) => (
                <li key={ev.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <span className="font-medium text-gray-900">{ev.name}</span>
                    <span className="ml-2 text-xs uppercase text-gray-500">({ev.status})</span>
                  </div>
                  <Link
                    to={
                      ev.status === "running" || ev.status === "queued"
                        ? `/progress/${ev.id}`
                        : `/results/${ev.id}`
                    }
                    className="text-xs font-medium text-blue-600 hover:underline"
                  >
                    Open →
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;