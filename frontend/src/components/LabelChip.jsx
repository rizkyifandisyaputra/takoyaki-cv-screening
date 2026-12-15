import { labelText } from "../utils/format.js";

export default function LabelChip({ label }) {
  return <span className={`history-status ${label === "ERROR" ? "error" : label}`}>{labelText(label)}</span>;
}
