import React, { useState } from 'react';
import { Alert, Button, Form, Input, InputNumber, Modal, Select, Segmented } from 'antd';
import { allergens, cities, diets } from './content.js';
import { json } from './api.js';

const startingProfile = { city: 'Bengaluru', diet: 'veg', allergens: [], budget: 500, address: '' };

/** Render the profile fields the API accepts for a session or an account. */
function ProfileFields() {
  return <>
    <div className="account-grid">
      <Form.Item name="city" label="City" rules={[{ required: true }]}><Select options={cities.map(city => ({ value: city }))} /></Form.Item>
      <Form.Item name="diet" label="Diet" rules={[{ required: true }]}><Select options={Object.entries(diets).map(([value,label]) => ({ value,label }))} /></Form.Item>
    </div>
    <Form.Item name="allergens" label="Allergens to exclude"><Select mode="multiple" options={allergens.map(value => ({ value, label: value.replaceAll('_',' ') }))} /></Form.Item>
    <div className="account-grid address">
      <Form.Item name="address" label="Delivery address"><Input maxLength={300} placeholder="Optional for a simulated order" /></Form.Item>
      <Form.Item name="budget" label="Budget (₹)" rules={[{ required: true }]}><InputNumber precision={0} min={1} max={100000} /></Form.Item>
    </div>
  </>;
}

/** Choose the allowed profile fields and leave exact coordinates to the backend. */
function profilePayload(values) {
  const { city, diet, allergens, budget, address } = { ...startingProfile, ...values };
  return { city, diet, allergens, budget, address: address.trim() || null };
}

/** Authenticate a real account or create an isolated demo profile through the existing API. */
export function AccountModal({ mode, profile, onClose, onSession, onSave }) {
  const [kind, setKind] = useState(mode);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const editing = mode === 'profile';
  async function submit(values) {
    setBusy(true);
    setError('');
    try {
      if (editing) await onSave(profilePayload(values));
      else {
        const login = { email: values.email, password: values.password };
        const path = kind === 'demo' ? '/api/eval/token' : '/api/auth/' + kind;
        const body = kind === 'demo' ? profilePayload(values) : kind === 'signup'
          ? { ...login, profile: profilePayload(values) } : login;
        const result = await json(path, { method: 'POST', body });
        onSession(result.token);
      }
      onClose();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  return <Modal open onCancel={busy ? undefined : onClose} footer={null}
    title={editing ? 'Delivery preferences' : 'Welcome to Twiggy Genie'} mask={{ closable: !busy }}>
    {!editing && <Segmented block value={kind} onChange={value => { setKind(value); setError(''); }}
      disabled={busy} options={[{value:'demo',label:'Try demo'}, {value:'login',label:'Sign in'}, {value:'signup',label:'Create account'}]} />}
    <p className="dialog-lead">{kind === 'demo' ? 'Start a fresh session with simulated orders.' :
      editing ? 'Twiggy applies these preferences to searches and checkout.' : 'Sign in to save your cart and conversations.'}</p>
    {error && <Alert type="error" showIcon message={error} />}
    <Form key={kind} layout="vertical" initialValues={{ ...startingProfile, ...(profile || {}), address: profile?.address || '' }} onFinish={submit}>
      {!editing && kind !== 'demo' && <>
        <Form.Item name="email" label="Email" rules={[{ type:'email', required:true }]}><Input autoComplete="email" maxLength={254} /></Form.Item>
        <Form.Item name="password" label="Password" rules={[{ required:true, ...(kind === 'signup' ? {min: 8} : {}) }]}>
          <Input.Password autoComplete={kind === 'signup' ? 'new-password' : 'current-password'} maxLength={128} />
        </Form.Item>
      </>}
      {kind !== 'login' && <ProfileFields />}
      <Button type="primary" htmlType="submit" block loading={busy}>
        {editing ? 'Save preferences' : kind === 'demo' ? 'Start demo' : kind === 'signup' ? 'Create account' : 'Sign in'}
      </Button>
    </Form>
  </Modal>;
}
