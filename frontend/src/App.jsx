import React from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import Dashboard from "./pages/Dashboard";
import DatasetUpload from "./pages/DatasetUpload";
import FieldMapping from "./pages/FieldMapping";
import LLMConfiguration from "./pages/LLMConfiguration";
import MetricSelection from "./pages/MetricSelection";
import EvaluationProgress from "./pages/EvaluationProgress";
import Results from "./pages/Results";
import EvaluationHistory from "./pages/EvaluationHistory";

function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <div className="min-h-screen bg-gray-50">
          <nav className="bg-white border-b border-gray-200">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
              <Link to="/" className="text-lg font-bold text-gray-900">
                RAG Evaluation Framework
              </Link>
              <div className="flex items-center gap-5 text-sm font-medium text-gray-600">
                <Link to="/" className="hover:text-gray-900">
                  Dashboard
                </Link>
                <Link to="/upload" className="hover:text-gray-900">
                  Upload
                </Link>
                <Link to="/llm-config" className="hover:text-gray-900">
                  LLM Config
                </Link>
                <Link to="/metrics" className="hover:text-gray-900">
                  Metrics
                </Link>
                <Link to="/history" className="hover:text-gray-900">
                  History
                </Link>
              </div>
            </div>
          </nav>

          <main className="max-w-7xl mx-auto py-8 px-4 sm:px-6 lg:px-8">
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/upload" element={<DatasetUpload />} />
              <Route path="/mapping/:datasetId" element={<FieldMapping />} />
              <Route path="/llm-config" element={<LLMConfiguration />} />
              <Route path="/metrics" element={<MetricSelection />} />
              <Route path="/evaluation/:evaluationId" element={<EvaluationProgress />} />
              <Route path="/results/:evaluationId" element={<Results />} />
              <Route path="/history" element={<EvaluationHistory />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
        </div>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;