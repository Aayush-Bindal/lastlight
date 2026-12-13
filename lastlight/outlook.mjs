// Presentation only. The model's index, verdict and cached inputs stay intact.
export function outingAdvice(result, now, stale, formatTime) {
  const { index, verdict, time, phases, reasons, model_indices, shift_sensitive } = result;
  const scores = Object.values(model_indices);
  const spread = Math.max(...scores) - Math.min(...scores);
  const mixed = spread >= 25 || verdict.startsWith('mixed');
  const limited = scores.length < 2 || phases.length < 3;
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
  const wet = reasons.some(r => r.includes('Rain'));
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

  const layer = reasons.find(r => /^(High|Middle|Low) clouds/.test(r));
  const blocked = reasons.some(r => r.includes('cloud bank'));
  const haze = reasons.some(r => r.includes('Haze may'));
  let sky;
  if (wet) sky = 'Rain could hide the colour.';
  else if (blocked && layer) sky = 'The sun may be hidden while clouds above it still glow.';
  else if (blocked) sky = 'A bank of clouds could hide the setting sun.';
  else if (reasons.some(r => r.includes('Extensive low cloud'))) sky = 'Low cloud could mute much of the sky.';
  else if (layer) sky = layer.split(' could')[0] + ' could catch the last light.';
  else if (reasons.some(r => r.includes('warm horizon'))) sky = 'Colour may be limited to a warm strip near the horizon.';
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
