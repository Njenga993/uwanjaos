import { useState } from "react";

import { initialOf } from "../auth/displayName";

// A person's picture, or the first letter of their name (or email) when they have
// none or it cannot be loaded.
export default function Avatar({ user, size = 34 }) {
  const [broken, setBroken] = useState(false);
  const style = { width: size, height: size, fontSize: Math.round(size * 0.42) };
  return (
    <span className="avatar" style={style} aria-hidden="true">
      {user?.photo && !broken ? (
        <img className="avatar-img" src={user.photo} alt="" onError={() => setBroken(true)} />
      ) : (
        initialOf(user)
      )}
    </span>
  );
}
