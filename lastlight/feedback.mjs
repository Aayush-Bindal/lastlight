import { modelVersion, sunset } from './model.mjs';
import { indiaDay } from './weather.mjs';

const observationPrefix = 'saanjh-evening/';
const shareableVersions = [modelVersion, 'india-0.4'];
const hourMs = 3_600_000;

function eveningKey(point, day) {
  return observationPrefix + point.join(',') + '/' + day;
}

function readEvening(point, day) {
  const entry = JSON.parse(localStorage.getItem(eveningKey(point, day)));
  return entry ?? { point, day, forecasts: [] };
}

// The centre of each window is already in models. Avoid storing it twice.
function snapshotOf({ version, day, point, time, kind, fetchedAt, index, warnings, data }) {
  const windows = Object.fromEntries(Object.entries(data.windows).map(([name, phases]) =>
    [name, Object.fromEntries(Object.entries(phases).filter(([offset]) => offset !== '0'))]));
  return { version, day, point, time, kind, fetchedAt, index, warnings, data: { ...data, windows } };
}

// Keep the latest available forecast at each decision time, plus the last live one.
// A refresh in the final hour must not overwrite the three-hour prediction.
export function retainForecast(result) {
  if (result.kind !== 'live' || result.fetchedAt >= result.time) return;
  const { point, day } = result;
  const entry = readEvening(point, day);
  if (entry.observedAt) return;
  const snapshots = [...entry.forecasts, snapshotOf(result)].sort((a, b) => b.fetchedAt - a.fetchedAt);
  const wanted = [0, 45, 180, 360].map(minutes =>
    snapshots.find(item => item.fetchedAt <= result.time - minutes * 60_000));
  entry.forecasts = [...new Set(wanted.filter(Boolean))];
  const cutoff = indiaDay(Date.now() - 4 * 24 * hourMs);
  for (const key of Object.keys(localStorage)) {
    if (key.startsWith(observationPrefix) && key.split('/').at(-1) < cutoff) {
      const old = JSON.parse(localStorage.getItem(key));
      if (!old?.stars) localStorage.removeItem(key);
    }
  }
  localStorage.setItem(eveningKey(point, day), JSON.stringify(entry));
}

function observations(point) {
  const prefix = eveningKey(point, '');
  return Object.keys(localStorage).filter(key => key.startsWith(prefix)).sort()
    .map(key => JSON.parse(localStorage.getItem(key))).filter(entry => entry?.stars);
}

// Coarse lead bands keep early forecasts separate from last-minute decisions.
function leadBand(snapshot) {
  const hours = (snapshot.time - snapshot.fetchedAt) / hourMs;
  if (!(hours > 0)) return;
  return [1.5, 6, 12].find(limit => hours <= limit);
}

// Shrink the empirical residual toward zero. Only earlier, similar live scores
// influence a correction, with twelve neutral observations as a regularizer.
function personalEstimate(history, index) {
  const baseline = 1 / (1 + Math.exp(-4 * (index / 100 - .5)));
  let residual = 0, weight = 12;
  for (const row of history) {
    const similarity = Math.exp(-.5 * ((row.index - index) / 20) ** 2);
    residual += similarity * (row.outcome - row.baseline);
    weight += similarity;
  }
  return { baseline, estimate: Math.min(1, Math.max(0, baseline + residual / weight)) };
}

export function personalOutlook(result, entries) {
  const band = leadBand(result);
  if (result.kind !== 'live' || !band || result.version !== modelVersion) return null;
  const history = [];
  let baselineError = 0, personalError = 0, checks = 0, positives = 0;
  for (const entry of entries) {
    if (!entry.stars || entry.day >= result.day || entry.observedAt >= result.fetchedAt ||
        entry.point.join(',') !== result.point.join(',')) continue;
    const snapshot = entry.forecasts.find(item => item.kind === 'live' &&
      item.version === modelVersion && leadBand(item) === band);
    if (!snapshot) continue;
    const { index } = snapshot;
    const outcome = Number(entry.stars >= 4);
    // A delayed or edited rating may not have existed at this decision time.
    const available = history.filter(row => row.observedAt < snapshot.fetchedAt);
    const { baseline, estimate } = personalEstimate(available, index);
    if (available.length >= 20) {
      baselineError += (baseline - outcome) ** 2;
      personalError += (estimate - outcome) ** 2;
      checks++;
      positives += outcome;
    }
    history.push({ index, outcome, baseline, observedAt: entry.observedAt });
  }
  if (checks < 15 || positives < 3 || checks - positives < 3 || personalError >= baselineError) return null;
  const { estimate } = personalEstimate(history, result.index);
  return { estimate, evenings: history.length };
}

