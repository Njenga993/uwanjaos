import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchNews } from "../../api/content";
import { formatDay } from "../../utils/format";

export default function NewsPage() {
  const [posts, setPosts] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchNews(24)
      .then((p) => !cancelled && setPosts(p))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="news-page">
      <header className="comp-head">
        <p className="eyebrow">UwanjaOS</p>
        <h1>News</h1>
        <p className="muted">Updates from the platform and Kenyan football.</p>
      </header>

      {failed && <p className="notice error">Could not load the news. Please try again.</p>}
      {!failed && !posts && <p>Loading...</p>}
      {posts && posts.length === 0 && <p className="muted">No news yet. Check back soon.</p>}

      {posts && posts.length > 0 && (
        <ul className="news-list">
          {posts.map((p) => (
            <li key={p.slug} className="news-card">
              <time className="muted" dateTime={p.published_at}>
                {formatDay(p.published_at)}
              </time>
              <h2>
                <Link to={`/news/${p.slug}`}>{p.title}</Link>
              </h2>
              <p>{p.summary}</p>
              <Link className="news-more" to={`/news/${p.slug}`}>
                Read more
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
