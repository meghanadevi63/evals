import React, { createContext, useContext, useState } from "react";

const AppContext = createContext(null);

export const AppProvider = ({ children }) => {
  const [currentDataset, setCurrentDataset] = useState(null);
  const [fieldMapping, setFieldMapping] = useState(null);
  const [llmConfig, setLlmConfig] = useState(null);
  const [selectedMetrics, setSelectedMetrics] = useState([]);
  const [lastCompletedRunId, setLastCompletedRunId] = useState(null);

  return (
    <AppContext.Provider
      value={{
        currentDataset,
        setCurrentDataset,
        fieldMapping,
        setFieldMapping,
        llmConfig,
        setLlmConfig,
        selectedMetrics,
        setSelectedMetrics,
        lastCompletedRunId,
        setLastCompletedRunId,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used within an AppProvider");
  }
  return ctx;
};