export function personalMessage(result) {
  if (result.kind !== 'live') return '';
  try {
    const outlook = personalOutlook(result, observations(result.point));
    if (!outlook) return '';
    return 'Experimental personal outlook · ' + (outlook.estimate >= .5
      ? 'Likely worth stepping out' : 'Likely routine') + ' based on ' + outlook.evenings + ' rated evenings here.';
  } catch {
    return '';
  }
}

async function preparePhoto(file, includeImage) {
  if (file.size > 15 * 1024 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    throw new Error('Choose a JPEG, PNG or WebP up to 15 MB, or clear the photo to save just the rating.');
  }
  const image = await createImageBitmap(file);
  try {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 64;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0, 64, 64);
    const pixels = ctx.getImageData(0, 0, 64, 48).data;
    let warm = 0, saturation = 0, count = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      const [red, green, blue, alpha] = pixels.subarray(i, i + 4);
      const peak = Math.max(red, green, blue);
      if (alpha < 128 || peak < 35) continue;
      count++;
      saturation += (peak - Math.min(red, green, blue)) / peak;
      if (red > green * 1.12 && red > blue * 1.08) warm++;
    }
    const summary = count ? { warmFraction: warm / count, meanSaturation: saturation / count } : null;
    if (!includeImage) return { summary };
    // Draw a fresh, bounded copy. Never send the source file or its name.
    const scale = Math.min(1, 1024 / Math.max(image.width, image.height));
    canvas.width = Math.max(1, Math.round(image.width * scale));
    canvas.height = Math.max(1, Math.round(image.height * scale));
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    for (const quality of [.84, .65, .45]) {
      const url = canvas.toDataURL('image/jpeg', quality);
      const [prefix, jpeg] = url.split(',');
      if (prefix === 'data:image/jpeg;base64' && jpeg && jpeg.length <= 1024 * 1024) return { summary, jpeg };
    }
    throw new Error('Could not resize this photo. Choose another or uncheck photo sharing.');
  } finally {
    image.close();
  }
}

