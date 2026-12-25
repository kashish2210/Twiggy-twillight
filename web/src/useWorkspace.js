import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, callTool, events, json, request } from './api.js';
import { cartEdit, plainRefusal } from './cart.js';
import { recordStatus } from './tracking.js';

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
  const [models, setModels] = useState([]);
  const [chat, setChat] = useState(emptyChat);
  const [cart, setCart] = useState(null);
  const [cartError, setCartError] = useState('');
  const [edits, setEdits] = useState({});
  const [cartProblem, setCartProblem] = useState(null);
  const [problem, setProblem] = useState('');
  const [pending, setPending] = useState(null);
  const [working, setWorking] = useState(false);
  const [live, setLive] = useState(noSteps);
  const [loading, setLoading] = useState(Boolean(token));
  const turnRequest = useRef(null);
  const active = useRef(token);
  const cartVersion = useRef(0);
  const cartNow = useRef(null);
  const wanted = useRef(new Map());
  const editing = useRef(null);

  /** Keep the newest cart for the page and for the next edit. */
  const keepCart = useCallback((saved) => { cartNow.current = saved; setCart(saved); }, []);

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
    setModels([]);
    setChat(emptyChat);
    keepCart(null);
    setCartError('');
    wanted.current = new Map();
    editing.current = null;
    setEdits({});
    setCartProblem(null);
    setPending(null);
    setLive(noSteps);
    setWorking(false);
    setProblem('');
    setLoading(Boolean(next));
  }, [keepCart]);

  const expire = useCallback(() => {
    setSession('');
    setProblem('Your session has ended. Sign in to continue.');
  }, [setSession]);

  const refreshCart = useCallback(async (session = active.current) => {
    if (!session) return;
    const version = ++cartVersion.current;
    setCartError('');
    try {
      const saved = await callTool(session, 'view_cart');
      if (session === active.current && version === cartVersion.current) keepCart(saved);
    } catch {
      if (session === active.current && version === cartVersion.current) {
        setCartError('Could not refresh your cart.');
      }
    }
  }, [keepCart]);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    const options = { token, signal: controller.signal };
    Promise.all([json('/api/profile', options), json('/api/chat', options), json('/api/models', options)]).then(([person, history, offered]) => {
      if (controller.signal.aborted || active.current !== token) return;
      setProfile(person);
      setChat(history);
      setModels(offered);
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

  /** Read again how many demo messages are left. A failure changes nothing, because the server decides anyway. */
  async function refreshProfile(session) {
    const person = await json('/api/profile', { token: session }).catch(() => null);
    if (person && active.current === session) setProfile(person);
  }

  /** Read again which AI models can answer now. A failure keeps the list as it was. */
  async function refreshModels(session = active.current) {
    const offered = await json('/api/models', { token: session }).catch(() => null);
    if (offered && active.current === session) setModels(offered);
  }

  async function saveProfile(input) {
    const session = active.current;
    const person = await json('/api/profile', { token: session, method: 'PUT', body: input });
    if (active.current === session) {
      setProfile(current => ({ ...current, ...person }));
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

  /** Set how many of a dish the cart holds, without Genie. Quick taps join up, and edits run one at a time. */
  async function changeDish(dish, quantity, replaceCart = false) {
    const session = active.current;
    if (!session) return;
    wanted.current.set(dish.id, { quantity, replaceCart, name: dish.name, limits: chat.last?.limits });
    setEdits(current => ({ ...current, [dish.id]: quantity }));
    setCartProblem(null);
    if (editing.current) return;
    const run = editing.current = {};
    while (editing.current === run && wanted.current.size) {
      const [id, change] = wanted.current.entries().next().value;
      wanted.current.delete(id);
      try {
        const edit = cartEdit(cartNow.current, id, change);
        const saved = edit && await callTool(session, 'add_to_cart', edit);
        if (editing.current !== run) return;
        if (saved) {
          ++cartVersion.current;
          keepCart(saved);
          setCartError('');
        }
      } catch (error) {
        if (editing.current !== run) return;
        if (error.code === 401) { expire(); return; }
        setCartProblem({ id, text: error.status === 422 ? plainRefusal(error.message, id, change.name) : 'Could not change your cart. Try again.' });
        void refreshCart(session);
      }
      if (!wanted.current.has(id)) setEdits(({ [id]: finished, ...rest }) => rest);
    }
    if (editing.current === run) editing.current = null;
  }

  /** Send one message to the chosen model. A retry repeats the same message to the same model. Return false if refused. */
  async function send(text, retry = false, model, action) {
    const session = active.current;
    const message = retry ? pending : { turn: chat.turn, text: text.trim(), ...(model ? { model } : {}), ...(action ? { action } : {}) };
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
            ...current.lines, { role: 'user', text: message.text }, { role: 'assistant', text: answer.reply, dishes: answer.dishes },
          ] }));
          setPending(null);
          setLive(noSteps);
          if (answer.preview) { ++cartVersion.current; keepCart(answer.preview); }
          else void refreshCart(session);
          if (profile.demo_messages_left != null) void refreshProfile(session);
          if (answer.kind === 'error') void refreshModels(session);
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
        if (error.status === 403) void refreshProfile(session);
        if (error.status === 503) void refreshModels(session);
        if ([403, 422, 429, 503].includes(error.status)) {
          setPending(null);
          setLive(noSteps);
          return false;
        }
      }
    } finally {
      if (turnRequest.current === controller) {
        turnRequest.current = null;
        setWorking(false);
      }
    }
  }

  return { token, profile, models, refreshModels, cart, cartError, edits, cartProblem, changeDish, chat, pending, live, loading, working,
    problem, setSession, logout, clearChat, send, saveProfile, refreshCart, expire };
}

/** Follow one order per session. Pin the first latest-order event and resume that order after a disconnect. */
export function useTracking(token, orderId, retryKey, expire) {
  const [tracking, setTracking] = useState({ events: [], state: 'empty', error: '' });
  useEffect(() => {
    const controller = new AbortController();
    let timer, lastId, tries = 0;
    let currentOrder = orderId;
    let history = [];
    setTracking({ events: [], state: token ? 'loading' : 'empty', error: '' });
    if (!token) return;
    /** Resume after the last event and unfreeze the saved scene once the stream reconnects. */
    async function follow() {
      let final = false;
      try {
        const path = '/api/orders/' + encodeURIComponent(currentOrder || 'latest') + '/stream';
        const response = await request(path, {
          token, signal: controller.signal,
          headers: { Accept: 'text/event-stream', ...(lastId ? { 'Last-Event-ID': lastId } : {}) },
        });
        if (controller.signal.aborted) return;
        if (response.status === 204) {
          setTracking(value => ({ ...value, state: 'complete', error: '' }));
          return;
        }
        if (history.length) setTracking({ events: history, state: 'live', error: '' });
        for await (const frame of events(response)) {
          if (controller.signal.aborted) return;
          if (frame.data.type === 'stopped') { expire(); return; }
          if (frame.data.type !== 'status') continue;
          if (frame.id && frame.id === lastId) continue;
          const next = recordStatus(history, frame.data, currentOrder);
          if (next === history) continue;
          history = next;
          currentOrder = frame.data.order_id;
          lastId = frame.id;
          final = frame.data.final;
          tries = 0;
          setTracking({ events: history, state: final ? 'complete' : 'live', error: '' });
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
  }, [token, orderId, retryKey, expire]);
  return tracking;
}
