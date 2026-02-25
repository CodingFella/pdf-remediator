import { useRef, useState } from "react";
import type { DragEvent, ChangeEvent } from "react";
import "./UploadForm.css";

type UploadState =
  | { status: "idle" }
  | { status: "dragging" }
  | { status: "uploading" }
  | { status: "error"; message: string };

interface Props {
  onSuccess: (jobId: string, filename: string) => void;
}

const API_URL = "http://localhost:8000/api/upload";

export default function UploadForm({ onSuccess }: Props) {
  const [state, setState] = useState<UploadState>({ status: "idle" });
  const inputRef = useRef<HTMLInputElement>(null);

  async function submitFile(file: File) {
    if (file.type !== "application/pdf") {
      setState({ status: "error", message: "Only PDF files are accepted." });
      return;
    }

    setState({ status: "uploading" });

    const body = new FormData();
    body.append("file", file);

    try {
      const res = await fetch(API_URL, { method: "POST", body });
      const data = await res.json();

      if (!res.ok) {
        setState({ status: "error", message: data.detail ?? "Upload failed." });
        return;
      }

      onSuccess(data.job_id, data.filename);
    } catch {
      setState({ status: "error", message: "Could not reach the server." });
    }
  }

  function onFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) submitFile(file);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setState({ status: "idle" });
    const file = e.dataTransfer.files?.[0];
    if (file) submitFile(file);
  }

  function onDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    if (state.status !== "dragging") setState({ status: "dragging" });
  }

  function onDragLeave(e: DragEvent<HTMLDivElement>) {
    if (!e.currentTarget.contains(e.relatedTarget as Node)) {
      if (state.status === "dragging") setState({ status: "idle" });
    }
  }

  const isDragging = state.status === "dragging";
  const isUploading = state.status === "uploading";

  return (
    <div className="upload-form">
      <div
        className={`drop-zone${isDragging ? " dragging" : ""}${isUploading ? " uploading" : ""}`}
        role="button"
        tabIndex={0}
        aria-label="Drop a PDF here or click to select"
        onClick={() => !isUploading && inputRef.current?.click()}
        onKeyDown={(e) => e.key === "Enter" && !isUploading && inputRef.current?.click()}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          className="sr-only"
          onChange={onFileChange}
          aria-hidden="true"
          tabIndex={-1}
        />

        {isUploading ? (
          <div className="drop-zone-content">
            <span className="spinner" aria-hidden="true" />
            <p className="drop-label">Uploading…</p>
          </div>
        ) : (
          <div className="drop-zone-content">
            <div className="drop-icon-wrap" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 15V3m0 0L8.5 6.5M12 3l3.5 3.5" />
                <path d="M3 17v1.5A2.5 2.5 0 005.5 21h13A2.5 2.5 0 0021 18.5V17" />
              </svg>
            </div>
            <p className="drop-label">
              {isDragging ? "Release to upload" : "Drop your PDF here"}
            </p>
            <p className="drop-sublabel">
              or <span className="drop-link">click to browse</span>
            </p>
            <p className="drop-limit">PDF only · max 50 MB</p>
          </div>
        )}
      </div>

      {state.status === "error" && (
        <div className="alert alert-error" role="alert">
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z" clipRule="evenodd" />
          </svg>
          <span>{state.message}</span>
        </div>
      )}
    </div>
  );
}
