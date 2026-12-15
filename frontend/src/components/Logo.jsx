// UwanjaOS brand lockup: the pitch icon plus a text wordmark.
// Needs frontend/public/uwanjaos_icon.png.
// tone="light" = for dark green backgrounds, tone="dark" = for white/cream ones.
export default function Logo({ size = 34, tone = "light", text = true, className = "" }) {
  return (
    <span className={`brand-mark tone-${tone} ${className}`}>
      <img src="/uwanjaos_icon.png" alt="" width={size} height={size} style={{ height: size, width: size }} />
      {text && (
        <span className="brand-name">
          <span className="brand-a">Uwanja</span>
          <span className="brand-b">OS</span>
        </span>
      )}
    </span>
  );
}
