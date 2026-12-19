import { useState } from "react";

function initials(name = "") {
  const words = name.replace(/\b(FC|AFC|SC|United|Utd)\b/gi, "").split(/\s+/).filter(Boolean);
  const pick = (words.length ? words : name.split(/\s+/).filter(Boolean)).slice(0, 2);
  return pick.map((w) => w[0].toUpperCase()).join("") || "?";
}

// A club's badge. Falls back to the club's initials when there is no crest
// (or it cannot be loaded), so layouts never jump.
export default function Crest({ src, name, size = 28 }) {
  const [broken, setBroken] = useState(false);
  const style = { width: size, height: size };
  if (src && !broken) {
    return <img className="crest" src={src} alt="" style={style} loading="lazy" onError={() => setBroken(true)} />;
  }
  return (
    <span className="crest crest-fallback" style={{ ...style, fontSize: Math.round(size * 0.38) }} aria-hidden="true">
      {initials(name)}
    </span>
  );
}
