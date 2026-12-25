const shop = document.querySelector('.shop');
const text = shop.querySelector('.speech span');
const request = text.textContent;
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
let timer;

/** Restore the complete HTML immediately, including when motion is disabled mid-sentence. */
function finish() {
  clearInterval(timer);
  text.textContent = request;
  shop.removeAttribute('data-playing');
}

/** Keep the original sentence in flow so typing never changes the chat size. */
function playOnce() {
  if (reduce.matches) return finish();
  shop.dataset.playing = 'typing';
  let count = 0;
  timer = setInterval(() => {
    text.textContent = request.slice(0, ++count);
    if (count === request.length) {
      clearInterval(timer);
      shop.dataset.playing = 'search';
    }
  }, 27);
}

if (!reduce.matches && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return;
    observer.disconnect();
    playOnce();
  });
  text.parentElement.dataset.request = request;
  shop.dataset.playing = 'ready';
  observer.observe(shop);
  reduce.addEventListener('change', () => {
    observer.disconnect();
    finish();
  }, { once: true });
}

const copy = document.querySelector('.address button');
const address = document.querySelector('.address code');
const feedback = document.querySelector('.feedback');

/** Copy the displayed endpoint on request. Leave the exact text selected if clipboard access fails. */
async function copyAddress() {
  try {
    await navigator.clipboard.writeText(address.textContent);
    feedback.textContent = 'Address copied.';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(address);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    feedback.textContent = 'Address selected. Use your device’s Copy command.';
  }
}
copy.hidden = false;
copy.addEventListener('click', copyAddress);
