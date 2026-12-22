import React, { forwardRef, useEffect, useRef } from 'react';
import { Alert, Badge, Button, Dropdown, Input, Segmented, Skeleton, Slider, Switch, Tag, Tooltip } from 'antd';
import { Bubble, Conversations, Prompts, Sender, ThoughtChain } from '@ant-design/x';
import {
  ArrowRightOutlined, CheckOutlined, ClockCircleOutlined, CompassOutlined, ControlOutlined,
  EllipsisOutlined, HeartOutlined, HomeOutlined, LoadingOutlined, MessageOutlined, PlusOutlined,
  ReloadOutlined, SafetyCertificateOutlined, SettingOutlined, ShoppingOutlined, ThunderboltOutlined,
} from '@ant-design/icons';
import { diets, prompts, stages } from './content.js';
import { accents, defaults, rupees } from './preferences.js';

/** Give the composer a persistent accessible name even when the placeholder disappears. */
const MessageInput = forwardRef(function MessageInput(props, ref) {
  return <Input.TextArea {...props} ref={ref} aria-label="Message Genie" />;
});

/** Render Twiggy's existing brand mark and wordmark. */
export function Brand() {
  return <span className="brand"><span className="brand-icon"><img src="/logo.svg" alt="" /></span>
    <span>Twiggy<span className="brand-accent"> Genie</span></span></span>;
}

/** Show the user's one server-backed conversation and delivery controls. */
export function Sidebar({ profile, hasHistory, onHome, onClear, onProfile, onSettings, onConnect }) {
  return <aside className="sidebar" aria-label="Workspace navigation">
    <span className="nav-label">WORKSPACE</span>
    <Button type="primary" icon={<PlusOutlined />} className="new-chat" onClick={onClear}>New conversation</Button>
    <Conversations className="thread-list" activeKey="genie" items={[
      { key:'genie', label:hasHistory ? 'Current conversation' : 'Chat with Genie', icon:<MessageOutlined /> },
    ]} onActiveChange={onHome} />
    <span className="nav-label nav-gap">PREFERENCES</span>
    <button className="rail-action" onClick={onProfile}><HeartOutlined /><span>Delivery preferences</span></button>
    <button className="rail-action" onClick={onConnect}><ThunderboltOutlined /><span>Connect an assistant</span></button>
    <button className="rail-action" onClick={onSettings}><SettingOutlined /><span>Customize workspace</span></button>
    <div className="rail-end">
      <button className="profile-tile" onClick={onProfile}>
        <span className="profile-icon"><HomeOutlined /></span>
        <span><strong>{profile?.city || 'Delivery profile'}</strong>
          <small>{profile ? diets[profile.diet] + ' · ' + rupees(profile.budget) : 'Set your city and diet'}</small></span>
        <ArrowRightOutlined />
      </button>
    </div>
  </aside>;
}

/** Present first-run prompts without inventing menu listings or account activity. */
function WelcomePanel({ choose }) {
  return <div className="welcome">
    <div className="food-hero">
      <div className="food-copy">
        <span className="food-eyebrow"><CompassOutlined /> YOUR AI FOOD COMPANION</span>
        <h1>What are you<br />craving?</h1>
        <p>Tell Genie what sounds good. Browse dishes, build a cart, and follow your order here.</p>
      </div>
    </div>
    <div className="suggestion-title"><h2>Find your next bite</h2><span>Pick an idea to start</span></div>
    <Prompts className="prompt-grid" items={prompts.map(({key, icon:Icon, label, description}) => ({
      key, icon:<span className={'prompt-icon ' + key}><Icon /></span>, label, description,
    }))} onItemClick={({ data }) => choose(prompts.find(prompt => prompt.key === data.key).prompt)} />
  </div>;
}

/** Summarize public tool events without exposing model reasoning, arguments or credentials. */
function Activity({ steps, streaming }) {
  if (!steps.length) return null;
  return <details className="activity" open={streaming ? true : undefined}>
    <summary><ThunderboltOutlined /> {streaming ? 'Genie is working' : 'Tool activity'} <span>{steps.length}</span></summary>
    <ThoughtChain items={steps.map((step, index) => ({
      key: String(step.number || index),
      title: step.label || step.tool,
      description: step.result || step.note || undefined,
      status: step.state === 'running' ? 'loading' : (step.state === 'done' || step.ok) ? 'success' : 'error',
    }))} />
  </details>;
}

