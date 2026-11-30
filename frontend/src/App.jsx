import { useEffect, useState } from "react";
import axios from "axios";

export default function App() {
  const [status, setStatus] = useState("checking...");

  useEffect(() => {
    axios
      .get("http://localhost:8000/api/health/")
      .then((res) => setStatus(res.data.status))
      .catch(() => setStatus("backend unreachable"));
  }, []);

  return <h1>UwanjaOS API: {status}</h1>;
}