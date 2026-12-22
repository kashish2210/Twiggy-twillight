import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, events, json, request, viewCart } from './api.js';

const emptyChat = { lines: [], turn: 0, last: null };
const noSteps = { text: '', steps: [] };

/** Restore one tab's bearer without persisting credentials in the shared preference store. */
function readToken() {
  try { return sessionStorage.getItem('twiggy.session') || ''; } catch { return ''; }
}

/** Load the signed-in workspace and send one safe, resumable chat turn at a time. */
export function useWorkspace() {
  const [token, setToken] = useState(readToken);
  const [profile, setProfile] = useState(null);
  const [chat, setChat] = useState(emptyChat);
  const [cart, setCart] = useState(null);
  const [cartError, setCartError] = useState('');
  const [problem, setProblem] = useState('');
  const [pending, setPending] = useState(null);
  const [working, setWorking] = useState(false);
  const [live, setLive] = useState(noSteps);
  const [loading, setLoading] = useState(Boolean(token));
  const turnRequest = useRef(null);
  const active = useRef(token);
  const cartVersion = useRef(0);

  const setSession = useCallback((next) => {
    active.current = next;
    ++cartVersion.current;
    turnRequest.current?.abort();
    turnRequest.current = null;
    try {
      if (next) sessionStorage.setItem('twiggy.session', next);
      else sessionStorage.removeItem('twiggy.session');
    } catch { /* Session still works in memory. */ }
    setToken(next);
    setProfile(null);
    setChat(emptyChat);
    setCart(null);
    setCartError('');
    setPending(null);
    setLive(noSteps);
    setWorking(false);
    setProblem('');
    setLoading(Boolean(next));
  }, []);

  const expire = useCallback(() => {
    setSession('');
    setProblem('Your session has ended. Sign in to continue.');
  }, [setSession]);

  const refreshCart = useCallback(async (session = active.current) => {
    if (!session) return;
    const version = ++cartVersion.current;
    setCartError('');
    try {
      const saved = await viewCart(session);
      if (session === active.current && version === cartVersion.current) setCart(saved);
    } catch {
      if (session === active.current && version === cartVersion.current) {
        setCartError('Could not refresh your cart.');
      }
    }
  }, []);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    const options = { token, signal: controller.signal };
    Promise.all([json('/api/profile', options), json('/api/chat', options)]).then(([person, history]) => {
      if (controller.signal.aborted || active.current !== token) return;
      setProfile(person);
      setChat(history);
      void refreshCart(token);
    }).catch(error => {
      if (controller.signal.aborted || active.current !== token) return;
      if (error.status === 401) expire();
      else setProblem(error.message);
    }).finally(() => {
      if (!controller.signal.aborted && active.current === token) setLoading(false);
    });
    return () => controller.abort();
  }, [token, refreshCart, expire]);

  async function saveProfile(input) {
    const session = active.current;
    const person = await json('/api/profile', { token: session, method: 'PUT', body: input });
    if (active.current === session) {
      setProfile(person);
      void refreshCart(session);
    }
  }

  async function logout() {
    const session = active.current;
    try {
      await json('/api/auth/logout', { token: session, method: 'POST' });
    } catch (error) {
      if (error.status !== 401) { setProblem(error.message); return; }
    }
    if (active.current === session) setSession('');
  }

  async function clearChat() {
    if (turnRequest.current || pending) return;
    const session = active.current;
    try {
      await json('/api/chat', { token: session, method: 'DELETE' });
      if (active.current === session) { setChat(emptyChat); setProblem(''); }
    } catch (error) {
      if (active.current !== session) return;
      if (error.status === 401) expire();
      else setProblem(error.message);
    }
  }

  async function send(text, retry = false) {
    const session = active.current;
    const message = retry ? pending : { turn: chat.turn, text: text.trim() };
    if (!session || !profile || turnRequest.current || !message?.text || (pending && !retry)) return;
    const controller = new AbortController();
    turnRequest.current = controller;
    setWorking(true);
    setPending(message);
    setProblem('');
    setLive(noSteps);
    try {
      const response = await request('/api/chat/stream', {
        token: session, signal: controller.signal, method: 'POST', body: message,
        headers: { Accept: 'text/event-stream' },
      });
      for await (const { data } of events(response)) {
        if (active.current !== session) return;
        if (data.type === 'step') {
          setLive(current => ({ ...current,
            steps: [...current.steps.filter(step => step.number !== data.number), data].sort((a,b) => a.number-b.number),
          }));
          if (data.state === 'done' && data.tool === 'add_to_cart') void refreshCart(session);
        } else if (data.type === 'text') {
          setLive(current => ({ ...current, text: current.text + data.text }));
        } else if (data.type === 'reset') {
          setLive(current => ({ ...current, text: '' }));
        } else if (data.type === 'done') {
          const answer = data.answer;
          setChat(current => ({ turn: answer.turn, last: answer, lines: [
            ...current.lines, { role: 'user', text: message.text }, { role: 'assistant', text: answer.reply },
          ] }));
          setPending(null);
          setLive(noSteps);
          void refreshCart(session);
          return;
        } else if (data.type === 'failed') {
          throw new ApiError(data.status, data.detail);
        }
      }
      throw new Error('The connection closed before your reply arrived. Reconnect to the same turn.');
    } catch (error) {
      if (active.current !== session || controller.signal.aborted) return;
      if (error.status === 401) expire();
      else if (error.status === 409) {
        try {
          const saved = await json('/api/chat', { token: session, signal: controller.signal });
          if (active.current === session) {
            setChat(saved);
            setPending(null);
            setLive(noSteps);
            setProblem('Your conversation was refreshed from Twiggy.');
            void refreshCart(session);
          }
        } catch (syncError) {
          if (active.current !== session) return;
          if (syncError.status === 401) expire();
          else setProblem(syncError.message);
        }
      } else {
        // Repeat the original turn number and text. The server owns deduplication.
        setProblem(error.message);
        if ([422, 503].includes(error.status)) {
          setPending(null);
          setLive(noSteps);
        }
      }
    } finally {
      if (turnRequest.current === controller) {
        turnRequest.current = null;
        setWorking(false);
      }
    }
  }

  return { token, profile, cart, cartError, chat, pending, live, loading, working,
    problem, setSession, logout, clearChat, send, saveProfile, refreshCart, expire };
}

