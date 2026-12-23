import { useEffect } from "react";
import { useLocation } from "react-router-dom";

import { applyMeta, currentMeta } from "../seo";

// Keeps the browser tab title and the search-engine tags in step with the page.
// Placed once, in App.jsx.
export default function PageMeta() {
  const { pathname } = useLocation();
  useEffect(() => {
    applyMeta(currentMeta(pathname), pathname);
  }, [pathname]);
  return null;
}
