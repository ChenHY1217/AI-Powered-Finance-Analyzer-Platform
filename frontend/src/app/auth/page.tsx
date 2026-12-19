'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { api, errorMessage } from '@/utils/api';
import { useAuthStore } from '@/store/useAuthStore';
import Brand from '@/components/Brand';
import { Lock, Mail, ArrowRight, LoaderCircle } from 'lucide-react';

export default function AuthPage() {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [registered, setRegistered] = useState(false);
  const [loading, setLoading] = useState(false);

  const router = useRouter();
  const setToken = useAuthStore((state) => state.setToken);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setRegistered(false);
    setLoading(true);

    try {
      if (isLogin) {
        // Authenticate existing user
        const res = await api.post('/api/v1/auth/login', { email, password });
        setToken(res.data.access_token, email);
        router.replace('/');
      } else {
        // Register new user, then switch to login view
        await api.post('/api/v1/auth/register', { email, password });
        setIsLogin(true);
        setRegistered(true);
      }
    } catch (err) {
      setError(errorMessage(err, 'Unable to continue. Check your details and try again.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid min-h-dvh place-items-center bg-[radial-gradient(ellipse_at_top,#123d32,transparent_65%)] p-4">
      <section className="card w-full max-w-md space-y-7 border-white/10 bg-panel/75 p-6 shadow-2xl backdrop-blur-xl sm:p-9">
        <Brand />
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">{isLogin ? 'Welcome back' : 'Create an account'}</h1>
          <p className="mt-2 text-sm text-muted">{isLogin ? 'Sign in to view your financial dashboard.' : 'Get started tracking your spending.'}</p>
        </div>
        {registered && <p role="status" className="rounded-xl bg-mint/10 p-3 text-sm text-mint">Account created. Sign in to continue.</p>}
        {error && <p role="alert" className="rounded-xl bg-danger/10 p-3 text-sm wrap-anywhere text-red-300">{error}</p>}
        <form onSubmit={handleSubmit} className="space-y-5">
          <label className="block text-sm font-medium">Email
            <span className="relative mt-2 block">
              <Mail size={17} className="absolute top-3.5 left-3.5 text-muted" />
              <input type="email" name="email" autoComplete="username" required value={email} disabled={loading}
                onChange={event => setEmail(event.target.value)} placeholder="you@example.com" className="field pl-11" />
            </span>
          </label>
          <label className="block text-sm font-medium">Password
            <span className="relative mt-2 block">
              <Lock size={17} className="absolute top-3.5 left-3.5 text-muted" />
              <input type="password" name="password" required autoComplete={isLogin ? 'current-password' : 'new-password'}
                value={password} disabled={loading} onChange={event => setPassword(event.target.value)}
                placeholder="Enter your password" className="field pl-11" />
            </span>
          </label>
          <button disabled={loading} className="primary w-full">
            {loading ? <>Please wait <LoaderCircle size={17} className="animate-spin" /></> :
              <>{isLogin ? 'Sign in' : 'Create account'} <ArrowRight size={17} /></>}
          </button>
        </form>
        <p className="text-center text-sm text-muted">
          {isLogin ? "Don’t have an account?" : 'Already have an account?'}{' '}
          <button disabled={loading} onClick={() => {
            setIsLogin(!isLogin);
            setError(null);
            setRegistered(false);
          }} className="font-medium text-mint hover:underline">{isLogin ? 'Sign up' : 'Sign in'}</button>
        </p>
      </section>
    </div>
  );
}
