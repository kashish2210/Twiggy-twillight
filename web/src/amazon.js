const saved = 'twiggy.amazon';
const address = () => location.origin + '/';

/** Encode bytes for a URL without padding. */
export function urlSafe(bytes) {
  return btoa(String.fromCharCode(...bytes)).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
}

/** Build Amazon's sign-in address. The account ID is all it asks for, so no name or email arrives. */
export function amazonAddress(clientId, state, challenge, returnAddress) {
  return 'https://www.amazon.com/ap/oa?' + new URLSearchParams({
    client_id: clientId, scope: 'profile:user_id', response_type: 'code', redirect_uri: returnAddress,
    state, code_challenge: challenge, code_challenge_method: 'S256',
  });
}

/** Leave for Amazon. This tab keeps the secrets that prove the answer belongs to it, and the new profile. */
export async function goToAmazon(clientId, profile) {
  const [state, verifier] = [1, 2].map(() => urlSafe(crypto.getRandomValues(new Uint8Array(32))));
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier));
  sessionStorage.setItem(saved, JSON.stringify({ state, verifier, profile }));
  location.assign(amazonAddress(clientId, state, urlSafe(new Uint8Array(digest)), address()));
}

/** Compare Amazon's answer with what this tab saved. Return a request body, a problem or null for a normal visit. */
export function readAnswer(search, stored, returnAddress) {
  const answer = new URLSearchParams(search);
  if (!answer.has('state') || !(answer.has('code') || answer.has('error'))) return null;
  let kept = null;
  try { kept = JSON.parse(stored); } catch { /* A damaged entry counts as missing. */ }
  if (!kept?.state || kept.state !== answer.get('state')) return { problem: 'That Amazon sign-in did not start in this tab. Please try again.' };
  if (!answer.get('code')) return { problem: 'The Amazon sign-in was cancelled.' };
  return { body: { code: answer.get('code'), verifier: kept.verifier, return_address: returnAddress,
    ...(kept.profile ? { profile: kept.profile } : {}) } };
}

/** Take Amazon's answer out of the address bar and this tab, so that it is used at most once. */
export function takeAnswer() {
  let stored = null;
  try { stored = sessionStorage.getItem(saved); } catch { /* Nothing was saved. */ }
  const answer = readAnswer(location.search, stored, address());
  if (answer) {
    history.replaceState(null, '', location.pathname);
    sessionStorage.removeItem(saved);
  }
  return answer;
}
