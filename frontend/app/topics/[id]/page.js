'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import Shell from '@/components/Shell';
import Pager from '@/components/Pager';
import { api } from '@/lib/api';

// Turn the flat list from Django into a tree using parent_id.
function buildTree(posts) {
  const byId = new Map(posts.map((p) => [p.id, { ...p, children: [] }]));
  const roots = [];
  for (const node of byId.values()) {
    const parent = node.parent_id && byId.get(node.parent_id);
    if (parent) parent.children.push(node);
    else roots.push(node);
  }
  return roots;
}

function PostNode({ post, me, topicId, onChanged }) {
  const [replying, setReplying] = useState(false);
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const isMine = post.author_id === me.id;
  const isModerator = me.role === 'moderator';

  // Seconds left to edit (the server sends it; we count down on screen).
  // The server still enforces the 10-minute rule.
  const [secondsLeft, setSecondsLeft] = useState(post.edit_seconds_left);
  const canStillEdit = secondsLeft > 0;

  useEffect(() => {
    setSecondsLeft(post.edit_seconds_left);
  }, [post.edit_seconds_left, post.updated_at]);

  useEffect(() => {
    if (!isMine || !canStillEdit) return;
    const timer = setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(timer);
  }, [isMine, canStillEdit]);

  async function sendReply(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api(`/topics/${topicId}/posts/`, {
        method: 'POST',
        body: { body: text, parent_id: post.id },
      });
      setText('');
      setReplying(false);
      onChanged();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  async function saveEdit(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api(`/posts/${post.id}/`, { method: 'PATCH', body: { body: text } });
      setEditing(false);
      setText('');
      onChanged();
    } catch (err) {
      // e.g. "You can only edit a post within 10 minutes of posting."
      setError(err.message);
    }
    setBusy(false);
  }

  async function remove() {
    if (!window.confirm('Delete this post and its replies?')) return;
    setBusy(true);
    setError('');
    try {
      await api(`/posts/${post.id}/`, { method: 'DELETE' });
      onChanged();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <li className="post">
      <div className="meta">
        <strong>{post.author_name || 'Unknown'}</strong>
        {post.author_role === 'moderator' && <span className="badge moderator">moderator</span>}
        <span className="muted">
          {new Date(post.created_at).toLocaleString()}
          {post.updated_at && ' (edited)'}
        </span>
      </div>

      {editing ? (
        <form onSubmit={saveEdit} className="stack">
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} />
          <div className="row">
            <button className="btn primary small" disabled={busy}>
              Save
            </button>
            <button
              type="button"
              className="btn small"
              onClick={() => {
                setEditing(false);
                setError('');
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <p className="body">{post.body}</p>
      )}

      {error && <p className="error">{error}</p>}

      {!editing && (
        <div className="row actions">
          <button
            className="link"
            onClick={() => {
              setReplying(!replying);
              setText('');
              setError('');
            }}
          >
            Reply
          </button>
          {isMine && (
            // Always shown for your own posts, so the server's 10-minute rule
            // can be tested: after 10 minutes the server answers 403.
            <button
              className="link"
              onClick={() => {
                setEditing(true);
                setReplying(false);
                setText(post.body);
                setError('');
              }}
            >
              Edit
            </button>
          )}
          {isMine && (
            <span className="muted">
              {canStillEdit
                ? `Editable for ${Math.ceil(secondsLeft / 60)} more min`
                : 'Edit window closed (10 min)'}
            </span>
          )}
          {isModerator && (
            <button className="link danger" onClick={remove} disabled={busy}>
              Delete
            </button>
          )}
        </div>
      )}

      {replying && (
        <form onSubmit={sendReply} className="stack reply-box">
          <textarea
            placeholder="Write a reply..."
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={3}
          />
          <div className="row">
            <button className="btn primary small" disabled={busy}>
              {busy ? 'Sending...' : 'Send reply'}
            </button>
            <button type="button" className="btn small" onClick={() => setReplying(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      {post.children.length > 0 && (
        <ul className="thread">
          {post.children.map((child) => (
            <PostNode
              key={child.id}
              post={child}
              me={me}
              topicId={topicId}
              onChanged={onChanged}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

function TopicPage({ me }) {
  const { id } = useParams();
  const [topic, setTopic] = useState(null);
  const [posts, setPosts] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState('');

  // load(p): p is a page number or 'last'. With no argument, reload the current page.
  const load = useCallback(
    async (p) => {
      const target = p ?? page;
      try {
        const [t, res] = await Promise.all([
          api(`/topics/${id}/`),
          api(`/topics/${id}/posts/?page=${target}&page_size=5`),
        ]);
        setTopic(t);
        setPosts(res.results);
        setPage(res.page);
        setTotalPages(res.total_pages);
        setError('');
      } catch (e) {
        if (e.status === 404 && e.message === 'Page not found.' && target !== 'last') {
          // The page vanished (e.g. its posts were deleted): go to the last page.
          return load('last');
        }
        setError(e.status === 404 ? 'This topic does not exist.' : e.message);
      }
      setLoading(false);
    },
    [id, page]
  );

  useEffect(() => {
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function addPost(e) {
    e.preventDefault();
    setBusy(true);
    setFormError('');
    try {
      await api(`/topics/${id}/posts/`, { method: 'POST', body: { body: text } });
      setText('');
      await load('last'); // show the new post
    } catch (err) {
      setFormError(err.message);
    }
    setBusy(false);
  }

  if (loading) return <p className="muted">Loading topic...</p>;
  if (error)
    return (
      <>
        <p className="error">{error}</p>
        <Link href="/">Back to topics</Link>
      </>
    );

  const tree = buildTree(posts);

  return (
    <>
      <p>
        <Link href="/">← All topics</Link>
      </p>
      <h1>{topic.title}</h1>

      {tree.length === 0 ? (
        <p className="muted">No posts yet. Be the first to write one.</p>
      ) : (
        <ul className="thread root">
          {tree.map((node) => (
            <PostNode key={node.id} post={node} me={me} topicId={id} onChanged={() => load()} />
          ))}
        </ul>
      )}

      <Pager page={page} totalPages={totalPages} onPage={(p) => load(p)} />

      <form onSubmit={addPost} className="card stack">
        <h2>New post</h2>
        <textarea
          placeholder="Write something..."
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={4}
        />
        {formError && <p className="error">{formError}</p>}
        <button className="btn primary" disabled={busy}>
          {busy ? 'Posting...' : 'Post'}
        </button>
      </form>
    </>
  );
}

export default function Page() {
  return <Shell>{(me) => <TopicPage me={me} />}</Shell>;
}