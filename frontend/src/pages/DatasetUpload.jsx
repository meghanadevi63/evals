import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { datasetsApi } from "../services/api";
import { useApp } from "../context/AppContext";

const ACCEPTED_EXTENSIONS = ".json,.jsonl,.csv,.xlsx,.xlsm";

const DatasetUpload = () => {
  const navigate = useNavigate();
  const { setCurrentDataset, setFieldMapping } = useApp();

  const [file, setFile] = useState(null);
  const [datasetName, setDatasetName] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [uploadedDataset, setUploadedDataset] = useState(null);

  const handleFileChange = (selectedFile) => {
    setError(null);
    if (!selectedFile) return;
    setFile(selectedFile);
    if (!datasetName) {
      const baseName = selectedFile.name.replace(/\.[^/.]+$/, "");
      setDatasetName(baseName);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    handleFileChange(dropped);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a JSON, CSV, or Excel file first.");
      return;
    }

    setUploading(true);
    setError(null);
    try {
      const result = await datasetsApi.upload(file, datasetName);
      setUploadedDataset(result);
      setCurrentDataset(result);
      setFieldMapping(null);
    } catch (err) {
      const msg =
        err?.response?.data?.error_message ||
        err?.response?.data?.detail ||
        err.message ||
        "Failed to upload dataset.";
      setError(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleProceedToMapping = () => {
    if (!uploadedDataset?.id) return;
    navigate(`/mapping/${uploadedDataset.id}`);
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h1 className="text-2xl font-bold text-gray-900">Dataset Upload</h1>
        <p className="mt-1 text-sm text-gray-600">
          Upload evaluation records in JSON, JSONL, CSV, or Excel format to inspect columns and map RAG fields.
        </p>

        <form onSubmit={handleUpload} className="mt-6 space-y-5">
          <div>
            <label
              htmlFor="dataset-name"
              className="block text-sm font-medium text-gray-700 mb-1"
            >
              Dataset Name (optional)
            </label>
            <input
              id="dataset-name"
              type="text"
              value={datasetName}
              onChange={(e) => setDatasetName(e.target.value)}
              placeholder="e.g., support_rag_eval_v1"
              className="w-full max-w-md rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
              isDragging
                ? "border-blue-500 bg-blue-50"
                : "border-gray-300 bg-gray-50 hover:border-gray-400"
            }`}
          >
            <input
              id="dataset-file-input"
              type="file"
              accept={ACCEPTED_EXTENSIONS}
              onChange={(e) => handleFileChange(e.target.files?.[0])}
              className="hidden"
            />
            <p className="text-sm font-medium text-gray-700">
              Drag and drop your dataset file here, or{" "}
              <label
                htmlFor="dataset-file-input"
                className="text-blue-600 hover:underline cursor-pointer"
              >
                browse files
              </label>
            </p>
            <p className="mt-1 text-xs text-gray-500">
              Supported formats: .json, .jsonl, .csv, .xlsx, .xlsm
            </p>

            {file && (
              <div className="mt-4 inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-medium text-gray-800 border border-gray-200">
                <span>{file.name}</span>
                <span className="text-gray-400">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={uploading || !file}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
            >
              {uploading ? "Uploading & Parsing..." : "Upload Dataset"}
            </button>
          </div>
        </form>
      </div>

      {uploadedDataset && (
        <div className="bg-white rounded-lg shadow p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                {uploadedDataset.name}
              </h2>
              <p className="text-sm text-gray-600">
                Format: <span className="uppercase font-medium">{uploadedDataset.file_format}</span> ·{" "}
                Rows: <span className="font-medium">{uploadedDataset.row_count}</span> ·{" "}
                Columns: <span className="font-medium">{uploadedDataset.columns?.length || 0}</span>
              </p>
            </div>
            <button
              type="button"
              onClick={handleProceedToMapping}
              className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 cursor-pointer"
            >
              Configure Field Mapping →
            </button>
          </div>

          {uploadedDataset.sample_records?.length > 0 && (
            <div className="overflow-x-auto border border-gray-200 rounded-md">
              <table className="min-w-full divide-y divide-gray-200 text-xs">
                <thead className="bg-gray-50">
                  <tr>
                    {uploadedDataset.columns.map((col) => (
                      <th
                        key={col}
                        className="px-3 py-2 text-left font-semibold text-gray-700 whitespace-nowrap"
                      >
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 bg-white">
                  {uploadedDataset.sample_records.map((row, idx) => (
                    <tr key={idx}>
                      {uploadedDataset.columns.map((col) => {
                        const val = row[col];
                        const displayVal =
                          typeof val === "object" && val !== null
                            ? JSON.stringify(val)
                            : String(val ?? "");
                        return (
                          <td
                            key={col}
                            className="px-3 py-2 text-gray-700 max-w-xs truncate"
                            title={displayVal}
                          >
                            {displayVal}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default DatasetUpload;