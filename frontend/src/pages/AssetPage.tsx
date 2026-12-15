import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useLoad } from "../useLoad";
import { ClassificationBadge, PiiBadge } from "./Badges";

export default function AssetPage() {
  const id = Number(useParams().id);
  const asset = useLoad(() => api.asset(id), [id]);
  const quality = useLoad(() => api.quality(id), [id]);
  const lineage = useLoad(() => api.lineage(id), [id]);
  const users = useLoad(api.users, []);
  const terms = useLoad(api.glossary, []);

  if (asset.error) return <p className="error">{asset.error}</p>;
  const a = asset.data;
  if (!a) return <p className="muted">Завантаження…</p>;

  const person = (uid: number | null) => users.data?.find((u) => u.id === uid)?.full_name ?? "—";
  const nodeName = (nid: number) =>
    lineage.data?.nodes.find((n) => n.id === nid)?.qualified_name ?? `#${nid}`;
  const upstream = lineage.data?.edges.filter((e) => e.downstream_id === id) ?? [];
  const downstream = lineage.data?.edges.filter((e) => e.upstream_id === id) ?? [];
  const q = quality.data;

  return (
    <>
      <p>
        <Link to="/">← Каталог</Link>
      </p>
      <h1>
        {a.name} <ClassificationBadge value={a.classification} /> <PiiBadge show={a.contains_pii} />
      </h1>
      <p className="muted">
        {a.qualified_name} · {a.asset_type}
      </p>
      <p>{a.description ?? <span className="muted">Без опису</span>}</p>

      <div className="cards">
        <section className="card">
          <h3>Відповідальні</h3>
          <p>Власник: {person(a.owner_id)}</p>
          <p>Стюард: {person(a.steward_id)}</p>
        </section>
        <section className="card">
          <h3>Якість даних</h3>
          {q && q.rules > 0 ? (
            <>
              <p className="score">{q.score === null ? "—" : `${q.score}%`}</p>
              <p className="muted">
                правил: {q.rules} · ✓ {q.passed} · ✗ {q.failed} · не запускались: {q.not_run}
              </p>
            </>
          ) : (
            <p className="muted">Правил ще немає</p>
          )}
        </section>
        <section className="card">
          <h3>Терміни глосарія</h3>
          {a.glossary_term_ids.length === 0 && <p className="muted">Не прив'язано</p>}
          {a.glossary_term_ids.map((tid) => (
            <span key={tid} className="chip">
              {terms.data?.find((t) => t.id === tid)?.name ?? `#${tid}`}
            </span>
          ))}
        </section>
      </div>

      <h2>Структура</h2>
      {a.columns.length === 0 ? (
        <p className="muted">Колонки не описано</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Колонка</th>
              <th>Тип</th>
              <th>Опис</th>
            </tr>
          </thead>
          <tbody>
            {a.columns.map((c) => (
              <tr key={c.id}>
                <td>
                  {c.name} <PiiBadge show={c.is_pii} />
                </td>
                <td>{c.data_type}</td>
                <td>{c.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Походження (lineage)</h2>
      <div className="lineage">
        <div>
          <h4>Звідки</h4>
          {upstream.length === 0 && <p className="muted">—</p>}
          {upstream.map((e) => (
            <p key={e.id}>
              <Link to={`/assets/${e.upstream_id}`}>{nodeName(e.upstream_id)}</Link>
            </p>
          ))}
        </div>
        <div className="lineage-self">{a.qualified_name}</div>
        <div>
          <h4>Куди</h4>
          {downstream.length === 0 && <p className="muted">—</p>}
          {downstream.map((e) => (
            <p key={e.id}>
              <Link to={`/assets/${e.downstream_id}`}>{nodeName(e.downstream_id)}</Link>
            </p>
          ))}
        </div>
      </div>
    </>
  );
}
