import React, { useEffect, useState } from 'react';
import { Badge, Button, Drawer, Modal, Splitter, Tooltip, theme } from 'antd';
import { XProvider } from '@ant-design/x';
import { ControlOutlined } from '@ant-design/icons';
import { AccountModal } from './Accounts.jsx';
import { takeAnswer } from './amazon.js';
import { json } from './api.js';
import { AccountMenu, Brand, ChatPanel, OrderPanel, Sidebar, WorkspaceSettings } from './Panels.jsx';
import { docsAddress } from './content.js';
import { currentModel, defaults, percentSizes, pixelAccents, readPreferences } from './preferences.js';
import { PixelIcon } from './PixelArt.jsx';
import { useTracking, useWorkspace } from './useWorkspace.js';

/** Keep a browser media preference in sync without duplicating layout state. */
function useMedia(query) {
  const [matches, setMatches] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const media = matchMedia(query);
    const change = () => setMatches(media.matches);
    change();
    media.addEventListener('change', change);
    return () => media.removeEventListener('change', change);
  }, [query]);
  return matches;
}

/** Finish a sign-in that Amazon sent back. The effect runs once, because the code works only once. */
function useAmazonReturn(work, explain) {
  useEffect(() => {
    const answer = takeAnswer();
    if (!answer) return;
    if (answer.problem) { explain('login', answer.problem); return; }
    json('/api/auth/amazon', { method: 'POST', body: answer.body, ...(work.token ? { token: work.token } : {}) })
      .then(result => work.setSession(result.token))
      .catch(error => explain(error.status === 404 ? 'signup' : 'login', error.message));
  }, []);
}

