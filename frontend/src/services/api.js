import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1",
  headers: {
    Accept: "application/json",
  },
});

export const datasetsApi = {
  upload: async (file, name) => {
    const formData = new FormData();
    formData.append("file", file);
    if (name && name.trim()) {
      formData.append("name", name.trim());
    }
    const { data } = await api.post("/datasets/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  list: async () => {
    const { data } = await api.get("/datasets");
    return data;
  },

  getDetail: async (datasetId) => {
    const { data } = await api.get(`/datasets/${datasetId}`);
    return data;
  },

  getRecords: async (datasetId, limit = 10, offset = 0) => {
    const { data } = await api.get(`/datasets/${datasetId}/records`, {
      params: { limit, offset },
    });
    return data;
  },

  saveMapping: async (datasetId, payload) => {
    const { data } = await api.put(`/datasets/${datasetId}/mapping`, payload);
    return data;
  },

  remove: async (datasetId) => {
    await api.delete(`/datasets/${datasetId}`);
  },
};


export const llmApi = {
  listConfigs: async () => {
    const { data } = await api.get("/llm/configs");
    return data;
  },

  createConfig: async (payload) => {
    const { data } = await api.post("/llm/configs", payload);
    return data;
  },

  updateConfig: async (configId, payload) => {
    const { data } = await api.patch(`/llm/configs/${configId}`, payload);
    return data;
  },

  deleteConfig: async (configId) => {
    await api.delete(`/llm/configs/${configId}`);
  },

  testConnection: async (payload) => {
    const { data } = await api.post("/llm/test-connection", payload);
    return data;
  },
};

export const metricsApi = {
  listCatalog: async () => {
    const { data } = await api.get("/metrics");
    return data;
  },
};

export const evaluationsApi = {
  start: async (payload) => {
    const { data } = await api.post("/evaluations", payload);
    return data;
  },

  list: async () => {
    const { data } = await api.get("/evaluations");
    return data;
  },

  get: async (evaluationId) => {
    const { data } = await api.get(`/evaluations/${evaluationId}`);
    return data;
  },

  getResults: async (evaluationId, limit = 100, offset = 0) => {
    const { data } = await api.get(`/evaluations/${evaluationId}/results`, {
      params: { limit, offset },
    });
    return data;
  },
};

export default api;