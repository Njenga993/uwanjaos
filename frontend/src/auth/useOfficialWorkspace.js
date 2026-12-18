import { useEffect, useState } from "react";

import { getMyOfficiating } from "../api/officials";
import { useAuth } from "./useAuth";

// An official is not a member of an organisation or club, so their workspace
// comes from /api/officials/me/ instead of the memberships list.
export const OFFICIAL_PATH = "/portal/officiating";

export function useOfficialWorkspace() {
  const { user } = useAuth();
  const [state, setState] = useState({ ready: false, workspace: null });

  useEffect(() => {
    let live = true;
    if (!user) {
      setState({ ready: true, workspace: null });
      return undefined;
    }
    getMyOfficiating()
      .then((res) => {
        if (!live) return;
        const profiles = res.status === 200 ? res.data.profiles : [];
        setState({
          ready: true,
          workspace: profiles.length
            ? {
                to: OFFICIAL_PATH,
                kind: "official",
                name: "Match official",
                roles: profiles.map((p) => `${p.kind_label}, ${p.organisation.name}`),
              }
            : null,
        });
      })
      .catch(() => live && setState({ ready: true, workspace: null }));
    return () => {
      live = false;
    };
  }, [user]);

  return state;
}