/** Render authoritative preview and order totals from the final response. */
function FinalCard({ answer, disabled, send, onTrack }) {
  if (!answer) return null;
  const { kind, preview, order } = answer;
  if (kind === 'placed' && order) return <div className="final-card">
    <span className="final-mark"><CheckOutlined /></span>
    <div><strong>Order placed</strong><small>{order.order_id} · {rupees(order.total)}</small></div>
    <Button onClick={onTrack}>Track order</Button>
  </div>;
  if (kind !== 'approval') return null;
  return <div className="final-card">
    <span className="final-mark"><SafetyCertificateOutlined /></span>
    <div><strong>{preview ? 'Review your order' : 'Another confirmation is needed'}</strong>
      <small>{preview ? [rupees(preview.total), preview.eta_minutes != null && preview.eta_minutes + ' min'].filter(Boolean).join(' · ') : 'Read Genie’s latest message before replying.'}</small></div>
    <Button disabled={disabled} onClick={() => send('no')}>Reply no</Button>
    <Button type="primary" disabled={disabled} onClick={() => send('yes')}>Reply yes</Button>
  </div>;
}

/** Display conversation history, streamed text and an input that submits only explicit user replies. */
export const ChatPanel = forwardRef(function ChatPanel({ work, draft, setDraft, onSend, showSteps, onTrack }, ref) {
  const scroll = useRef(null);
  const bottom = useRef(null);
  const nearEnd = useRef(true);
  const hasChat = Boolean(work.chat.lines.length || work.pending);
  const items = work.chat.lines.map((line,index) => ({
    key: String(index), role: line.role === 'assistant' ? 'ai' : 'user', content: line.text,
  }));
  if (work.pending) items.push({ role:'user', key:'pending', content:work.pending.text });
  if (work.live.text) items.push({ role:'ai', key:'live', content:work.live.text });
  const trace = work.pending ? work.live.steps : work.chat.last?.calls || [];
  useEffect(() => {
    if (nearEnd.current && scroll.current && bottom.current) {
      scroll.current.scrollTop = scroll.current.scrollHeight;
    }
  }, [work.chat.lines, work.pending, work.live]);

  return <section className="chat-panel" ref={ref} aria-label="Chat with Genie">
    <div className="chat-scroll" ref={scroll} onScroll={() => {
      const view = scroll.current;
      nearEnd.current = view.scrollHeight - view.scrollTop - view.clientHeight < 180;
    }}>
      {!hasChat && <WelcomePanel choose={value => { setDraft(value); document.querySelector('.composer textarea')?.focus(); }} />}
      {hasChat && <div className="conversation">
        <div className="thread-title"><span><MessageOutlined /></span><div><h1>Chat with Genie</h1><small>Tell Genie what you’d like to eat</small></div></div>
        <Bubble.List className="bubbles" items={items} autoScroll={false} role={{
          ai: { placement:'start', variant:'outlined', shape:'corner' },
          user: { placement:'end', variant:'filled', shape:'corner' },
        }} />
        {showSteps && <Activity steps={trace} streaming={work.working} />}
        {work.working && !work.live.text && <p className="waiting" role="status"><LoadingOutlined /> Waiting for Genie’s reply</p>}
        {!work.pending && <FinalCard answer={work.chat.last} disabled={work.working} send={onSend} onTrack={onTrack} />}
      </div>}
      <div ref={bottom} />
    </div>
    <div className="composer">
      {work.problem && <Alert type="warning" showIcon message={work.problem}
        action={work.pending && !work.working ? <Button size="small" onClick={() => work.send('', true)}>Reconnect</Button> : null} />}
      <Sender value={draft} onChange={setDraft} onSubmit={onSend}
        readOnly={work.working || Boolean(work.pending)}
        disabled={work.loading || Boolean(work.pending)}
        components={{ input: MessageInput }}
        suffix={(_, { components: { SendButton } }) => <SendButton aria-label="Send message" />}
        placeholder="Try “find me something spicy under ₹300”"
        maxLength={1000} autoSize={{minRows:2,maxRows:5}} />
      <div className="composer-foot"><SafetyCertificateOutlined /> Orders require your approval</div>
    </div>
  </section>;
});

