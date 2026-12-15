import { useState } from "react";
import LabelChip from "./LabelChip.jsx";
import ResultDetail from "./ResultDetail.jsx";
import SourceTag from "./SourceTag.jsx";
import { extOf, formatTime } from "../utils/format.js";

export default function ResultItem({ record, rank, compact = false, onRemove }) {
  const [open, setOpen] = useState(false);
  const ext = extOf(record.file).replace(".", "").toUpperCase() || "CV";

  return (
    <div className="result-block">
      <div className="history-item">
        {rank != null && <span className="rank">#{rank}</span>}
        <div className="file-badge">{ext}</div>
        <div className="history-info">
          <strong title={record.nama || record.file}>{record.nama || record.file}</strong>
          <small>
            {record.file} · {formatTime(record.time)}
          </small>
        </div>
        {record.score != null && <span className="score-num">{record.score}</span>}
        <SourceTag source={record.source} />
        <LabelChip label={record.label} />
        {!compact && (
          <button type="button" className="link-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Tutup" : "Detail"}
          </button>
        )}
        {onRemove && (
          <button type="button" className="link-btn danger" onClick={() => onRemove(record.id)}>
            Hapus
          </button>
        )}
      </div>
      {open && <ResultDetail record={record} />}
    </div>
  );
}
