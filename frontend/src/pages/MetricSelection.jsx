import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { datasetsApi, evaluationsApi, llmApi, metricsApi } from "../services/api";
import { useApp } from "../context/AppContext";

const MetricSelection = () => {
  const navigate = useNavigate();
  const { currentDataset, setCurrentDataset, llmConfig, setActiveEvaluation } = useApp();

  const [datasets, setDatasets] = useState([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState(currentDataset?.id || "");
  const [datasetDetail, setDatasetDetail] = useState(null);

  const [llmConfigs, setLlmConfigs] = useState([]);
  const [selectedLlmId, setSelectedLlmId] = useState(llmConfig?.id || "");

  const [catalog, setCatalog] = useState([]);
  const [selectedMetrics, setSelectedMetrics] = useState(["faithfulness", "answer_relevancy"]);
  const [evalName, setEvalName] = useState("");
  const [sampleLimit, setSampleLimit] = useState("");

  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    const init = async () => {
      setLoading(true);
      try {
        const [dsList, cfgList, metricList] = await Promise.all([
          datasetsApi.list(),
          llmApi.listConfigs(),
          metricsApi.listCatalog(),
        ]);
        if (!active) return;

        setDatasets(dsList);
        setLlmConfigs(cfgList);
        setCatalog(metricList);

        if (!selectedDatasetId && dsList.length > 0) {
          setSelectedDatasetId(dsList[0].id);
        }
        if (!selectedLlmId && cfgList.length > 0) {
          const defCfg = cfgList.find((c) => c.is_default) || cfgList[0];
          setSelectedLlmId(defCfg.id);
        }
      } catch (err) {
        if (!active) return;
        setError(err?.response?.data?.error_message || err.message || "Failed to load setup data.");
      } finally {
        if (active) setLoading(false);
      }
    };
    init();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedDatasetId) {
      setDatasetDetail(null);
      return;
    }
    let active = true;
    datasetsApi
      .getDetail(selectedDatasetId)
      .then((detail) => {
        if (active) setDatasetDetail(detail);
      })
      .catch(() => {
        if (active) setDatasetDetail(null);
      });
    return () => {
      active = false;
    };
  }, [selectedDatasetId]);

  const activeMapping =
    datasetDetail?.mapping ||
    datasetDetail?.field_mapping ||
    datasetDetail?.column_mappings ||
    null;

  const suggestedMapping = datasetDetail?.suggested_mapping || {};

  const queryField =
    activeMapping?.query_field || activeMapping?.query || suggestedMapping?.query || "";
  const responseField =
    activeMapping?.response_field ||
    activeMapping?.response ||
    suggestedMapping?.response ||
    "";
  const hasContexts = Boolean(
    activeMapping?.contexts_field ||
      activeMapping?.contexts ||
      suggestedMapping?.contexts
  );
  const hasGroundTruth = Boolean(
    activeMapping?.ground_truth_field ||
      activeMapping?.ground_truth ||
      suggestedMapping?.ground_truth
  );

  const isMetricDisabled = (metric) => {
    if (metric.requires_contexts && !hasContexts) return true;
    if (metric.requires_ground_truth && !hasGroundTruth) return true;
    return false;
  };

  const toggleMetric = (key) => {
    setSelectedMetrics((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key]
    );
  };

  const handleDatasetChange = (nextId) => {
    setSelectedDatasetId(nextId);
    const matched = datasets.find((ds) => ds.id === nextId);
    if (matched && setCurrentDataset) {
      setCurrentDataset(matched);
    }
  };

  const handleStartEvaluation = async (e) => {
    e.preventDefault();
    setError(null);

    if (!selectedDatasetId) {
      setError("Please select a dataset.");
      return;
    }
    if (!activeMapping) {
      setError("Selected dataset has no saved field mapping. Configure mapping first.");
      return;
    }
    if (!selectedLlmId) {
      setError("Please select an LLM configuration.");
      return;
    }
    if (selectedMetrics.length === 0) {
      setError("Select at least one evaluation metric.");
      return;
    }

    setStarting(true);
    try {
      const created = await evaluationsApi.start({
        dataset_id: selectedDatasetId,
        llm_config_id: selectedLlmId,
        metric_keys: selectedMetrics,
        name: evalName.trim() || null,
        sample_limit: sampleLimit ? Number(sampleLimit) : null,
      });
      setActiveEvaluation?.(created);
      navigate(`/progress/${created.id}`);
    } catch (err) {
      setError(
        err?.response?.data?.error_message ||
          err.message ||
          "Failed to start evaluation."
      );
    } finally {
      setStarting(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <p className="text-sm text-gray-600">Loading datasets, LLM configs, and metrics...</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Metric Selection & Run</h1>
        <p className="mt-1 text-sm text-gray-600">
          Choose your mapped dataset, evaluator LLM, and metrics to launch an evaluation run.
        </p>
      </div>

      <form onSubmit={handleStartEvaluation} className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Dataset
            </label>
            <select
              value={selectedDatasetId}
              onChange={(e) => handleDatasetChange(e.target.value)}
              className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
            >
              <option value="">-- Select dataset --</option>
              {datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.name} ({ds.row_count} rows)
                </option>
              ))}
            </select>
            {datasetDetail && (
              <p className="mt-1 text-xs text-gray-500">
                Mapping:{" "}
                {activeMapping
                  ? `query=${queryField || "none"}, response=${responseField || "none"}`
                  : "Not mapped yet"}
              </p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Evaluator LLM Configuration
            </label>
            <select
              value={selectedLlmId}
              onChange={(e) => setSelectedLlmId(e.target.value)}
              className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
            >
              <option value="">-- Select LLM config --</option>
              {llmConfigs.map((cfg) => (
                <option key={cfg.id} value={cfg.id}>
                  {cfg.name} ({cfg.model_name})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Run Name (optional)
            </label>
            <input
              type="text"
              value={evalName}
              onChange={(e) => setEvalName(e.target.value)}
              placeholder="e.g., Baseline RAG Run #1"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Sample Row Limit (optional, leave blank for all rows)
            </label>
            <input
              type="number"
              min="1"
              max="5000"
              value={sampleLimit}
              onChange={(e) => setSampleLimit(e.target.value)}
              placeholder="All rows"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            />
          </div>
        </div>

        <div className="space-y-3">
          <h2 className="text-base font-semibold text-gray-900">Metrics</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {catalog.map((m) => {
              const disabled = isMetricDisabled(m);
              const checked = selectedMetrics.includes(m.key) && !disabled;

              return (
                <label
                  key={m.key}
                  className={`flex items-start gap-3 rounded-lg border p-3.5 transition-colors ${
                    disabled
                      ? "border-gray-200 bg-gray-50 opacity-60 cursor-not-allowed"
                      : checked
                      ? "border-blue-500 bg-blue-50/40 cursor-pointer"
                      : "border-gray-200 bg-white hover:border-gray-300 cursor-pointer"
                  }`}
                >
                  <input
                    type="checkbox"
                    disabled={disabled}
                    checked={checked}
                    onChange={() => toggleMetric(m.key)}
                    className="mt-1 rounded border-gray-300"
                  />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-gray-900">{m.name}</span>
                      <span className="rounded bg-gray-100 px-2 py-0.5 text-[11px] font-medium text-gray-700 uppercase">
                        {m.framework}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-gray-600">{m.description}</p>
                    <div className="mt-1.5 flex flex-wrap gap-2 text-[11px]">
                      {m.requires_contexts && (
                        <span
                          className={
                            hasContexts ? "text-emerald-700" : "text-amber-700 font-medium"
                          }
                        >
                          {hasContexts ? "✓ Contexts mapped" : "! Needs contexts mapping"}
                        </span>
                      )}
                      {m.requires_ground_truth && (
                        <span
                          className={
                            hasGroundTruth ? "text-emerald-700" : "text-amber-700 font-medium"
                          }
                        >
                          {hasGroundTruth
                            ? "✓ Ground truth mapped"
                            : "! Needs ground truth mapping"}
                        </span>
                      )}
                    </div>
                  </div>
                </label>
              );
            })}
          </div>
        </div>

        {error && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={starting}
          className="rounded-md bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
        >
          {starting ? "Starting Evaluation..." : "Run Evaluation"}
        </button>
      </form>
    </div>
  );
};

export default MetricSelection;