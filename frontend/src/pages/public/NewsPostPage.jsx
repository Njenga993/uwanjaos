import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchNewsPost } from "../../api/content";
import { clip } from "../../seo";
import { formatDay } from "../../utils/format";
import usePageMeta from "../../utils/usePageMeta";

export default function NewsPostPage() {
  const { slug } = useParams();
  const [post, setPost] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setPost(null);
    setFailed(false);
    fetchNewsPost(slug)
      .then((p) => !cancelled && setPost(p))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [slug]);

  usePageMeta(post ? { title: post.title, description: clip(post.summary || post.body) } : null);

  if (failed) {
    return (
      <>
        <p className="field-error">This article could not be found.</p>
        <p>
          <Link to="/news">Back to the news</Link>
        </p>
      </>
    );
  }
  if (!post) return <p>Loading...</p>;

  // The body is plain text: a blank line starts a new paragraph. It is shown
  // as text (never as HTML), so nothing typed in the admin can run as code.
  const paragraphs = post.body.split(/\n\s*\n/).map((t) => t.trim()).filter(Boolean);

  return (
    <article className="news-article">
      <p>
        <Link className="entity-link" to="/news">
          &larr; All news
        </Link>
      </p>
      <time className="muted" dateTime={post.published_at}>
        {formatDay(post.published_at)}
      </time>
      <h1>{post.title}</h1>
      <p className="news-lede">{post.summary}</p>
      {paragraphs.map((text, i) => (
        <p key={i} className="news-body">
          {text}
        </p>
      ))}
    </article>
  );
}
