import React, { forwardRef, useEffect, useRef } from 'react';
import { Alert, Badge, Button, Dropdown, Input, Segmented, Select, Skeleton, Slider, Switch, Tooltip } from 'antd';
import { Bubble, Conversations, Prompts, Sender, ThoughtChain } from '@ant-design/x';
import { CheckOutlined, EllipsisOutlined, LoadingOutlined, ReloadOutlined } from '@ant-design/icons';
import { diets, prompts, stages } from './content.js';
import { defaults, modelOptions, pixelAccents, rupees } from './preferences.js';
import { ApprovalCard, CartBar, CartLines, DishCards, NextSteps } from './Dishes.jsx';
import { Reply } from './markdown.js';
import { PixelIcon } from './PixelArt.jsx';
import { LetterRings, MotionButton, PixelGenie } from './PixelGenie.jsx';
import { OrderScene } from './OrderScene.jsx';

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
    <Button type="primary" icon={<PixelIcon name="plus" />} className="new-chat" onClick={onClear}>New conversation</Button>
    <Conversations className="thread-list" activeKey="genie" items={[
      { key:'genie', label:hasHistory ? 'Current conversation' : 'Chat with Genie', icon:<PixelIcon name="chat" /> },
    ]} onActiveChange={onHome} />
    <span className="nav-label nav-gap">PREFERENCES</span>
    <button className="rail-action" onClick={onProfile}><PixelIcon name="heart" /><span>Delivery preferences</span></button>
    <button className="rail-action" onClick={onConnect}><PixelIcon name="bolt" /><span>Connect an assistant</span></button>
    <button className="rail-action" onClick={onSettings}><PixelIcon name="settings" /><span>Customize workspace</span></button>
    <div className="rail-end">
      <button className="profile-tile" onClick={onProfile}>
        <span className="profile-icon"><PixelIcon name="home" /></span>
        <span><strong>{profile?.city || 'Delivery profile'}</strong>
          <small>{profile ? diets[profile.diet] + ' · ' + rupees(profile.budget) : 'Set your city and diet'}</small></span>
        <PixelIcon name="next" />
      </button>
    </div>
  </aside>;
}

/** Pair the interactive bowl with prompts that fill the draft and never send a message. */
function WelcomePanel({ choose, animation }) {
  return <div className="welcome">
    <div className="pixel-hero">
      <PixelGenie motion={animation.motion} />
      <MotionButton {...animation} />
    </div>
    <h1 className="pixel-question">What are you <span>craving?</span></h1>
    <Prompts className="prompt-grid" items={prompts.map(({key, label, description}) => ({
      key, icon:<span className="prompt-icon"><PixelIcon name={key} /></span>, label, description,
    }))} onItemClick={({ data }) => choose(prompts.find(prompt => prompt.key === data.key).prompt)} />
  </div>;
}

/** Summarize public tool events without exposing model reasoning, arguments or credentials. */
function Activity({ steps, streaming }) {
  if (!steps.length) return null;
  return <details className="activity" open={streaming ? true : undefined}>
    <summary><PixelIcon name="bolt" /> {streaming ? 'Genie is working' : 'Tool activity'} <span>{steps.length}</span></summary>
    <ThoughtChain items={steps.map((step, index) => ({
      key: String(step.number || index),
      title: step.label || step.tool,
      description: step.result || step.note || undefined,
      status: step.state === 'running' ? 'loading' : (step.state === 'done' || step.ok) ? 'success' : 'error',
    }))} />
  </details>;
}

/** Keep the approved order's scene visible beside chat when tracking lives in a drawer. */
function FinalCard({ answer, work, disabled, send, review, onTrack, inlineTracking, animation }) {
  if (!answer) return null;
  const { kind, preview, order } = answer;
  if (kind === 'placed' && order) return <div className="placed-card">
    {inlineTracking && <OrderScene tracking={inlineTracking} expectedId={order.order_id} animation={animation} inline />}
    <div className="final-card">
      <span className="final-mark"><CheckOutlined /></span>
      <div><strong>Order placed</strong><small>{order.order_id} · {rupees(order.total)}</small></div>
      <Button onClick={onTrack}>Track order</Button>
    </div>
  </div>;
  if (kind !== 'approval') return null;
  if (preview) return <ApprovalCard preview={preview} work={work} send={send} review={review} disabled={disabled} />;
  return <div className="final-card">
    <span className="final-mark"><PixelIcon name="shield" /></span>
    <div><strong>Another confirmation is needed</strong><small>Read Genie’s latest message before replying.</small></div>
    <Button disabled={disabled} onClick={() => send('no')}>Not now</Button>
    <Button type="primary" disabled={disabled} onClick={() => send('yes')}>Yes, place the order</Button>
  </div>;
}

