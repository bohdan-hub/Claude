import type { Classification } from "../api";

const LABELS: Record<Classification, string> = {
  public: "Публічні",
  internal: "Внутрішні",
  confidential: "Конфіденційні",
  restricted: "Обмежені",
};

export function ClassificationBadge({ value }: { value: Classification }) {
  return <span className={`badge badge-${value}`}>{LABELS[value]}</span>;
}

export function PiiBadge({ show }: { show: boolean }) {
  return show ? <span className="badge badge-pii">PII</span> : null;
}
