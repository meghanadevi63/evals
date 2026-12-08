import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { datasetsApi } from "../services/api";
import { useApp } from "../context/AppContext";

const FieldMapping = () => {
  const { datasetId } = useParams();
  const navigate = useNavigate();
  const { currentDataset, setCurrentDataset, setFieldMapping } = useApp();

  const [dataset, setDataset] = useState(currentDataset);
  const [records, setRecords] = useState([]);
  const [queryField, setQueryField] = useState("");
  const [responseField, setResponseField] = useState("");
  const [contextsField, setContextsField] = useState("");
  const [groundTruthField, setGroundTruthField] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [detail, sampleRows] = await Promise.all([
          datasetsApi.getDetail(datasetId),
          datasetsApi.getRecords(datasetId, 5, 0),
        ]);
        if (!active) return;

        setDataset(detail);
        setCurrentDataset(detail);
        setRecords(sampleRows);

        const existing = detail.mapping;
        const suggested = detail.suggested_mapping || {};

        setQueryField(existing?.query_field || suggested.query || "");
        setResponseField(existing?.response_field || suggested.response || "");
        setContextsField(existing?.contexts_field || suggested.contexts || "");
        setGroundTruthField(
          existing?.ground_truth_field || suggested.ground_truth || ""
        );
      } catch (err) {
        if (!active) return;
        setError(
          err?.response?.data?.error_message ||
            err.message ||
            "Failed to load dataset details."
        );
      } finally {
        if (active) setLoading(false);
      }
    };

    if (datasetId) load();
    return () => {
      active = false;
    };
  }, [datasetId, setCurrentDataset]);

  const handleSaveMapping = async (e) => {
    e.preventDefault();
    setSavedNotice(false);
    setError(null);

    if (!queryField || !responseField) {
      setError("Both Query Field and Response Field are required.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        query_field: queryField,
        response_field: responseField,
        contexts_field: contextsField || null,
        ground_truth_field: groundTruthField || null,
        metadata_fields: {},
      };
      const saved = await datasetsApi.saveMapping(datasetId, payload);
      setFieldMapping(saved);
      setSavedNotice(true);
    } catch (err) {
      setError(
        err?.response?.data?.error_message ||
          err.message ||
          "Failed to save field mapping."
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <p className="text-sm text-gray-600">Loading dataset schema and preview...</p>
      </div>
    );
  }

  const columns = dataset?.columns || [];
  const firstRow = records[0]?.raw_data || {};

  const renderPreviewValue = (colName) => {
    if (!colName) return <span className="text-gray-400 italic">Not mapped</span>;
    const val = firstRow[colName];
    if (val === undefined || val === null) {
      return <span className="text-gray-400 italic">Empty</span>;
    }
    return typeof val === "object" ? JSON.stringify(val) : String(val);
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h1 className="text-2xl font-bold text-gray-900">Field Mapping</h1>
        {dataset && (
          <p className="mt-1 text-sm text-gray-600">
            Dataset: <span className="font-semibold text-gray-900">{dataset.name}</span> ({dataset.row_count} rows)
          </p>
        )}

        <form onSubmit={handleSaveMapping} className="mt-6 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Query / Question Field <span className="text-red-500">*</span>
              </label>
              <select
                value={queryField}
                onChange={(e) => setQueryField(e.target.value)}
                className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
              >
                <option value="">-- Select column --</option>
                {columns.map((col) => (
                  <option key={col} value={col}>
                    {col}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Generated Response / Answer Field <span className="text-red-500">*</span>
              </label>
              <select
                value={responseField}
                onChange={(e) => setResponseField(e.target.value)}
                className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
              >
                <option value="">-- Select column --</option>
                {columns.map((col) => (
                  <option key={col} value={col}>
                    {col}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Retrieved Contexts Field (optional)
              </label>
              <select
                value={contextsField}
                onChange={(e) => setContextsField(e.target.value)}
                className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
              >
                <option value="">-- None --</option>
                {columns.map((col) => (
                  <option key={col} value={col}>
                    {col}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Ground Truth / Expected Answer Field (optional)
              </label>
              <select
                value={groundTruthField}
                onChange={(e) => setGroundTruthField(e.target.value)}
                className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
              >
                <option value="">-- None --</option>
                {columns.map((col) => (
                  <option key={col} value={col}>
                    {col}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {error && (
            <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {savedNotice && (
            <div className="rounded-md bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-800">
              Field mapping saved to database.
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
            >
              {saving ? "Saving Mapping..." : "Save Mapping"}
            </button>
            <button
              type="button"
              onClick={() => navigate("/llm-config")}
              className="rounded-md bg-gray-800 px-4 py-2 text-sm font-medium text-white hover:bg-gray-900 cursor-pointer"
            >
              Continue to LLM Config →
            </button>
          </div>
        </form>
      </div>

      <div className="bg-white rounded-lg shadow p-6 space-y-3">
        <h2 className="text-lg font-semibold text-gray-900">
          Sample Record #1 Preview
        </h2>
        <dl className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div className="border border-gray-200 rounded-md p-3">
            <dt className="font-medium text-gray-500">Query</dt>
            <dd className="mt-1 text-gray-900 break-words">{renderPreviewValue(queryField)}</dd>
          </div>
          <div className="border border-gray-200 rounded-md p-3">
            <dt className="font-medium text-gray-500">Response</dt>
            <dd className="mt-1 text-gray-900 break-words">{renderPreviewValue(responseField)}</dd>
          </div>
          <div className="border border-gray-200 rounded-md p-3">
            <dt className="font-medium text-gray-500">Contexts</dt>
            <dd className="mt-1 text-gray-900 break-words">{renderPreviewValue(contextsField)}</dd>
          </div>
          <div className="border border-gray-200 rounded-md p-3">
            <dt className="font-medium text-gray-500">Ground Truth</dt>
            <dd className="mt-1 text-gray-900 break-words">{renderPreviewValue(groundTruthField)}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
};

export default FieldMapping;