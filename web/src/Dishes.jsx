import React, { useState } from 'react';
import { Button } from 'antd';
import { MinusOutlined, PlusOutlined } from '@ant-design/icons';
import { photoOf } from './photos.js';
import { PixelIcon } from './PixelArt.jsx';
import { rupees } from './preferences.js';
import { nextSteps, sameOrder } from './cart.js';

const kinds = { veg: 'Vegetarian', egg: 'Contains egg', nonveg: 'Not vegetarian' };

/** Show the photo of a dish by its name, or a pixel bag for a dish without one. */
export function DishPhoto({ name }) {
  const [failed, setFailed] = useState(false);
  const source = photoOf(name);
  return <span className="dish-photo">{source && !failed
    ? <img src={source} alt="" loading="lazy" decoding="async" width="480" height="360" onError={() => setFailed(true)} />
    : <PixelIcon name="bag" />}</span>;
}

/** Offer Add for a dish outside the cart, and minus and plus for one inside it. */
export function Stepper({ name, quantity, change, disabled }) {
  if (!quantity) return <Button className="add-dish" disabled={disabled} aria-label={'Add ' + name} icon={<PlusOutlined />}
    onClick={() => change(1)}>Add</Button>;
  return <span className="stepper" role="group" aria-label={'Quantity of ' + name}>
    <button type="button" disabled={disabled} aria-label={quantity === 1 ? 'Remove ' + name : 'One less ' + name}
      onClick={() => change(quantity - 1)}><MinusOutlined /></button>
    <output aria-live="polite">{quantity}</output>
    <button type="button" disabled={disabled || quantity >= 50} aria-label={'One more ' + name}
      onClick={() => change(quantity + 1)}><PlusOutlined /></button>
  </span>;
}

/** Read the quantity to show: the tapped one until the server answers, and then the saved one. */
function quantityOf(work, id) {
  return work.edits[id] ?? work.cart?.lines.find(line => line.dish_id === id)?.quantity ?? 0;
}

/** List allergens in words. Nothing listed is not the same as free of allergens. */
function allergenWords(tags) {
  return tags.length ? 'Contains ' + tags.map(tag => tag.replaceAll('_', ' ')).join(', ') : 'No allergens listed';
}

/** Show one dish from a reply. Adding from a second restaurant asks first, because an order has one restaurant. */
function DishCard({ dish, work }) {
  const [asking, setAsking] = useState(false);
  const venue = work.cart?.lines.length ? work.cart.restaurant : null;
  const other = venue && venue.id !== dish.restaurant.id;
  const problem = work.cartProblem?.id === dish.id && work.cartProblem.text;
  function change(quantity) {
    if (other && quantity) setAsking(true);
    else void work.changeDish(dish, quantity);
  }
  return <li className="dish-card">
    <DishPhoto name={dish.name} />
    <div className="dish-facts">
      <strong><i className={'veg-mark ' + dish.veg_type} role="img" aria-label={kinds[dish.veg_type]} />{dish.name}</strong>
      <span>{dish.restaurant.name}</span>
      <span>★ {dish.rating}{dish.eta_minutes != null && ' · ' + dish.eta_minutes + ' min'} · {dish.spice_level ? `spice ${dish.spice_level}/5` : 'not spicy'}</span>
      <span className={dish.allergens.length ? 'has-allergens' : undefined}>{allergenWords(dish.allergens)}</span>
    </div>
    {asking && other ? <div className="dish-swap" role="alert">
      <span>Your cart has dishes from {venue.name}. Start a new cart?</span>
      <Button size="small" onClick={() => setAsking(false)}>Keep it</Button>
      <Button size="small" type="primary" onClick={() => { setAsking(false); void work.changeDish(dish, 1, true); }}>New cart</Button>
    </div> : <div className="dish-buy"><b>{rupees(dish.price)}</b>
      <Stepper name={dish.name} quantity={quantityOf(work, dish.id)} change={change} /></div>}
    {problem && <p className="dish-problem" role="alert">{problem}</p>}
  </li>;
}