/** Render current cart lines and amounts from the read-only cart response. */
function CartPane({ cart, error, token, refresh, openAccount, send }) {
  if (error) return <Alert message={error} type="warning" action={<Button size="small" onClick={() => refresh()}>Retry</Button>} />;
  if (token && !cart) return <Skeleton active paragraph={{rows:3}} />;
  if (!cart?.lines?.length) return <div className="cart-empty">
    <div className="bag-tile"><ShoppingOutlined /><span>✦</span></div>
    <strong>{token ? 'Your cart is empty' : 'Your cart starts here'}</strong>
    <p>{token ? 'Ask Genie to add something you like.' : 'Start a session to see dishes as you add them.'}</p>
    {!token && <Button onClick={openAccount}>Try demo</Button>}
  </div>;
  return <div className="cart-filled">
    <div className="cart-venue"><strong>{cart.restaurant?.name}</strong><span>{cart.eta_minutes != null && cart.eta_minutes + ' min'}</span></div>
    {cart.lines.map(line => <div className="cart-line" key={line.dish_id}>
      <span className="quantity">{line.quantity}×</span><div><strong>{line.name}</strong>
        <small>{line.allergens.length ? line.allergens.map(tag => tag.replaceAll('_',' ')).join(', ') : 'No allergens listed'}</small></div>
      <span>{rupees(line.line_total)}</span>
    </div>)}
    {(cart.problems || []).map(problem => <p className="cart-problem" key={problem}>{problem}</p>)}
    <div className="cart-total"><span>Total</span><strong>{rupees(cart.total)}</strong></div>
    <Button block type="primary" onClick={() => send('Show my order preview.')} disabled={Boolean(cart.problems?.length)}>Review order</Button>
  </div>;
}

/** Display real tracking events or clearly labeled future stages in the simulated lifecycle. */
function Timeline({ tracking, retry, compact }) {
  const last = tracking.events.at(-1);
  const cancelled = last?.status === 'CANCELLED';
  const list = cancelled ? [...stages.filter(([id]) => tracking.events.some(item => item.status === id)), ['CANCELLED','Cancelled']] : stages;
  return <div className={'order-timeline ' + (compact ? 'compact-timeline' : '')}>
    {tracking.error && <Alert type="warning" message={tracking.error} action={<Button size="small" onClick={retry}>Retry</Button>} />}
    {last ? <div className="tracking-summary"><div><strong>{last.restaurant}</strong><small>{last.order_id}</small></div>
      <Tag color={cancelled ? 'red' : tracking.state === 'live' ? 'green' : 'default'}>{tracking.state === 'live' ? 'Live' :
        tracking.state === 'reconnecting' ? 'Reconnecting' : cancelled ? 'Cancelled' : last.final ? 'Complete' : 'Paused'}</Tag></div>
      : <p className="tracking-intro">{tracking.state === 'loading' ? 'Checking for an order…' : 'Live updates appear here once you place an order.'}</p>}
    <ol>
      {list.map(([id,label]) => {
        const reached = tracking.events.find(item => item.status === id);
        const current = reached && id === last?.status;
        return <li key={id} className={current ? 'current' : reached ? 'reached' : ''}>
          <span className="stage-dot">{reached && !current ? <CheckOutlined /> : null}</span>
          <div><strong>{label}</strong>{reached && <small>{reached.text}</small>}</div>
          {reached && <time dateTime={reached.since}>{new Intl.DateTimeFormat('en-IN', {hour:'numeric',minute:'2-digit'}).format(new Date(reached.since))}</time>}
        </li>;
      })}
    </ol>
  </div>;
}

