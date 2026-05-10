import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { Layout } from "./components/Layout";
import { DiagnosePage } from "./pages/DiagnosePage";
import { EvaluationPage } from "./pages/EvaluationPage";

function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<DiagnosePage />} />
          <Route path="/evaluation" element={<EvaluationPage />} />
        </Routes>
      </Layout>
    </Router>
  );
}

export default App;
