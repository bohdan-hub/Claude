import { api } from "../api";
import { useLoad } from "../useLoad";

const STATUS = { draft: "Чернетка", approved: "Затверджено", deprecated: "Застарілий" };

export default function GlossaryPage() {
  const terms = useLoad(api.glossary, []);
  return (
    <>
      <h1>Бізнес-глосарій</h1>
      {terms.error && <p className="error">{terms.error}</p>}
      {terms.data?.map((t) => (
        <section key={t.id} className="card term">
          <h3>
            {t.name} <span className={`badge badge-term-${t.status}`}>{STATUS[t.status]}</span>
          </h3>
          <p>{t.definition}</p>
          {t.synonyms.length > 0 && <p className="muted">Синоніми: {t.synonyms.join(", ")}</p>}
        </section>
      ))}
      {terms.data?.length === 0 && <p className="muted">Термінів ще немає</p>}
    </>
  );
}