/** Switch between cart and tracking, showing an order only after a real status arrives. */
export function OrderPanel({ work, tracking, tab, onTab, openAccount, send, retry }) {
  const compactTracking = tab === 'cart' && !work.cart?.lines?.length;
  return <aside className="order-panel" aria-label="Order workspace">
    <div className="order-title"><span className="order-symbol"><ShoppingOutlined /></span>
      <div><h2>Your order</h2><p>Cart and delivery</p></div>
      <Tooltip title="Refresh cart"><Button aria-label="Refresh cart" type="text" icon={<ReloadOutlined />} disabled={!work.token} onClick={() => work.refreshCart()} /></Tooltip>
    </div>
    <div className="order-tabs">
      <Segmented block value={tab} onChange={onTab} options={[
        { value:'cart', label:<span>Cart {work.cart?.item_count > 0 && <Badge count={work.cart.item_count} />}</span> },
        { value:'track', label:'Tracking' },
      ]}/>
    </div>
    {tab === 'cart' ? <>
      <CartPane cart={work.cart} error={work.cartError} token={work.token} refresh={work.refreshCart} openAccount={openAccount} send={send} />
      {compactTracking && <div className="tracking-section"><div className="tracking-title"><ClockCircleOutlined /> <h3>Order tracking</h3></div>
        <Timeline tracking={tracking} retry={retry} compact /></div>}
    </> : <div className="tracking-section standalone"><Timeline tracking={tracking} retry={retry} /></div>}
  </aside>;
}

/** Persist supported settings through the parent and allow one-action layout restoration. */
export function WorkspaceSettings({ value, change }) {
  const set = (key,next) => change({ ...value, [key]:next });
  function sizeOf(key,index) {
    return Math.round(value[key][index] || defaults[key][index]);
  }
  function balancedSize(index, next) {
    const sizes = [...value.sizes];
    sizes[index] = next;
    sizes[1] = 100 - sizes[0] - sizes[2];
    set('sizes',sizes);
  }
  return <div className="settings">
    <label>Panel layout</label>
    <Segmented block value={value.layout} onChange={v=>set('layout',v)} options={[
      {value:'balanced',label:'Side by side'}, {value:'focus',label:'Chat focus'}, {value:'stacked',label:'Stacked'},
    ]} />
    {value.layout === 'balanced' && <div className="pane-controls">
      <label>Navigation width <output>{sizeOf('sizes',0)}%</output></label>
      <Slider ariaLabelForHandle="Navigation width" min={15} max={Math.min(28,64-value.sizes[2])}
        value={sizeOf('sizes',0)} onChange={v=>balancedSize(0,v)} />
      <label>Order panel width <output>{sizeOf('sizes',2)}%</output></label>
      <Slider ariaLabelForHandle="Order panel width" min={22} max={Math.min(45,64-value.sizes[0])}
        value={sizeOf('sizes',2)} onChange={v=>balancedSize(2,v)} />
    </div>}
    {value.layout === 'stacked' && <div className="pane-controls">
      <label>Order panel height <output>{sizeOf('stacked',1)}%</output></label>
      <Slider ariaLabelForHandle="Order panel height" min={21} max={56}
        value={sizeOf('stacked',1)} onChange={v=>set('stacked',[100-v,v])} />
    </div>}
    <label>Appearance</label>
    <Segmented block value={value.appearance} onChange={v=>set('appearance',v)} options={['light','dark','system'].map(v=>({value:v,label:v[0].toUpperCase()+v.slice(1)}))} />
    <label>Accent color</label>
    <div className="swatches">{Object.entries(accents).map(([name,color]) =>
      <button key={name} style={{'--swatch': color}} aria-label={name} aria-pressed={value.accent===name}
        onClick={()=>set('accent',name)}>{value.accent===name && <CheckOutlined />}</button>)}</div>
    <label>Density</label>
    <Segmented block value={value.density} onChange={v=>set('density',v)} options={[
      {value:'comfortable',label:'Comfortable'}, {value:'compact',label:'Compact'},
    ]}/>
    <div className="toggle-line"><label htmlFor="steps-toggle">Visible tool activity</label><Switch id="steps-toggle" checked={value.showSteps} onChange={v=>set('showSteps',v)} /></div>
    <Button block icon={<ReloadOutlined />} onClick={()=>change({ ...defaults })}>Reset workspace</Button>
  </div>;
}

/** Offer account actions from one labeled menu. */
export function AccountMenu({ work, edit, signOut }) {
  return <Dropdown trigger={['click']} menu={{ items:[
    { key:'profile', label:'Delivery preferences', onClick:edit },
    { key:'logout', label:'Sign out', onClick:signOut },
  ] }}><Button type="text" className="account-button" aria-label="Account menu"><span>{work.profile?.email?.[0]?.toUpperCase() || 'T'}</span><EllipsisOutlined /></Button></Dropdown>;
}
