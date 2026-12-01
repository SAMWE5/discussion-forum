import { createClient } from '@supabase/supabase-js';

// Supabase is used ONLY for sign up / log in (Authentication).
export const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL,
  process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
);