export default function SourceTag({ source }) {
  if (source === "llm") {
    return (
      <span className="tag ok" title="CV ini dibaca oleh LLM">
        LLM
      </span>
    );
  }
  if (source === "rule_based_fallback") {
    return (
      <span className="tag warn" title="LLM gagal, CV ini dibaca dengan aturan">
        Aturan (LLM gagal)
      </span>
    );
  }
  return null;
}
