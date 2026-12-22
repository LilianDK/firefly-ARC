// Bereitschaft: Sind Text-Extraktor und Sprachmodell erreichbar?
// Die KI-Verbindung selbst kommt aus der Umgebung des Profil-Service (Argo-CD-Manifest bzw. .env).
import { api } from './api.js';
import { $ } from './dom.js';
import { t } from './i18n.js';

function setReady(text, kind) {
  const el = $('#ready');
  el.textContent = text;
  el.className = `ready ${kind}`;
  el.hidden = false;
}

export async function showReadiness() {
  setReady(t('Prüfe Verbindung …'), '');
  try {
    const s = await api('/status');
    const parts = [
      `${t('Extractor')} ${s.extractor ? 'ok' : t('nicht erreichbar')}`,
      s.llm.ok ? `LLM ${s.llm.model} ${t('erreichbar')}` : `LLM: ${t(s.llm.message)}`,
    ];
    setReady(`${s.ok ? t('Bereit') : t('Nicht bereit')}: ${parts.join(' · ')}`, s.ok ? 'ok' : 'warn');
  } catch (err) {
    setReady(`${t('Status unbekannt')}: ${err.message}`, 'warn');
  }
}
