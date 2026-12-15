import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useLoad } from "../useLoad";
import { ClassificationBadge, PiiBadge } from "./Badges";

export default function CatalogPage() {
  const [q, setQ] = useState("");
  const [domain, setDomain] = useState("");
  const [classification, setClassification] = useState("");
  const domains = useLoad(api.domains, []);
  const assets = useLoad(
    () => api.assets({ q, domain_id: domain, classification }),
    [q, domain, classification],
  );
  const domainName = (id: number | null) =>
    domains.data?.find((d) => d.id === id)?.name ?? "—";

  return (
    <>
      <h1>Каталог даних</h1>
      <div className="filters">
        <input
          placeholder="Пошук за назвою або описом…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select value={domain} onChange={(e) => setDomain(e.target.value)}>
          <option value="">Усі домени</option>
          {domains.data?.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        <select value={classification} onChange={(e) => setClassification(e.target.value)}>
          <option value="">Будь-яка класифікація</option>
          <option value="public">Публічні</option>
          <option value="internal">Внутрішні</option>
          <option value="confidential">Конфіденційні</option>
          <option value="restricted">Обмежені</option>
        </select>
      </div>
      {assets.error && <p className="error">Не вдалося завантажити: {assets.error}</p>}
      <table>
        <thead>
          <tr>
            <th>Актив</th>
            <th>Тип</th>
            <th>Домен</th>
            <th>Класифікація</th>
          </tr>
        </thead>
        <tbody>
          {assets.data?.map((a) => (
            <tr key={a.id}>
              <td>
                <Link to={`/assets/${a.id}`}>{a.name}</Link>
                <div className="muted">{a.qualified_name}</div>
              </td>
              <td>{a.asset_type}</td>
              <td>{domainName(a.domain_id)}</td>
              <td>
                <ClassificationBadge value={a.classification} /> <PiiBadge show={a.contains_pii} />
              </td>
            </tr>
          ))}
          {assets.data?.length === 0 && (
            <tr>
              <td colSpan={4} className="muted">
                Нічого не знайдено
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
