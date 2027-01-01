function weatherUncertainty(result) {
  const { model_indices, verdict, phases } = result;
  const scores = Object.values(model_indices);
  const spread = Math.max(...scores) - Math.min(...scores);
  const mixed = spread >= 25 || verdict.startsWith('mixed');
  const limited = scores.length < 2 || phases.length < 3;
  return { scores, mixed, limited };
}

// Estimate confidence from the forecast as fetched. Waiting does not make
// an old prediction equivalent to a fresh forecast closer to sunset.
export function forecastConfidence(result, now, stale) {
  if (result.kind !== 'live' || now >= result.time) return null;
  const lead = (result.time - result.fetchedAt) / 3_600_000;
  const { mixed, limited, scores } = weatherUncertainty(result);
  if (stale) return { level: 'Low', reason: 'The latest refresh failed. This is an older forecast.' };
  if (lead >= 36) return { level: 'Low', reason: 'This forecast was fetched at least 36 hours before sunset.' };
  if (limited) return { level: 'Low', reason: scores.length < 2
    ? 'Fewer than two weather models were available.' : 'Part of the forecast window is missing.' };
  if (mixed) return { level: 'Low', reason: 'The weather models disagree on the colour score.' };
  if (result.shift_sensitive || result.verdict.startsWith('uncertain')) {
    return { level: 'Moderate', reason: 'Small differences in cloud forecasts could change the outlook.' };
  }
  return lead <= 6
    ? { level: 'Higher', reason: 'Fetched within six hours of sunset, with similar scores from the weather models.' }
    : { level: 'Moderate', reason: 'Fetched more than six hours before sunset.' };
}

function skySignals(reasons) {
  return {
    wet: reasons.some(r => r.includes('Rain')),
    blocked: reasons.some(r => r.includes('cloud bank')),
    haze: reasons.some(r => r.includes('Haze may')),
    layer: reasons.find(r => /^(High|Middle|Low) clouds/.test(r))?.split(' could')[0],
    low: reasons.some(r => r.includes('Extensive low cloud')),
    horizon: reasons.some(r => r.includes('warm horizon')),
  };
}

export function standardSky(result) {
  const { wet, blocked, haze, layer, low, horizon } = skySignals(result.reasons);
  let sky;
  if (wet) sky = 'Rain near sunset could leave the sky looking grey. Any colour may only show through a break in the rain.';
  else if (blocked && layer) sky = 'A cloud bank could hide the sun. ' + layer + ' could still glow above the darker horizon.';
  else if (low) sky = 'Low cloud overhead could cover much of the sky. Small gaps may give the clearest view of the last light.';
  else if (blocked) sky = 'Clouds towards the setting sun could block the light, leaving a dim horizon and little glow overhead.';
  else if (layer) sky = layer + (result.index >= 65
    ? ' could catch enough light for a bright wash of colour along their undersides.'
    : ' could pick up patches of warm light, with softer colour across the rest of the sky.');
  else if (horizon) sky = 'The clearest colour could be a narrow band of gold near the horizon, with little glow overhead.';
  else sky = result.index < 36 ? 'The sky may fade to dusk with only a hint of colour near the sun.'
    : 'Some clouds could light up briefly as the sun dips below the horizon.';
  if (haze && !wet) sky += ' Haze could soften the contrast.';
  return sky;
}

// Describe the actual sunset inputs. These cues neither explain individual
// tree weights nor change the adjusted score or the outing advice.
export function experimentalSky(cells) {
  const local = cells[0];
  const paths = [1, 6, 11].map(i => cells.slice(i, i + 5));
  const nearby = paths.flatMap(path => path.slice(0, 2));
  const bank = paths.every(path => path.some(c => c.low >= .6));
  const upper = [local, ...nearby].some(c => Math.max(c.mid, c.high) >= .3);
  if (local.low >= .6) return 'The cloud forecast shows low cloud across much of the sky here. It could hide colour higher up, even if there’s light in the distance.';
  if (bank) return upper
    ? 'Higher clouds are in the forecast, but lower clouds towards sunset could cut off their light. The brightest colour may be confined to gaps.'
    : 'Low clouds lie across the paths towards sunset. They could hide the sun and leave only a faint glow at the edges.';
  if (upper) {
    const open = local.low < .2 && paths.some(path => path.every(c => c.low < .2));
    return open
      ? 'The forecast shows higher clouds nearby and little low cloud in their way. Their edges could glow gold or pink against a cooler sky.'
      : 'The forecast shows middle or high cloud nearby. If sunlight gets through, patches of colour could appear above the horizon.';
  }
  if ([local, ...nearby].every(c => Math.max(c.low, c.mid, c.high) < .1)) {
    return 'The forecast shows very little nearby cloud to catch the light. A clear gradient of gold fading into blue is more plausible than glowing clouds.';
  }
  return 'The forecast shows little middle or high cloud nearby. Colour could stay close to the setting sun, with a few bright streaks between clouds.';
}

