import { useCallback, useEffect, useState } from "react";
import { getHealth } from "../services/cvService.js";

export default function ApiStatus() {
  const [state, setState] = useState({ loading: true, data: null, error: "" });

  const check = useCallback(async () => {
    setState({ loading: true, data: null, error: "" });
    try {
      setState({ loading: false, data: await getHealth(), error: "" });
    } catch (err) {
      setState({ loading: false, data: null, error: err.message });
    }
  }, []);

  useEffect(() => {
    check();
  }, [check]);

  const { loading, data, error } = state;
  const featureCount = data ? (data.features_numeric?.length || 0) + (data.features_categorical?.length || 0) : 0;

  return (
    <div className="panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">KONEKSI</p>
          <h3>Status API</h3>
        </div>
        <button type="button" className="link-btn" onClick={check} disabled={loading}>
          {loading ? "Memeriksa..." : "Periksa ulang"}
        </button>
      </div>

      {loading && <p className="panel-description">Menghubungi API...</p>}

      {data && (
        <>
          <p className="api-line">
            <span className="status-dot"></span> Terhubung · model {data.model}
          </p>
          <div className="chip-row">
            {(data.classes || []).map((c) => (
              <span key={c} className="chip">
                {c}
              </span>
            ))}
          </div>
          <p className="panel-description">
            {featureCount} fitur dibaca per CV ({data.features_numeric?.length || 0} numerik,{" "}
            {data.features_categorical?.length || 0} kategori).
          </p>
          {data.database && <p className="panel-description">Database: {data.database}.</p>}
        </>
      )}

      {error && (
        <>
          <p className="api-line">
            <span className="status-dot off"></span> Tidak terhubung
          </p>
          <p className="panel-description">
            {error} Pastikan backend (port 8000) dan API scoring (port 8001) sudah berjalan.
          </p>
        </>
      )}
    </div>
  );
}
