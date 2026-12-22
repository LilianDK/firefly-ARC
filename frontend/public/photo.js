// Foto-Feld: auswählen, verkleinern, entfernen.
import { el } from './dom.js';
import { t } from './i18n.js';

export function renderPhoto(cls, f, obj, set) {
  const img = el('img', { class: 'photo-thumb', alt: t('Foto') });
  const placeholder = el('div', { class: 'photo-thumb empty', text: t('Kein Foto') });
  const file = el('input', { type: 'file', accept: 'image/*', hidden: true });
  const remove = el('button', { type: 'button', class: 'link danger', text: t('Entfernen') });
  const draw = () => {
    const has = !!obj[f.key];
    img.hidden = !has;
    placeholder.hidden = has;
    remove.hidden = !has;
    if (has) img.src = obj[f.key];
  };
  file.addEventListener('change', async () => {
    const f0 = file.files[0];
    if (!f0) return;
    try {
      set(await resizeImage(f0, 400));
      draw();
    } catch {
      alert(t('Das Bild konnte nicht gelesen werden.'));
    }
    file.value = '';
  });
  remove.addEventListener('click', () => { set(''); draw(); });
  draw();
  return el('div', { class: `${cls} photo` },
    img, placeholder,
    el('div', { class: 'photo-actions' },
      el('span', { class: 'photo-label', text: t(f.label) }),
      el('button', { type: 'button', onclick: () => file.click(), text: t('Foto wählen …') }),
      remove, file,
    ));
}

// Foto verkleinern, damit Profile in MongoDB klein bleiben
function resizeImage(file, max) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const scale = Math.min(1, max / Math.max(image.width, image.height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(image.width * scale);
      canvas.height = Math.round(image.height * scale);
      canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Bild ungültig')); };
    image.src = url;
  });
}
