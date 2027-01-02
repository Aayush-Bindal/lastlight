// Local research only. Pair the PWA forecast with the retired v0.6 comparison.
import { fetchForecast } from '../../lastlight/weather.mjs';
import { experimentalScore } from '../v0_6/experimental.mjs';

const [day, lat, lon] = process.argv.slice(2);
const result = await fetchForecast(day, [Number(lat), Number(lon)]);
const adjusted = experimentalScore(result.data.models.gfs_global);
console.log(JSON.stringify({ result, adjusted, issued: Date.now() }));