/** Display streamed chat, pixel reactions and an input that submits only explicit user replies. */
export const ChatPanel = forwardRef(function ChatPanel({
  work, draft, setDraft, onSend, onReview, model, onModel, showSteps, onTrack, motion, reducedMotion, toggleMotion, inlineTracking, progress, demoLeft, onSignUp,
}, ref) {
  const scroll = useRef(null);
  const bottom = useRef(null);
  const nearEnd = useRef(true);
  const hasChat = Boolean(work.chat.lines.length || work.pending);
  const inlineOrderId = inlineTracking?.events.at(-1)?.order_id;
  const animation = { motion, reducedMotion, toggleMotion };
  const items = work.chat.lines.map((line,index) => ({
    key: String(index), role: line.role === 'assistant' ? 'ai' : 'user', content: line.text,
    ...(line.dishes?.length ? { extraInfo: { dishes: line.dishes }, footer: <DishCards dishes={line.dishes} work={work} /> } : {}),
  }));
  if (work.pending) items.push({ role:'user', key:'pending', content:work.pending.text });
  if (work.live.text) items.push({ role:'ai', key:'live', content:work.live.text });
  const trace = work.pending ? work.live.steps : work.chat.last?.calls || [];
  // Whoever sends something or presses Review order wants to see the answer, wherever they had scrolled to.
  useEffect(() => { if (work.pending) nearEnd.current = true; }, [work.pending]);
  useEffect(() => {
    if (scroll.current && bottom.current) {
      if (!hasChat) scroll.current.scrollTop = 0;
      else if (nearEnd.current) {
        const follow = () => { if (nearEnd.current && scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight; };
        follow();
        // Cards and bubbles take a moment to get their final height.
        const late = setTimeout(follow, 350);
        return () => clearTimeout(late);
      }
    }
    return undefined;
  }, [work.chat.lines, work.pending, work.live, hasChat, inlineOrderId]);

  return <section className="chat-panel" ref={ref} aria-label="Chat with Genie" data-motion={motion ? 'play' : 'stop'}>
    {hasChat && motion && <LetterRings />}
    <div className="chat-scroll" ref={scroll} onScroll={() => {
      const view = scroll.current;
      nearEnd.current = view.scrollHeight - view.scrollTop - view.clientHeight < 180;
    }}>
      {!hasChat && <WelcomePanel animation={animation}
        choose={value => { setDraft(value); document.querySelector('.composer textarea')?.focus(); }} />}
      {hasChat && <div className="conversation">
        <div className="thread-title"><span><PixelIcon name="pixel" /></span>
          <div><h1>Chat with Genie</h1><small>Tell Genie what you’d like to eat</small></div></div>
        <Bubble.List className="bubbles" items={items} autoScroll={false} role={{
          ai: { placement:'start', variant:'outlined', shape:'corner',
            contentRender: (text, { key, extraInfo }) => <Reply text={text} live={key === 'live'} dishes={extraInfo?.dishes} /> },
          user: { placement:'end', variant:'filled', shape:'corner' },
        }} />
        {showSteps && <Activity steps={trace} streaming={work.working} />}
        {work.working && !work.live.text && <p className="waiting" role="status"><LoadingOutlined /> Waiting for Genie’s reply</p>}
        {!work.pending && <FinalCard answer={work.chat.last} work={work} disabled={work.working} send={onSend} review={onReview} onTrack={onTrack}
          inlineTracking={inlineTracking} animation={animation} />}
        {!work.pending && <NextSteps answer={work.chat.last} cart={work.cart} progress={progress} send={onSend} disabled={work.working} />}
      </div>}
      <div ref={bottom} />
    </div>
    <div className="composer">
      {work.problem && <Alert type="warning" showIcon message={work.problem}
        action={work.pending && !work.working ? <Button size="small" onClick={() => work.send('', true)}>Reconnect</Button> : null} />}
      {hasChat && (work.pending || work.chat.last?.kind !== 'approval') && <CartBar work={work} review={onReview} disabled={work.working || Boolean(work.pending)} />}
      <div className="composer-row">
        {hasChat && <PixelGenie compact motion={motion} working={work.working} replyTurn={work.chat.turn} />}
        <Sender value={draft} onChange={setDraft} onSubmit={onSend}
          readOnly={work.working || Boolean(work.pending)}
          disabled={work.loading || Boolean(work.pending)}
          components={{ input: MessageInput }}
          suffix={(_, { components: { SendButton } }) => <SendButton aria-label="Send message" icon={<PixelIcon name="send" />} />}
          placeholder="Try “find me something spicy under ₹300”"
          maxLength={1000} autoSize={{minRows:2,maxRows:5}} />
      </div>
      <div className="composer-foot">
        {work.models.length > 1 && <Select className="model-picker" size="small" variant="borderless" aria-label="AI model"
          value={model} onChange={onModel} disabled={work.working || Boolean(work.pending)} popupMatchSelectWidth={false}
          classNames={{ popup: { root: 'model-list' } }} onOpenChange={open => { if (open) void work.refreshModels(); }} options={modelOptions(work.models)} />}
        {demoLeft != null && <Button size="small" type="link" className="demo-left" onClick={onSignUp}>
          {demoLeft ? `Demo: ${demoLeft} ${demoLeft === 1 ? 'message' : 'messages'} left` : 'Demo ended. Create a free account'}</Button>}
        <span className="approval-note"><PixelIcon name="shield" /> Orders require your approval</span>
        {hasChat && <MotionButton {...animation} />}
      </div>
    </div>
  </section>;
});

/** Render current cart facts and theme the empty illustration without changing its account action. */
function CartPane({ work, openAccount, review }) {
  const { cart, cartError: error, token, refreshCart: refresh } = work;
  if (error) return <Alert message={error} type="warning" action={<Button size="small" onClick={() => refresh()}>Retry</Button>} />;
  if (token && !cart) return <Skeleton active paragraph={{rows:3}} />;
  if (!cart?.lines?.length) return <div className="cart-empty">
    <div className="bag-tile"><PixelIcon name="bag" /><span>✦</span></div>
    <strong>{token ? 'Your cart is empty' : 'Your cart starts here'}</strong>
    <p>{token ? 'Ask Genie to add something you like.' : 'Start a session to see dishes as you add them.'}</p>
    {!token && <Button onClick={openAccount}>Try demo</Button>}
  </div>;
  return <div className="cart-filled">
    <div className="cart-venue"><strong>{cart.restaurant?.name}</strong><span>{cart.eta_minutes != null && cart.eta_minutes + ' min'}</span></div>
    <CartLines work={work} />
    {(cart.problems || []).map(problem => <p className="cart-problem" key={problem}>{problem}</p>)}
    <div className="cart-total"><span>Total</span><strong>{rupees(cart.total)}</strong></div>
    <Button block type="primary" onClick={review} disabled={Boolean(cart.problems?.length || work.working || work.pending || Object.keys(work.edits).length)}>Review order</Button>
  </div>;
}

/** Show the latest scene alongside the stream history. Cancelled orders have no upcoming stages. */
function Timeline({ tracking, retry, compact, animation }) {
  const last = tracking.events.at(-1);
  const cancelled = last?.status === 'CANCELLED';
  const list = cancelled ? [...stages.filter(([id]) => tracking.events.some(item => item.status === id)), ['CANCELLED','Cancelled']] : stages;
  return <div className={'order-timeline ' + (compact ? 'compact-timeline' : '')}>
    {tracking.error && <Alert type="warning" message={tracking.error} action={<Button size="small" onClick={retry}>Retry</Button>} />}
    {last ? <div className="tracking-summary"><strong>{last.restaurant}</strong><small>{last.order_id}</small></div>
      : <p className="tracking-intro">{tracking.state === 'loading' ? 'Checking for an order…' : 'Live updates appear here once you place an order.'}</p>}
    <div className="tracking-detail">
    <OrderScene tracking={tracking} animation={animation} />
    <ol>
      {list.map(([id,label]) => {
        const reached = tracking.events.find(item => item.status === id);
        const current = reached && id === last?.status;
        return <li key={id} aria-current={current ? 'step' : undefined} className={current ? 'current' : reached ? 'reached' : ''}>
          <span className="stage-dot">{reached && !current ? <CheckOutlined /> : null}</span>
          <div><strong>{label}</strong>{reached && <small>{reached.text}</small>}</div>
          {reached && <time dateTime={reached.since}>{new Intl.DateTimeFormat('en-IN', {hour:'numeric',minute:'2-digit'}).format(new Date(reached.since))}</time>}
        </li>;
      })}
    </ol>
    </div>
  </div>;
}

/** Use the same tracking events and animation preference in both the cart summary and full tracker. */
export function OrderPanel({ work, tracking, tab, onTab, openAccount, review, retry, animation }) {
  const compactTracking = tab === 'cart' && !work.cart?.lines?.length;
  return <aside className="order-panel" aria-label="Order workspace">
    <div className="order-title"><span className="order-symbol"><PixelIcon name="basket" /></span>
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
      <CartPane work={work} openAccount={openAccount} review={review} />
      {compactTracking && <div className="tracking-section"><div className="tracking-title"><PixelIcon name="clock" /> <h3>Order tracking</h3></div>
        <Timeline tracking={tracking} retry={retry} animation={animation} compact /></div>}
    </> : <div className="tracking-section standalone"><Timeline tracking={tracking} retry={retry} animation={animation} /></div>}
  </aside>;
}

