import { useState } from "react";
import UploadForm from "./components/UploadForm";
import PdfViewer from "./components/PdfViewer";
import "./App.css";

type AppState =
  | { mode: "upload" }
  | { mode: "viewing"; jobId: string; filename: string };

const Logo = () => (
  <div className="app-logo">
    <div className="app-logo-icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
        <polyline points="14 2 14 8 20 8" />
      </svg>
    </div>
    <h1>PDF Remediator</h1>
  </div>
);

function App() {
  const [state, setState] = useState<AppState>({ mode: "upload" });

  function handleSuccess(jobId: string, filename: string) {
    setState({ mode: "viewing", jobId, filename });
  }

  function handleReset() {
    setState({ mode: "upload" });
  }

  return (
    <main className={`app${state.mode === "viewing" ? " app--wide" : ""}`}>
      <Logo />
      <div className="app-divider" />

      {state.mode === "upload" && (
        <>
          <p className="app-heading">Remediate a PDF</p>
          <p className="app-sub">
            Upload a document to make it Section&nbsp;508 accessible.
          </p>
          <UploadForm onSuccess={handleSuccess} />
        </>
      )}

      {state.mode === "viewing" && (
        <PdfViewer
          jobId={state.jobId}
          filename={state.filename}
          onReset={handleReset}
        />
      )}
    </main>
  );
}

export default App;
