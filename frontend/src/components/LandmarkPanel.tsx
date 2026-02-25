import "./LandmarkPanel.css";

interface BBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Landmark {
  type: string;
  standard_type: string | null;
  text: string;
  page: number;
  bbox: BBox | null;
}

/** Maps known tag types to a CSS color class suffix. */
const TAG_COLORS: Record<string, string> = {
  h1: "blue", h2: "indigo", h3: "violet", h4: "violet",
  h5: "violet", h6: "violet", p: "gray", span: "gray",
  l: "amber", li: "amber", lbl: "amber", lbody: "amber",
  table: "emerald", tr: "emerald", td: "emerald", th: "emerald",
  thead: "emerald", tbody: "emerald",
  figure: "rose", caption: "rose",
  link: "sky", annot: "sky",
  document: "slate", part: "slate", sect: "slate", div: "slate",
  art: "slate", blockquote: "slate",
  toc: "orange", toci: "orange",
};

function tagColor(type: string): string {
  return TAG_COLORS[type.toLowerCase()] ?? "default";
}

interface Props {
  landmarks: Landmark[];
  loading: boolean;
  error: string | null;
}

export default function LandmarkPanel({ landmarks, loading, error }: Props) {
  return (
    <div className="landmark-panel">
      <h2 className="landmark-title">Structure Tags</h2>

      {loading && (
        <div className="landmark-loading">
          <span className="landmark-spinner" aria-hidden="true" />
          <p>Reading tags…</p>
        </div>
      )}

      {error && (
        <p className="landmark-error">{error}</p>
      )}

      {!loading && !error && landmarks.length === 0 && (
        <div className="landmark-empty">
          <p>No structure tags found.</p>
          <p className="landmark-empty-sub">
            This PDF does not contain an existing tag tree.
          </p>
        </div>
      )}

      {!loading && !error && landmarks.length > 0 && (
        <ul className="landmark-list">
          {landmarks.map((lm, i) => (
            <li key={i} className="landmark-item">
              <span className={`landmark-badge badge-${tagColor(lm.standard_type ?? lm.type)}`}>
                {lm.type}
              </span>
              <span className="landmark-text">{lm.text}</span>
              <span className="landmark-page">p.{lm.page}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export { tagColor };