export function outingAdvice(result, now, stale, formatTime) {
  const { index, verdict, time, phases, reasons, shift_sensitive } = result;
  const { scores, mixed, limited } = weatherUncertainty(result);
  const uncertain = mixed || limited || shift_sensitive || verdict.startsWith('uncertain');
  const replay = result.kind === 'replay';
  const passed = now >= time;
  const forecastOnly = replay || passed;
  const samples = phases.map(p => ({ ...p, at: time + p.minutes * 60_000 }));
  const available = forecastOnly ? samples : samples.filter(p => p.at >= now);
  const best = available.reduce((a, b) => !a || b.index > a.index ||
    (b.index === a.index && Math.abs(b.minutes) < Math.abs(a.minutes)) ? b : a, null);
  const distinctPeak = best && available.some(p => best.index - p.index >= 5);
  const earlierPeak = !forecastOnly && samples.some(p => p.at < now && p.index >= 65) && best?.index < 65;
  const { wet, blocked, haze, layer, low, horizon } = skySignals(reasons);
  const strong = index >= 65 && verdict === 'promising';
  const worthLook = index >= 36 || best?.index >= 36;
  let title;
  if (forecastOnly) {
    title = uncertain ? 'The outlook was uncertain.' : strong ? 'The forecast looked promising.'
      : worthLook ? 'Some colour was forecast.' : 'A quiet sunset was forecast.';
  } else if (stale) title = 'Check the sky first.';
  else if (!worthLook) title = 'Skip the special trip.';
  else if (uncertain || wet) title = 'Check the sky first.';
  else if (strong && !earlierPeak) title = 'Worth stepping outside.';
  else title = 'Worth a quick look.';

  const notes = [];
  if (stale) notes.push('The latest update failed. This is an older forecast.');
  if (mixed) notes.push(`Weather models range from ${Math.round(Math.min(...scores))} to ${Math.round(Math.max(...scores))} out of 100.`);
  else if (scores.length === 1) notes.push('Only one weather model was available.');
  else if (phases.length < 3) notes.push('Part of the forecast window is missing.');
  else if (verdict.startsWith('uncertain')) notes.push('The horizon and cloud forecasts disagree.');

  let sky;
  if (wet) sky = 'Rain could hide the colour.';
  else if (blocked && layer) sky = 'The sun may be hidden while clouds above it still glow.';
  else if (blocked) sky = 'A bank of clouds could hide the setting sun.';
  else if (low) sky = 'Low cloud could mute much of the sky.';
  else if (layer) sky = layer + ' could catch the last light.';
  else if (horizon) sky = 'Colour may be limited to a warm strip near the horizon.';
  else if (worthLook) sky = forecastOnly ? 'There was potential for colour near sunset.' : 'Look for colour near the setting sun.';
  else sky = 'The forecast suggests little colour.';
  notes.push(sky);
  if (haze) notes.push('Haze may soften the colours.');
  if (!forecastOnly && !stale && worthLook) {
    if (earlierPeak) notes.push('The strongest part of the forecast has passed.');
    else if (distinctPeak && best.index >= 36) {
      const when = best.minutes > 0 ? 'after sunset' : best.minutes < 0 ? 'before sunset' : 'at sunset';
      notes.push(`The best light may come ${when}, around ${formatTime(best.at)}.`);
    } else if (!limited) notes.push(`Try around sunset at ${formatTime(time)}.`);
  }
  return { title, note: notes.join(' '), peak: distinctPeak && best.index >= 36 ? best.at : null };
}
