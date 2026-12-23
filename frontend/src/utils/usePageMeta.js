import { useEffect } from "react";
import { useLocation } from "react-router-dom";

import { clearDynamicMeta, setDynamicMeta } from "../seo";

// For pages that know their own name once data has loaded:
//   usePageMeta(team ? { title: team.club, description: "..." } : null);
// Until the data arrives the title from the route table stays.
export default function usePageMeta(meta) {
  const { pathname } = useLocation();
  const title = meta?.title;
  const description = meta?.description;
  useEffect(() => {
    if (!title) return undefined;
    setDynamicMeta(pathname, { title, description });
    return () => clearDynamicMeta(pathname);
  }, [pathname, title, description]);
}