/** Choose pixel accents and pane sizes. The system motion setting takes precedence over the switch. */
export function WorkspaceSettings({ value, change, reducedMotion }) {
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
    <div className="toggle-line">
      <label htmlFor="motion-toggle">{reducedMotion ? 'Motion off in system settings' : 'Pixel animation'}</label>
      <Switch id="motion-toggle" disabled={reducedMotion} checked={value.pixelMotion && !reducedMotion}
        onChange={v=>set('pixelMotion',v)} /></div>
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
    <label>Accent color</label>
    <div className="swatches">{Object.entries(pixelAccents).map(([name,color]) =>
      <button key={name} style={{'--swatch': color}} aria-label={name} aria-pressed={value.pixelAccent===name}
        onClick={()=>set('pixelAccent',name)}>{value.pixelAccent===name && <CheckOutlined />}</button>)}</div>
    <label>Density</label>
    <Segmented block value={value.density} onChange={v=>set('density',v)} options={[
      {value:'comfortable',label:'Comfortable'}, {value:'compact',label:'Compact'},
    ]}/>
    <div className="toggle-line"><label htmlFor="steps-toggle">Visible tool activity</label><Switch id="steps-toggle" checked={value.showSteps} onChange={v=>set('showSteps',v)} /></div>
    <Button block icon={<ReloadOutlined />} onClick={()=>change({ ...defaults })}>Reset workspace</Button>
    <p className="settings-links"><a href="/photo-credits.html" target="_blank" rel="noreferrer">Photo credits</a> · <a href="/privacy.html" target="_blank" rel="noreferrer">Privacy</a></p>
  </div>;
}

/** Offer account actions from one labeled menu. */
export function AccountMenu({ work, edit, signUp, signOut }) {
  return <Dropdown trigger={['click']} menu={{ items:[
    ...(signUp ? [{ key:'signup', label:'Create account', onClick:signUp }] : []),
    { key:'profile', label:'Delivery preferences', onClick:edit },
    { key:'logout', label:'Sign out', onClick:signOut },
  ] }}><Button type="text" className="account-button" aria-label="Account menu"><span>{work.profile?.email?.[0]?.toUpperCase() || 'T'}</span><EllipsisOutlined /></Button></Dropdown>;
}
