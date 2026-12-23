"use client";

export function Tile({
  label,
  value,
  color,
}: {
  label: string;
  value: React.ReactNode;
  color?: "good" | "warn" | "crit";
}) {
  const colorVar = color ? `var(--${color})` : "var(--ink)";
  return (
    <div className="bg-panel border border-line rounded-xl px-[18px] py-4">
      <div className="text-[12.5px] text-sub font-semibold tracking-wide">{label.toUpperCase()}</div>
      <div className="font-mono text-[28px] font-semibold mt-1" style={{ color: colorVar }}>
        {value}
      </div>
    </div>
  );
}

export function TilesRow({ children }: { children: React.ReactNode }) {
  return <div className="grid grid-cols-4 gap-4">{children}</div>;
}

export function Panel({
  title,
  children,
}: {
  title?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="bg-panel border border-line rounded-xl p-[18px] flex-1">
      {title && <div className="font-semibold text-sm mb-2.5">{title}</div>}
      {children}
    </div>
  );
}

export function PrimaryButton({
  children,
  onClick,
  disabled,
  type = "button",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className="border-none bg-ink text-bg px-[18px] py-2.5 rounded-lg font-semibold text-sm cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
    >
      {children}
    </button>
  );
}

export function SegmentedToggle<T extends string>({
  value,
  onChange,
  options,
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
}) {
  return (
    <div className="flex bg-panel border border-line rounded-lg overflow-hidden text-[13px]">
      {options.map((opt) => (
        <button
          key={opt.value}
          type="button"
          onClick={() => onChange(opt.value)}
          className="border-none px-3.5 py-2.5 cursor-pointer font-semibold"
          style={{
            background: value === opt.value ? "var(--accent)" : "transparent",
            color: value === opt.value ? "#fff" : "var(--sub)",
          }}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}

export function WarnBanner({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="rounded-[10px] px-4 py-3 text-[13.5px] font-medium border"
      style={{ background: "var(--warn-bg)", borderColor: "var(--warn)", color: "var(--warn)" }}
    >
      {children}
    </div>
  );
}

export function ErrorBanner({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="rounded-[10px] px-4 py-3 text-[13.5px] font-medium border"
      style={{ background: "var(--crit-bg)", borderColor: "var(--crit)", color: "var(--crit)" }}
    >
      {children}
    </div>
  );
}

export function Pill({ children, color = "good" }: { children: React.ReactNode; color?: "good" | "warn" | "crit" }) {
  return (
    <span
      className="font-mono font-semibold text-[13px] rounded-full px-2.5 py-0.5"
      style={{ background: `var(--${color}-bg)`, color: `var(--${color})` }}
    >
      {children}
    </span>
  );
}

export function TextField({
  label,
  value,
  onChange,
  placeholder,
  required,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  required?: boolean;
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm flex-1">
      <span className="text-sub font-medium text-[13px]">{label}</span>
      <input
        value={value}
        required={required}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        className="bg-panel border border-line rounded-lg px-3 py-2.5 text-sm text-ink outline-none focus:border-accent"
      />
    </label>
  );
}

export function SelectField<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm">
      <span className="text-sub font-medium text-[13px]">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="bg-panel border border-line rounded-lg px-3 py-2.5 text-sm text-ink outline-none focus:border-accent"
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </label>
  );
}