/** Apply the pixel theme to every panel and Ant portal. Respect the system's reduced-motion preference. */
export default function App() {
  const work = useWorkspace();
  const [preferences, setPreferences] = useState(() => readPreferences(localStorage));
  const [draft, setDraft] = useState('');
  const [tab, setTab] = useState('cart');
  const [orderId, setOrderId] = useState('');
  const [retryTracker, setRetryTracker] = useState(0);
  const [drawer, setDrawer] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [notice, setNotice] = useState('');
  const [copied, setCopied] = useState(false);
  const narrow = useMedia('(max-width: 1040px)');
  const reducedMotion = useMedia('(prefers-reduced-motion: reduce)');
  const usesDrawers = narrow || preferences.layout === 'focus';
  const placedId = work.chat.last?.kind === 'placed' ? work.chat.last.order?.order_id : '';
  const tracking = useTracking(work.token, placedId || orderId, retryTracker, work.expire);
  const animation = {
    motion: preferences.pixelMotion && !reducedMotion, reducedMotion,
    toggleMotion: () => setPreferences(current => ({ ...current, pixelMotion: !current.pixelMotion })),
  };
  const model = currentModel(work.models, preferences.model);
  const color = pixelAccents[preferences.pixelAccent];
  const demoLeft = work.profile?.demo_messages_left;
  useAmazonReturn(work, (mode, message) => { setNotice(message); setDialog(mode); });

  useEffect(() => {
    try { localStorage.setItem('twiggy.ui.v1', JSON.stringify(preferences)); } catch { /* In-memory settings work. */ }
  }, [preferences]);
  useEffect(() => {
    setOrderId('');
    setTab('cart');
  }, [work.token]);
  useEffect(() => {
    if (!placedId) return;
    setOrderId(placedId);
    setTab('track');
  }, [placedId]);
  useEffect(() => {
    if (!usesDrawers) setDrawer(value => ['nav','order'].includes(value) ? null : value);
  }, [usesDrawers]);

  /** Send an explicit utterance when the profile is ready, or invite the user to start a session. */
  function send(text, action) {
    const utterance = text.trim();
    if (!utterance || work.pending || work.working || work.loading) return;
    if (!work.token) {
      setDraft(utterance);
      setDialog('demo');
      return;
    }
    if (!work.profile) return;
    if (demoLeft === 0) {
      setDraft(utterance);
      setDialog('signup');
      return;
    }
    setDraft(current => current.trim() === utterance ? '' : current);
    // A refused message goes back into the box, ready for another model or another day.
    void work.send(utterance, false, model, action).then(sent => { if (sent === false && !action) setDraft(current => current || utterance); });
  }

  /** Show the order for approval in the chat. It needs no AI model and no demo message. */
  function review() {
    setDrawer(null);
    send('Review my order', 'preview');
  }

  function openProfile() {
    setDrawer(null);
    setDialog(work.profile ? 'profile' : 'demo');
  }

  function openTracking() {
    setOrderId(work.chat.last?.order?.order_id || '');
    revealOrder('track');
  }

  function clearConversation() {
    setDrawer(null);
    if (!work.token) { setDialog('demo'); return; }
    if (!work.pending && work.chat.lines.length) setDialog('clear');
  }

  /** Use Ant Design's pixel callbacks and persist normalized ratios for each layout. */
  function resized(key, next) {
    if (next.length !== defaults[key].length || !next.every(Number.isFinite)) return;
    const ratios = percentSizes(next);
    if (ratios.some(v => v > 0)) setPreferences(value => ({ ...value, [key]: ratios }));
  }

  function resetPanels(key) {
    setPreferences(value => ({ ...value, [key]: defaults[key] }));
  }

  /** Open the order area from the header even after the user has collapsed it. */
  function revealOrder(nextTab = 'cart') {
    if (usesDrawers) setDrawer('order');
    else if (preferences.layout === 'balanced' && !preferences.sizes[2]) resetPanels('sizes');
    else if (preferences.layout === 'stacked' && !preferences.stacked[1]) resetPanels('stacked');
    setTab(nextTab);
  }

  const sidebar = <Sidebar profile={work.profile} hasHistory={Boolean(work.chat.lines.length)}
    onHome={() => { setDrawer(null); document.querySelector('.composer textarea')?.focus(); }}
    onClear={clearConversation} onProfile={openProfile} onSettings={() => setDrawer('settings')}
    onConnect={() => { setDrawer(null); setCopied(false); setDialog('connect'); }} />;
  const chat = <ChatPanel work={work} draft={draft} setDraft={setDraft} onSend={text => send(text)} onReview={review}
    model={model} onModel={next => setPreferences(value => ({ ...value, model: next }))}
    demoLeft={demoLeft} onSignUp={() => setDialog('signup')}
    {...animation} inlineTracking={usesDrawers && drawer !== 'order' ? tracking : null}
    showSteps={preferences.showSteps} onTrack={openTracking} progress={tracking.events.at(-1)} />;
  const order = <OrderPanel work={work} tracking={tracking} tab={tab} onTab={setTab} animation={animation}
    openAccount={openProfile} review={review} retry={() => setRetryTracker(n => n + 1)} />;

  return <XProvider theme={{
    algorithm: theme.darkAlgorithm,
    token: {
      colorPrimary: color, motion: !reducedMotion, borderRadius: 3,
      colorText: '#f7f3e9', colorTextSecondary: '#c2c0bb', colorTextPlaceholder: '#a29f9b',
      colorBgContainer: '#232326', colorBgElevated: '#202023', colorBorder: '#4a494b',
      fontFamily: '"Geist Mono Variable", ui-monospace, monospace', colorTextLightSolid: '#181614',
    },
    components: { Splitter: { splitBarSize: 2, splitTriggerSize: 14 } },
  }}>
    <div className="app" data-density={preferences.density}
      data-layout={usesDrawers ? 'focus' : preferences.layout} style={{ '--accent': color }}>
      <header className="site-header">
        <div className="header-brand">
          {usesDrawers && <Button type="text" aria-label="Open navigation" icon={<PixelIcon name="menu" />} onClick={() => setDrawer('nav')} />}
          <Brand />
        </div>
        <div className="header-actions">
          <Button type="text" className="city-button" icon={<PixelIcon name="pin" />} onClick={openProfile}>{work.profile?.city || 'Set location'}</Button>
          <Button type="text" className="docs-button" href={docsAddress} target="_blank" rel="noreferrer" aria-label="Docs, opens in a new tab"
            icon={<PixelIcon name="book" />}><span>Docs</span></Button>
          <Tooltip title="Customize workspace"><Button type="text" aria-label="Customize workspace" icon={<PixelIcon name="settings" />} onClick={() => setDrawer('settings')} /></Tooltip>
          <Button type="text" aria-label="Open cart" icon={<Badge size="small" count={work.cart?.item_count || 0}><PixelIcon name="basket" /></Badge>} onClick={()=>revealOrder()} />
          <div className="header-rule" />
          {work.token ? <AccountMenu work={work} edit={openProfile} signUp={demoLeft == null ? null : () => setDialog('signup')} signOut={() => { setDraft(''); void work.logout(); }} /> :
            <Button className="sign-in" onClick={() => setDialog('login')}>Sign in</Button>}
        </div>
      </header>

      <div className="workspace">
        {usesDrawers ? chat : preferences.layout === 'stacked' ?
            <Splitter key="stacked" className="workspace-split" lazy onResize={next=>resized('stackedNav',next)}
              onResizeEnd={next=>resized('stackedNav',next)} onCollapse={(_,next)=>resized('stackedNav',next)}
              onDraggerDoubleClick={()=>resetPanels('stackedNav')}>
            <Splitter.Panel size={preferences.stackedNav[0] + '%'} min="15%" max="29%" collapsible destroyOnHidden>{sidebar}</Splitter.Panel>
            <Splitter.Panel size={preferences.stackedNav[1] + '%'} min="60%">
              <Splitter orientation="vertical" className="inner-split" lazy onResize={next=>resized('stacked',next)}
                onResizeEnd={next=>resized('stacked',next)} onCollapse={(_,next)=>resized('stacked',next)}
                onDraggerDoubleClick={()=>resetPanels('stacked')}>
                <Splitter.Panel size={preferences.stacked[0] + '%'} min="44%">{chat}</Splitter.Panel>
                <Splitter.Panel size={preferences.stacked[1] + '%'} min="21%" collapsible destroyOnHidden>{order}</Splitter.Panel>
              </Splitter>
            </Splitter.Panel>
          </Splitter> :
          <Splitter key="balanced" className="workspace-split" lazy onResize={next=>resized('sizes',next)}
            onResizeEnd={next=>resized('sizes',next)} onCollapse={(_,next)=>resized('sizes',next)}
            onDraggerDoubleClick={()=>resetPanels('sizes')}>
            <Splitter.Panel size={preferences.sizes[0] + '%'} min="15%" max="28%" collapsible={{end:true}} destroyOnHidden>{sidebar}</Splitter.Panel>
            <Splitter.Panel size={preferences.sizes[1] + '%'} min="36%">{chat}</Splitter.Panel>
            <Splitter.Panel size={preferences.sizes[2] + '%'} min="22%" max="45%" collapsible={{start:true}} destroyOnHidden>{order}</Splitter.Panel>
          </Splitter>}
      </div>

      <Drawer rootClassName="twiggy-overlay"
        rootStyle={{ '--accent': color }} placement={drawer==='nav' ? 'left' : 'right'}
        title={drawer==='settings' ? <><ControlOutlined /> Customize workspace</> : drawer==='nav' ? 'Workspace' : 'Order workspace'}
        size={drawer==='nav' ? 300 : 380} open={Boolean(drawer)} onClose={()=>setDrawer(null)}>
        {drawer === 'nav' ? sidebar : drawer === 'order' ? order :
          drawer === 'settings' ? <WorkspaceSettings value={preferences} change={setPreferences} reducedMotion={reducedMotion} /> : null}
      </Drawer>

      {['demo','signup','login','profile'].includes(dialog) && <AccountModal mode={dialog}
        demo={demoLeft != null} token={work.token} notice={notice}
        onClose={()=>{ setNotice(''); setDialog(null); }} profile={work.profile} onSave={work.saveProfile} onSession={work.setSession} />}
      {dialog === 'clear' && <Modal open title="Start a new conversation?" okText="Start new"
        onCancel={()=>setDialog(null)} onOk={()=>{setDialog(null); setDraft(''); void work.clearChat();}}>
        <p>This clears the conversation. The cart and orders stay in your account.</p>
      </Modal>}
      {dialog === 'connect' && <Modal open title="Connect an MCP assistant" footer={null} onCancel={()=>setDialog(null)}>
        <p className="dialog-lead">Use Streamable HTTP with a Twiggy bearer for your assistant session.</p>
        <div className="copy-url"><code>{location.origin}/mcp</code><Button onClick={async ()=>{
          try { await navigator.clipboard.writeText(location.origin + '/mcp'); setCopied(true); }
          catch { setCopied(false); }
        }}>{copied ? 'Copied' : 'Copy URL'}</Button></div>
        <p className="dialog-lead">Use the separate evaluator workflow to obtain a fresh bearer for your MCP client.</p>
      </Modal>}
    </div>
  </XProvider>;
}