/** Follow the caller's latest order and resume with the last server event ID after a disconnect. */
export function useTracking(token, orderId, retryKey, expire, refreshVersion) {
  const [tracking, setTracking] = useState({ events: [], state: 'empty', error: '' });
  useEffect(() => {
    const controller = new AbortController();
    let timer, lastId, tries = 0;
    setTracking({ events: [], state: token ? 'loading' : 'empty', error: '' });
    if (!token) return;
    async function follow() {
      let final = false;
      try {
        const path = '/api/orders/' + encodeURIComponent(orderId || 'latest') + '/stream';
        const response = await request(path, {
          token, signal: controller.signal,
          headers: { Accept: 'text/event-stream', ...(lastId ? { 'Last-Event-ID': lastId } : {}) },
        });
        if (response.status === 204) {
          setTracking(value => ({ ...value, state: 'complete', error: '' }));
          return;
        }
        for await (const frame of events(response)) {
          if (controller.signal.aborted) return;
          if (frame.data.type === 'stopped') { expire(); return; }
          if (frame.data.type !== 'status') continue;
          if (frame.id && frame.id === lastId) continue;
          lastId = frame.id;
          final = frame.data.final;
          tries = 0;
          setTracking(value => ({
            events: [...value.events, frame.data],
            state: final ? 'complete' : 'live', error: '',
          }));
        }
        if (final) return;
        throw new Error('Order updates disconnected.');
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error.status === 401) { expire(); return; }
        if (error.status === 404) { setTracking({ events: [], state: 'empty', error: '' }); return; }
        if (tries >= 3) {
          setTracking(value => ({ ...value, state: 'error', error: 'Order updates are unavailable.' }));
          return;
        }
        setTracking(value => ({ ...value, state: 'reconnecting', error: '' }));
        timer = setTimeout(follow, 1000 * 2 ** tries++);
      }
    }
    void follow();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [token, orderId, retryKey, expire, refreshVersion]);
  return tracking;
}
