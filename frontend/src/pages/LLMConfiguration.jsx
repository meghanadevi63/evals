import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { llmApi } from "../services/api";
import { useApp } from "../context/AppContext";

const PROVIDERS = [
  { value: "openai", label: "OpenAI", placeholder: "gpt-4o-mini" },
  { value: "anthropic", label: "Anthropic", placeholder: "claude-3-5-sonnet-latest" },
  { value: "azure", label: "Azure OpenAI", placeholder: "gpt-4o" },
  { value: "ollama", label: "Ollama (Local)", placeholder: "llama3.1" },
  { value: "custom", label: "Custom / OpenAI-Compatible", placeholder: "custom-model" },
];

const LLMConfiguration = () => {
  const navigate = useNavigate();
  const { llmConfig, setLlmConfig } = useApp();

  const [configs, setConfigs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testingId, setTestingId] = useState(null);
  const [testResult, setTestResult] = useState(null);
  const [error, setError] = useState(null);

  const [name, setName] = useState("");
  const [provider, setProvider] = useState("openai");
  const [modelName, setModelName] = useState("gpt-4o-mini");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [temperature, setTemperature] = useState(0);
  const [maxTokens, setMaxTokens] = useState(1024);
  const [isDefault, setIsDefault] = useState(true);

  const loadConfigs = async () => {
    setLoading(true);
    try {
      const list = await llmApi.listConfigs();
      setConfigs(list);
      if (!llmConfig && list.length > 0) {
        const active = list.find((c) => c.is_default) || list[0];
        setLlmConfig(active);
      }
    } catch (err) {
      setError(err?.response?.data?.error_message || err.message || "Failed to load LLM configs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConfigs();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError(null);
    setTestResult(null);

    if (!name.trim() || !modelName.trim()) {
      setError("Configuration name and model name are required.");
      return;
    }

    setSaving(true);
    try {
      const created = await llmApi.createConfig({
        name: name.trim(),
        provider,
        model_name: modelName.trim(),
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
        temperature: Number(temperature),
        max_tokens: Number(maxTokens),
        is_default: isDefault,
      });
      setConfigs((prev) => [created, ...prev]);
      setLlmConfig(created);
      setName("");
      setApiKey("");
    } catch (err) {
      setError(err?.response?.data?.error_message || err.message || "Failed to save configuration.");
    } finally {
      setSaving(false);
    }
  };

  const handleTestConfig = async (cfg) => {
    setTestingId(cfg.id);
    setTestResult(null);
    setError(null);
    try {
      const res = await llmApi.testConnection({ config_id: cfg.id });
      setTestResult({ configId: cfg.id, ...res });
    } catch (err) {
      setError(err?.response?.data?.error_message || err.message || "Connection test failed.");
    } finally {
      setTestingId(null);
    }
  };

  const handleDeleteConfig = async (configId) => {
    setError(null);
    try {
      await llmApi.deleteConfig(configId);
      const remaining = configs.filter((c) => c.id !== configId);
      setConfigs(remaining);
      if (llmConfig?.id === configId) {
        setLlmConfig(remaining[0] || null);
      }
    } catch (err) {
      setError(err?.response?.data?.error_message || err.message || "Failed to delete config.");
    }
  };

  const selectedProviderMeta =
    PROVIDERS.find((p) => p.value === provider) || PROVIDERS[0];

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">LLM Configuration</h1>
            <p className="mt-1 text-sm text-gray-600">
              Configure evaluator/judge models via LiteLLM and test connectivity before running evaluations.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/metrics")}
            className="rounded-md bg-gray-800 px-4 py-2 text-sm font-medium text-white hover:bg-gray-900 cursor-pointer"
          >
            Continue to Metrics →
          </button>
        </div>

        <form onSubmit={handleCreate} className="mt-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Profile Name <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Judge GPT-4o-mini"
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Provider
              </label>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
                className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
              >
                {PROVIDERS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Model Name <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder={selectedProviderMeta.placeholder}
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                API Key (optional if set in environment)
              </label>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="sk-..."
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Custom Base URL (optional)
              </label>
              <input
                type="text"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="http://localhost:11434 or https://..."
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Temperature
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="2"
                value={temperature}
                onChange={(e) => setTemperature(e.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Max Tokens
              </label>
              <input
                type="number"
                min="1"
                max="128000"
                value={maxTokens}
                onChange={(e) => setMaxTokens(e.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>

            <label className="inline-flex items-center gap-2 text-sm text-gray-700 pb-2 cursor-pointer">
              <input
                type="checkbox"
                checked={isDefault}
                onChange={(e) => setIsDefault(e.target.checked)}
                className="rounded border-gray-300"
              />
              Set as default judge model
            </label>
          </div>

          {error && (
            <div className="rounded-md bg-red-50 border border-red-200 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
          >
            {saving ? "Saving..." : "Save LLM Configuration"}
          </button>
        </form>
      </div>

      <div className="bg-white rounded-lg shadow p-6 space-y-4">
        <h2 className="text-lg font-semibold text-gray-900">Saved Configurations</h2>

        {testResult && (
          <div
            className={`rounded-md p-3 text-sm border ${
              testResult.success
                ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                : "bg-red-50 border-red-200 text-red-800"
            }`}
          >
            <div className="font-semibold">
              {testResult.success
                ? `Connected (${testResult.model_used}) in ${testResult.latency_ms} ms`
                : `Connection failed (${testResult.model_used})`}
            </div>
            {testResult.sample_response && (
              <div className="mt-1">Response: {testResult.sample_response}</div>
            )}
            {testResult.error && <div className="mt-1">{testResult.error}</div>}
          </div>
        )}

        {loading ? (
          <p className="text-sm text-gray-600">Loading configurations...</p>
        ) : configs.length === 0 ? (
          <p className="text-sm text-gray-500">No LLM configurations saved yet.</p>
        ) : (
          <div className="divide-y divide-gray-200">
            {configs.map((cfg) => {
              const isSelected = llmConfig?.id === cfg.id;
              return (
                <div
                  key={cfg.id}
                  className="py-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-gray-900">{cfg.name}</span>
                      {cfg.is_default && (
                        <span className="rounded-full bg-blue-100 px-2.5 py-0.5 text-xs font-medium text-blue-800">
                          Default
                        </span>
                      )}
                      {isSelected && (
                        <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                          Active for Run
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-gray-600 mt-1">
                      Provider: <span className="font-medium">{cfg.provider}</span> · Model:{" "}
                      <span className="font-medium">{cfg.model_name}</span> · Temp:{" "}
                      {cfg.temperature} · Key: {cfg.masked_api_key || "Env / None"}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setLlmConfig(cfg)}
                      className="rounded-md border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 cursor-pointer"
                    >
                      Use Model
                    </button>
                    <button
                      type="button"
                      onClick={() => handleTestConfig(cfg)}
                      disabled={testingId === cfg.id}
                      className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50 cursor-pointer"
                    >
                      {testingId === cfg.id ? "Testing..." : "Test Connection"}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteConfig(cfg.id)}
                      className="rounded-md border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 cursor-pointer"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default LLMConfiguration;