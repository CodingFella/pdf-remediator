import { useEffect, useState } from "react";
import LandmarkPanel from "./LandmarkPanel";
import type { Landmark } from "./LandmarkPanel";
import PdfPageViewer from "./PdfPageViewer";
import "./PdfViewer.css";

interface Props {
  jobId: string;
  filename: string;
  onReset: () => void;
}

export default function PdfViewer({ jobId, filename, onReset }: Props) {
  const [landmarks, setLandmarks] = useState<Landmark[]>([]);
  const [landmarksLoading, setLandmarksLoading] = useState(true);
  const [landmarksError, setLandmarksError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const res = await fetch(`http://localhost:8000/api/landmarks/${jobId}`);
        const data = await res.json();
        if (cancelled) return;
        if (!res.ok) {
          setLandmarksError(data.detail ?? "Failed to load landmarks.");
        } else {
          setLandmarks(data);
        }
      } catch {
        if (!cancelled) setLandmarksError("Could not reach the server.");
      } finally {
        if (!cancelled) setLandmarksLoading(false);
      }
    }

    load();
    return () => { cancelled = true; };
  }, [jobId]);

  return (
    <div className="pdf-viewer">
      <div className="viewer-bar">
        <div className="viewer-bar-info">
          <div className="viewer-file-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
              <polyline points="14 2 14 8 20 8" />
            </svg>
          </div>
          <div>
            <p className="viewer-filename">{filename}</p>
            <p className="viewer-job-id">Job&nbsp;<code>{jobId}</code></p>
          </div>
        </div>
        <button className="btn-reset" onClick={onReset}>
          Upload another
        </button>
      </div>

      <div className="viewer-split">
        <LandmarkPanel
          landmarks={landmarks}
          loading={landmarksLoading}
          error={landmarksError}
        />
        <PdfPageViewer jobId={jobId} landmarks={landmarks} />
      </div>
    </div>
  );
}
