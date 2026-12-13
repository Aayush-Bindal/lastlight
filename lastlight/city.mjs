import { sunset } from './model.mjs';
import { indiaDay } from './weather.mjs';

const point = document.body.dataset.point.split(',').map(Number);
const clock = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit' });
const date = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' });
const table = document.querySelector('tbody');
function week() {
  const now = Date.now();
  table.replaceChildren();
  for (let i = 0; i < 7; i++) {
    const day = indiaDay(now + i * 86400000);
    const { time, bearing } = sunset(day, ...point);
    const row = table.insertRow();
    row.insertCell().textContent = date.format(time);
    row.insertCell().textContent = clock.format(time);
    row.insertCell().textContent = Math.round(bearing) + '°';
    if (!i) {
      document.getElementById('sunset').textContent = clock.format(time);
      document.getElementById('date').textContent = date.format(time) + ' · IST';
      const timeRange = clock.format(time - 900000) + ' to ' + clock.format(time + 600000);
      const direction = Math.round(bearing) + '°';
      document.getElementById('watch').textContent = now > time + 600000
        ? 'Today’s viewing window was ' + timeRange + '. The sun set at a bearing of ' + direction + '.'
        : 'Watch from ' + timeRange + '. Face ' + direction + ' on a compass.';
    }
  }
}
week();
document.addEventListener('visibilitychange', () => { if (!document.hidden) week(); });
setInterval(week, 60_000);
