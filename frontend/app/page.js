'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import Shell from '@/components/Shell';
import Pager from '@/components/Pager';
import { api } from '@/lib/api';

function Home() {
  const router = useRouter();
  const [topics, setTopics] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [active, setActive] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [title, setTitle] = useState('');
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState('');

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all([api(`/topics/?page=${page}&page_size=5`), api('/analytics/active-topics/')])
      .then(([t, a]) => {
        if (!alive) return;
        setTopics(t.results);
        setTotalPages(t.total_pages);
        setActive(a);
        setError('');
      })
      .catch((e) => alive && setError(e.message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [page]);

  async function createTopic(e) {
    e.preventDefault();
    setCreating(true);
    setFormError('');
    try {
      const topic = await api('/topics/', { method: 'POST', body: { title } });
      router.push(`/topics/${topic.id}`);
    } catch (err) {
      setFormError(err.message);
      setCreating(false);
    }
  }

  return (
    <div className="grid">
      <section>
        <h1>Topics</h1>

        <form onSubmit={createTopic} className="card row">
          <input
            placeholder="Start a new topic..."
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <button className="btn primary" disabled={creating}>
            {creating ? 'Creating...' : 'Create'}
          </button>
        </form>
        {formError && <p className="error">{formError}</p>}

        {loading && <p className="muted">Loading topics...</p>}
        {error && <p className="error">{error}</p>}
        {!loading && !error && topics.length === 0 && (
          <p className="muted">No topics yet. Create the first one above.</p>
        )}

        <ul className="list">
          {topics.map((t) => (
            <li key={t.id} className="card">
              <Link href={`/topics/${t.id}`}>{t.title}</Link>
              <span className="muted">
                {t.post_count} {t.post_count === 1 ? 'post' : 'posts'} ·{' '}
                {new Date(t.created_at).toLocaleDateString()}
              </span>
            </li>
          ))}
        </ul>
        <Pager page={page} totalPages={totalPages} onPage={setPage} />
      </section>

      <aside>
        <h2>Most active topics</h2>
        {loading ? (
          <p className="muted">Loading...</p>
        ) : active.length === 0 ? (
          <p className="muted">Nothing yet.</p>
        ) : (
          <ol className="card">
            {active.map((t) => (
              <li key={t.id}>
                <Link href={`/topics/${t.id}`}>{t.title}</Link>{' '}
                <span className="muted">({t.post_count})</span>
              </li>
            ))}
          </ol>
        )}
      </aside>
    </div>
  );
}

export default function Page() {
  return <Shell>{() => <Home />}</Shell>;
}