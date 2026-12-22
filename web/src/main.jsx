import React, { useEffect, useState } from 'react';
import { Badge, Button, Drawer, Modal, Splitter, Tooltip, theme } from 'antd';
import { XProvider } from '@ant-design/x';
import { ControlOutlined, EnvironmentOutlined, MenuOutlined, SettingOutlined, ShoppingOutlined } from '@ant-design/icons';
import { AccountModal } from './Accounts.jsx';
import { AccountMenu, Brand, ChatPanel, OrderPanel, Sidebar, WorkspaceSettings } from './Panels.jsx';
import { accents, defaults, percentSizes, readPreferences } from './preferences.js';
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

/** Assemble the three workspace panes. Drawer views reuse the same content on narrow screens. */
export default function App() {
  const work = useWorkspace();
  const [preferences, setPreferences] = useState(() => readPreferences(localStorage));
  const [draft, setDraft] = useState('');
  const [tab, setTab] = useState('cart');
  const [orderId, setOrderId] = useState('');
  const [retryTracker, setRetryTracker] = useState(0);
  const [drawer, setDrawer] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [copied, setCopied] = useState(false);
  const narrow = useMedia('(max-width: 1040px)');
  const systemDark = useMedia('(prefers-color-scheme: dark)');
  const dark = preferences.appearance === 'dark' || preferences.appearance === 'system' && systemDark;
  const usesDrawers = narrow || preferences.layout === 'focus';
  const tracking = useTracking(work.token, orderId, retryTracker, work.expire, work.chat.last?.order?.order_id);
  const color = accents[preferences.accent];

  useEffect(() => {
    try { localStorage.setItem('twiggy.ui.v1', JSON.stringify(preferences)); } catch { /* In-memory settings work. */ }
  }, [preferences]);
  useEffect(() => {
    setOrderId('');
    setTab('cart');
  }, [work.token]);
  useEffect(() => {
    if (work.chat.last?.order?.order_id) setOrderId(work.chat.last.order.order_id);
  }, [work.chat.last?.order?.order_id]);
  useEffect(() => {
    if (!usesDrawers) setDrawer(value => ['nav','order'].includes(value) ? null : value);
  }, [usesDrawers]);

  /** Send an explicit utterance when the profile is ready, or invite the user to start a session. */
  function send(text) {
    const utterance = text.trim();
    if (!utterance || work.pending || work.working || work.loading) return;
    if (!work.token) {
      setDraft(utterance);
      setDialog('demo');
      return;
    }
    if (!work.profile) return;
    setDraft(current => current.trim() === utterance ? '' : current);
    void work.send(utterance);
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
  const chat = <ChatPanel work={work} draft={draft} setDraft={setDraft} onSend={send}
    showSteps={preferences.showSteps} onTrack={openTracking} />;
  const order = <OrderPanel work={work} tracking={tracking} tab={tab} onTab={setTab}
    openAccount={openProfile} send={send} retry={() => setRetryTracker(n => n + 1)} />;

  return <XProvider theme={{
    algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
    token: {
      colorPrimary: color, borderRadius: 12,
      colorText: dark ? '#e6ebe5' : '#23372e',
      colorBgContainer: dark ? '#1e2923' : '#fffefa',
      fontFamily: 'Inter, "Segoe UI", sans-serif',
    },
    components: { Splitter: { splitBarSize: 2, splitTriggerSize: 14 } },
  }}>
    <div className="app" data-theme={dark ? 'dark' : 'light'} data-density={preferences.density}
      data-layout={usesDrawers ? 'focus' : preferences.layout} style={{ '--accent': color }}>
      <header className="site-header">
        <div className="header-brand">
          {usesDrawers && <Button type="text" aria-label="Open navigation" icon={<MenuOutlined />} onClick={() => setDrawer('nav')} />}
          <Brand />
        </div>
        <div className="header-actions">
          <Button type="text" className="city-button" icon={<EnvironmentOutlined />} onClick={openProfile}>{work.profile?.city || 'Set location'}</Button>
          <Tooltip title="Customize workspace"><Button type="text" aria-label="Customize workspace" icon={<SettingOutlined />} onClick={() => setDrawer('settings')} /></Tooltip>
          <Button type="text" aria-label="Open cart" icon={<Badge size="small" count={work.cart?.item_count || 0}><ShoppingOutlined /></Badge>} onClick={()=>revealOrder()} />
          <div className="header-rule" />
          {work.token ? <AccountMenu work={work} edit={openProfile} signOut={() => { setDraft(''); void work.logout(); }} /> :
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

      <Drawer rootClassName="twiggy-overlay" placement={drawer==='nav' ? 'left' : 'right'}
        title={drawer==='settings' ? <><ControlOutlined /> Customize workspace</> : drawer==='nav' ? 'Workspace' : 'Order workspace'}
        size={drawer==='nav' ? 300 : 380} open={Boolean(drawer)} onClose={()=>setDrawer(null)}>
        {drawer === 'nav' ? sidebar : drawer === 'order' ? order :
          drawer === 'settings' ? <WorkspaceSettings value={preferences} change={setPreferences} /> : null}
      </Drawer>

      {['demo','signup','login','profile'].includes(dialog) && <AccountModal mode={dialog}
        onClose={()=>setDialog(null)} profile={work.profile} onSave={work.saveProfile} onSession={work.setSession} />}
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
