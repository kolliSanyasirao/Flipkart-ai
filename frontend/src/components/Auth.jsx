
import React, { useState } from 'react';
import { supabase } from '../supabase';
import { Sparkles } from 'lucide-react';

export default function Auth() {
  const [isLogin, setIsLogin] = useState(true);
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage('');

    try {
      if (isLogin) {
        const { error } = await supabase.auth.signInWithPassword({
          email,
          password
        });

        if (error) throw error;
      } else {
        if (!username.trim()) {
          throw new Error('Please enter your username.');
        }

        const { error } = await supabase.auth.signUp({
          email,
          password,
          options: {
            data: { username: username.trim() }
          }
        });

        if (error) throw error;

        setMessage('Account created! Check your email if confirmation is required.');
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-dark-bg text-white flex items-center justify-center p-5">
      <div className="w-full max-w-md bg-dark-card border border-white/10 rounded-2xl p-8 shadow-2xl">
        <div className="text-center mb-8">
          <div className="inline-flex p-3 rounded-xl bg-violet-500/20 mb-4">
            <Sparkles className="text-violet-400 w-8 h-8" />
          </div>

          <h1 className="text-3xl font-bold">
            ShopSense AI
          </h1>

          <p className="text-gray-400 mt-2">
            Your intelligent shopping assistant
          </p>
        </div>

        <div className="flex gap-3 mb-6">
          <button
            type="button"
            onClick={() => {
              setIsLogin(true);
              setMessage('');
            }}
            className={`flex-1 py-2 rounded-lg font-semibold ${
              isLogin ? 'bg-violet-600' : 'bg-gray-800'
            }`}
          >
            Login
          </button>

          <button
            type="button"
            onClick={() => {
              setIsLogin(false);
              setMessage('');
            }}
            className={`flex-1 py-2 rounded-lg font-semibold ${
              !isLogin ? 'bg-violet-600' : 'bg-gray-800'
            }`}
          >
            Sign Up
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {!isLogin && (
            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              className="w-full bg-gray-900 border border-white/10 rounded-lg p-3 outline-none focus:border-violet-500"
            />
          )}

          <input
            type="email"
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="w-full bg-gray-900 border border-white/10 rounded-lg p-3 outline-none focus:border-violet-500"
          />

          <input
            type="password"
            placeholder="Password (minimum 6 characters)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={6}
            required
            className="w-full bg-gray-900 border border-white/10 rounded-lg p-3 outline-none focus:border-violet-500"
          />

          {message && (
            <p className="text-sm text-yellow-400">
              {message}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-violet-600 hover:bg-violet-700 disabled:opacity-50 rounded-lg py-3 font-bold"
          >
            {loading
              ? 'Please wait...'
              : isLogin
                ? 'Login to ShopSense AI'
                : 'Create Account'}
          </button>
        </form>
      </div>
    </div>
  );
}
