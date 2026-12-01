import './globals.css';
import Footer from '@/components/Footer';

export const metadata = {
  title: 'Discussion Forum',
  description: 'Client-server project: Supabase + Django + Next.js',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="page-frame">
        <div className="page-content">{children}</div>
        <Footer />
      </body>
    </html>
  );
}