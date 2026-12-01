'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { supabase } from './supabase';
import { api } from './api';

// Checks that someone is logged in and asks Django who they are (/api/me/).
export function useAuth() {
  const router = useRouter();
  const [me, setMe] = useState(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    async function check() {
      const { data } = await supabase.auth.getSession();
      if (!data.session) {
        router.replace('/login');
        return;
      }
      try {
        const info = await api('/me/');
        if (active) setMe(info);
      } catch (e) {
        if (e.status === 401) {
          await supabase.auth.signOut();
          router.replace('/login');
          return;
        }
        if (active) setError(e.message);
      }
      if (active) setChecking(false);
    }

    check();
    return () => {
      active = false;
    };
  }, [router]);

  return { me, checking, error };
}