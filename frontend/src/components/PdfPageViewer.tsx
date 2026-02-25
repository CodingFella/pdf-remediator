import { useEffect, useRef, useState, useCallback } from "react";
import type { Landmark } from "./LandmarkPanel";
import { tagColor } from "./LandmarkPanel";
import "./PdfPageViewer.css";

interface PageInfo {
  width: number;
  height: number;
}

interface PagesInfoResponse {
  page_count: number;
  pages: PageInfo[];
}

interface Props {
  jobId: string;
  landmarks: Landmark[];
}

const DPI = 150;

export default function PdfPageViewer({ jobId, landmarks }: Props) {
  const [pagesInfo, setPagesInfo] = useState<PagesInfoResponse | null>(null);

  useEffect(() => {
    fetch(`http://localhost:8000/api/pages/${jobId}/info`)
      .then((res) => res.json())
      .then(setPagesInfo)
      .catch(() => {});
  }, [jobId]);

  if (!pagesInfo) {
    return (
      <div className="page-viewer-loading">
        <span className="pv-spinner" aria-hidden="true" />
        Loading pages…
      </div>
    );
  }

  return (
    <div className="page-viewer">
      {Array.from({ length: pagesInfo.page_count }, (_, i) => (
        <PageWithOverlays
          key={i}
          jobId={jobId}
          pageNum={i + 1}
          pageInfo={pagesInfo.pages[i]}
          landmarks={landmarks.filter((lm) => lm.page === i + 1)}
        />
      ))}
    </div>
  );
}

function PageWithOverlays({
  jobId,
  pageNum,
  pageInfo,
  landmarks,
}: {
  jobId: string;
  pageNum: number;
  pageInfo: PageInfo;
  landmarks: Landmark[];
}) {
  const imgRef = useRef<HTMLImageElement>(null);
  const [displayWidth, setDisplayWidth] = useState(0);

  const measure = useCallback(() => {
    if (imgRef.current) setDisplayWidth(imgRef.current.clientWidth);
  }, []);

  useEffect(() => {
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [measure]);

  const scale = displayWidth > 0 ? displayWidth / pageInfo.width : 0;
  const imgSrc = `http://localhost:8000/api/pages/${jobId}/${pageNum}?dpi=${DPI}`;

  return (
    <div className="page-wrapper">
      <div className="page-container">
        <img
          ref={imgRef}
          src={imgSrc}
          alt={`Page ${pageNum}`}
          className="page-image"
          onLoad={measure}
        />
        {scale > 0 &&
          landmarks.map((lm, i) =>
            lm.bbox ? (
              <div
                key={i}
                className={`tag-overlay overlay-${tagColor(lm.standard_type ?? lm.type)}`}
                style={{
                  left: lm.bbox.x0 * scale,
                  top: lm.bbox.y0 * scale,
                  width: (lm.bbox.x1 - lm.bbox.x0) * scale,
                  height: (lm.bbox.y1 - lm.bbox.y0) * scale,
                }}
              >
                <span className="tag-label">{lm.type}</span>
              </div>
            ) : null
          )}
      </div>
      <p className="page-number">Page {pageNum}</p>
    </div>
  );
}
