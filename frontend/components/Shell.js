'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { supabase } from '@/lib/supabase';
import { useAuth } from '@/lib/useAuth';

// Page frame: header + login check. Pages pass a function that receives "me".
export default function Shell({ children }) {
  const router = useRouter();
  const { me, checking, error } = useAuth();

  async function logout() {
    await supabase.auth.signOut();
    router.replace('/login');
  }

  return (
    <>
      <header className="header">
        <Link href="/" className="brand">
          Discussion Forum
        </Link>
        {me && (
          <div className="user">
            <span>{me.email}</span>
            <span className={`badge ${me.role}`}>{me.role}</span>
            <button className="btn small" onClick={logout}>
              Log out
            </button>
          </div>
        )}
      </header>
      <main className="container">
        {checking ? (
          <p className="muted">Loading...</p>
        ) : error ? (
          <p className="error">{error}</p>
        ) : (
          children(me)
        )}
      </main>
    </>
  );
}