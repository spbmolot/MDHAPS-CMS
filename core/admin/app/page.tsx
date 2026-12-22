import { redirect } from 'next/navigation';

// The real dashboard lives under /dashboard (route group with the sidebar layout)
export default function Home() {
  redirect('/dashboard');
}