export function setupFeedback(get, download) {
  const panel = get('feedback'), form = get('feedbackForm');
  const photo = get('skyPhoto'), status = get('feedbackStatus');
  const reminder = get('rateReminder');
  const ratings = form.elements.namedItem('stars');
  const consent = get('shareConsent');
  const photoConsent = get('photoConsent');
  const shareButton = get('shareRating');
  get('shareSavedNote').textContent = get('shareNote').textContent;
  let active, timer;

  function resetPhotoConsent() {
    photoConsent.checked = false;
    get('photoOption').hidden = get('shareOption').hidden || !consent.checked || !photo.files?.[0];
  }
  consent.addEventListener('change', resetPhotoConsent);

  function sharingOptions(current) {
    const entry = current?.entry;
    const eligible = entry && current.forecasts.length && globalThis.location?.protocol === 'https:';
    const saved = form.hidden && entry?.stars;
    get('shareOption').hidden = !eligible || form.hidden;
    get('shareSaved').hidden = !eligible || !saved || current.shared;
    resetPhotoConsent();
    shareButton.disabled = Boolean(current?.sending);
    get('editRating').disabled = Boolean(current?.sending);
    shareButton.textContent = current?.pendingPhoto ? 'Retry sharing with photo' : 'Share rating and forecast';
    get('shareSavedNote').textContent = current?.pendingPhoto
      ? 'Retry sends this rating, the forecast and the resized photo. Edit the observation to change your choice.'
      : get('shareNote').textContent;
    if (saved && current.shared) status.textContent = current.photoShared
      ? 'Rating, forecast and photo shared privately with Saanjh.' : 'Rating and forecast shared with Saanjh.';
  }

  async function share(current) {
    if (!current?.entry?.stars || !current.forecasts.length || current.sending || current.shared) return;
    const { point, day, observedAt, stars, skyType, cloudMatch } = current.entry;
    current.sending = true;
    sharingOptions(current);
    status.textContent = 'Saved on this device. Sharing…';
    try {
      // Keep the private retry identifier out of observation downloads.
      const id = localStorage.getItem(current.shareKey) || crypto.randomUUID().replaceAll('-', '');
      localStorage.setItem(current.shareKey, id);
      const forecasts = current.forecasts.map(snapshot => ({ ...snapshot, warnings: [] }));
      const entry = { point, day, observedAt, stars, skyType, cloudMatch, forecasts, photo: null };
      const payload = { consent: true, id, entry };
      if (current.pendingPhoto) {
        payload.photoConsent = true;
        payload.photoJpeg = current.pendingPhoto;
      }
      const response = await fetch('/api/ratings', {
        method: 'POST', credentials: 'omit', redirect: 'error', signal: AbortSignal.timeout(20000),
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const { result } = await response.json();
      if (result === 'rating_only') {
        if (active === current) status.textContent = 'Rating and forecast shared. The photo upload failed.';
        return;
      }
      if (!response.ok || result !== (payload.photoConsent ? 'shared_with_photo' : 'shared')) {
        throw new Error('Upload failed');
      }
      current.shared = true;
      current.photoShared = Boolean(current.pendingPhoto);
      current.pendingPhoto = null;
      localStorage.setItem(current.shareKey + '/sent', String(observedAt));
      if (current.photoShared) localStorage.setItem(current.shareKey + '/photoSent', String(observedAt));
    } catch {
      if (active === current && form.hidden) {
        status.textContent = 'Saved on this device. Sharing could not be confirmed. Try again when online.';
      }
    } finally {
      current.sending = false;
      if (active === current) sharingOptions(current);
    }
  }
  shareButton.addEventListener('click', () => share(active));

  function updatePhoto() {
    resetPhotoConsent();
    const file = photo.files?.[0];
    get('photoName').textContent = file?.name || 'Choose photo';
    get('clearPhoto').hidden = !file;
    status.textContent = '';
  }
  photo.addEventListener('change', updatePhoto);
  get('clearPhoto').addEventListener('click', () => {
    photo.value = '';
    updatePhoto();
    photo.focus();
  });

  function show(point, name, day) {
    clearTimeout(timer);
    const target = day ? sunset(day, ...point).time : null;
    const now = Date.now();
    if (target === null || now < target) {
      panel.hidden = true;
      reminder.hidden = true;
      active = null;
      if (target !== null && typeof window !== 'undefined') {
        timer = setTimeout(() => show(point, name, day), target - now);
      }
      return;
    }
    const key = eveningKey(point, day);
    if (active?.key === key && active.name === name) return;
    active = { key, point, day, name, shareKey: 'saanjh-share/' + point.join(',') + '/' + day };
    reminder.hidden = true;
    const label = name === 'Custom coordinates' ? point.join(', ') : name;
    const date = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' });
    get('feedbackTitle').textContent = 'How was sunset in ' + label + ' on ' + date.format(target) + '?';
    panel.hidden = false;
    form.reset();
    consent.checked = false;
    updatePhoto();
    form.hidden = true;
    sharingOptions(null);
    get('editRating').hidden = true;
    get('exportRatings').hidden = get('exportNotice').hidden = true;
    get('feedbackHint').textContent = '';
    try {
      const entry = readEvening(point, day);
      // Recover a live forecast cached by an earlier app version.
      if (!entry.forecasts.length) {
        const cached = [...shareableVersions, 'india-0.3', 'india-0.2'].map(version =>
          JSON.parse(localStorage.getItem('lastlight-forecast-' + [version, day, ...point].join('/'))))
          .find(item => item?.kind === 'live' && item.time === target && item.fetchedAt < target);
        if (cached) {
          entry.forecasts.push(snapshotOf(cached));
        }
      }
      active.entry = entry;
      active.forecasts = entry.forecasts.filter(item => item.kind === 'live' &&
        shareableVersions.includes(item.version) && item.day === day && item.time === target &&
        item.fetchedAt < target && item.point.join(',') === point.join(','));
      active.shared = localStorage.getItem(active.shareKey + '/sent') === String(entry.observedAt);
      active.photoShared = localStorage.getItem(active.shareKey + '/photoSent') === String(entry.observedAt);
      if (entry.stars) ratings.value = String(entry.stars);
      get('skyType').value = entry.skyType || 'unsure';
      get('cloudField').hidden = !active.forecasts.length;
      get('cloudMatch').value = entry.cloudMatch || 'unsure';
      const saved = Boolean(entry.observedAt);
      reminder.hidden = saved;
      reminder.textContent = 'Rate the ' + date.format(target) + ' sunset ↓';
      form.hidden = saved;
      sharingOptions(active);
      get('editRating').hidden = !saved;
      get('exportRatings').hidden = get('exportNotice').hidden = !observations(point).length;
      get('feedbackHint').textContent = saved
        ? (entry.stars ? 'Saved on this device · ' + entry.stars + '/5' : 'Skipped this evening.')
        : 'Choose 4 or 5 if it was worth stepping outside. ' + (entry.forecasts.length
          ? 'We’ll pair your rating with the saved forecast.' : 'Cloudy evenings count too.');
    } catch {
      status.textContent = 'Enable browser storage to save observations.';
    }
  }

  async function save(skip) {
    const current = active;
    const optedIn = !skip && !get('shareOption').hidden && consent.checked;
    const stars = Number(ratings.value);
    if (!current?.entry || (!skip && (!Number.isInteger(stars) || stars < 1 || stars > 5))) return;
    const entry = { ...current.entry, observedAt: Date.now(), stars: skip ? null : stars,
      skyType: skip ? null : get('skyType').value, photo: null,
      cloudMatch: skip || !current.forecasts.length ? null : get('cloudMatch').value };
    const file = photo.files?.[0];
    const includeImage = optedIn && file && !get('photoOption').hidden && photoConsent.checked;
    let jpeg;
    get('saveRating').disabled = get('skipRating').disabled = true;
    try {
      if (!skip && file) {
        try {
          const prepared = await preparePhoto(file, includeImage);
          entry.photo = prepared.summary;
          jpeg = prepared.jpeg;
        } catch (error) {
          if (active === current) status.textContent = error.message || 'Unable to read this photo.';
          return;
        }
      }
      if (active !== current || (file && file !== photo.files?.[0])) return;
      const latest = readEvening(current.point, current.day);
      if (latest.forecasts.length) entry.forecasts = latest.forecasts;
      localStorage.setItem(current.key, JSON.stringify(entry));
      const send = optedIn && consent.checked;
      const sendPhoto = send && includeImage && photoConsent.checked;
      active = null;
      show(current.point, current.name, current.day);
      if (send) {
        if (sendPhoto) active.pendingPhoto = jpeg;
        void share(active);
      }
    } catch {
      status.textContent = 'Could not save. Check available browser storage and try again.';
    } finally {
      get('saveRating').disabled = get('skipRating').disabled = false;
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    return save(false);
  });
  get('skipRating').addEventListener('click', () => save(true));
  get('editRating').addEventListener('click', () => {
    active.pendingPhoto = null;
    form.hidden = false;
    consent.checked = false;
    status.textContent = '';
    sharingOptions(active);
    get('editRating').hidden = true;
    get('feedbackHint').textContent = 'Saving replaces this observation, including its photo summary.';
    (form.querySelector(':checked[type=radio]') || ratings[0]).focus();
  });
  get('exportRatings').addEventListener('click', () => {
    try {
      const entries = observations(active.point);
      download({ format: 'saanjh-observations-1', entries }, 'saanjh-observations-' + active.day + '.json');
    } catch {
      status.textContent = 'Could not read saved observations.';
    }
  });
  return show;
}