/** Show the dishes that a reply names, side by side. */
export function DishCards({ dishes, work }) {
  return <ul className="dish-cards" aria-label="Dishes in this reply">{dishes.map(dish => <DishCard key={dish.id} dish={dish} work={work} />)}</ul>;
}

/** List the dishes of the cart with their photos and quantity buttons. */
export function CartLines({ work }) {
  return <div className="cart-lines">{work.cart.lines.map(line => <div className="cart-line" key={line.dish_id}>
    <DishPhoto name={line.name} />
    <div><strong>{line.name}</strong><small>{allergenWords(line.allergens)}</small>
      {work.cartProblem?.id === line.dish_id && <small className="cart-problem" role="alert">{work.cartProblem.text}</small>}</div>
    <div className="line-side"><span>{rupees(line.line_total)}</span>
      <Stepper name={line.name} quantity={quantityOf(work, line.dish_id) || line.quantity}
        disabled={work.edits[line.dish_id] === 0} change={quantity => void work.changeDish({ id: line.dish_id, name: line.name }, quantity)} /></div>
  </div>)}</div>;
}

/** Keep the cart in reach above the message box, with its quantities and the way to the order. */
export function CartBar({ work, review, disabled }) {
  const [open, setOpen] = useState(false);
  const { cart } = work;
  if (!cart?.lines.length) return null;
  return <section className="cart-bar" aria-label="Your cart">
    {open && <><CartLines work={work} />{cart.problems.map(problem => <p className="cart-problem" key={problem}>{problem}</p>)}</>}
    <div className="cart-bar-row">
      <button type="button" className="cart-toggle" aria-expanded={open} onClick={() => setOpen(value => !value)}>
        <span className="photo-stack">{cart.lines.slice(0, 3).map(line => <DishPhoto key={line.dish_id} name={line.name} />)}</span>
        <span><strong>{cart.item_count} {cart.item_count === 1 ? 'item' : 'items'} · {rupees(cart.total)}</strong>
          <small>{cart.restaurant.name} · {open ? 'Hide' : 'Change'}</small></span>
      </button>
      <Button type="primary" disabled={disabled || Boolean(cart.problems.length) || Object.keys(work.edits).length > 0} onClick={review}>Review order</Button>
    </div>
  </section>;
}

/** Show the offer that waits for approval. After a change it can only be reviewed again, never approved. */
export function ApprovalCard({ preview, work, send, review, disabled }) {
  if (!work.cart) return null;
  const busy = disabled || Object.keys(work.edits).length > 0;
  const current = sameOrder(preview, work.cart);
  return <section className="approval-card" aria-label="Order to approve">
    <div className="cart-venue"><strong><PixelIcon name="shield" /> {preview.restaurant.name}</strong><span>{preview.eta_minutes} min</span></div>
    {work.cart.lines.length ? <CartLines work={work} /> : <p>Your cart is empty.</p>}
    <div className="cart-total"><span>{current ? preview.over_budget ? `Over your ${rupees(preview.budget)} budget` : 'Total to approve' : 'New total, not approved'}</span><strong>{rupees(work.cart.total)}</strong></div>
    <div className="approval-actions">
      <Button disabled={busy} onClick={() => send('no')}>Not now</Button>
      {current ? <Button type="primary" disabled={busy} onClick={() => send('yes')}>{preview.over_budget ? 'Allow over budget' : `Approve ${rupees(preview.total)}`}</Button>
        : <Button type="primary" disabled={busy || !work.cart.lines.length} onClick={review}>Review again</Button>}
    </div>
  </section>;
}

/** Offer likely next messages as buttons. Typing always works too. */
export function NextSteps({ answer, cart, progress, send, disabled }) {
  const steps = nextSteps(answer, cart, progress);
  if (!steps.length) return null;
  return <div className="next-steps" role="group" aria-label="Suggested replies">{steps.map(text =>
    <button type="button" key={text} disabled={disabled} onClick={() => send(text)}>{text}</button>)}</div>;
}
