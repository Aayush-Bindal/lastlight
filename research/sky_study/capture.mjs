// Local research only. Read the identical adapters and parameters as the PWA.
import { fetchForecast } from '../../lastlight/weather.mjs';
import { experimentalScore } from '../../lastlight/experimental.mjs';

const [day, lat, lon] = process.argv.slice(2);
const result = await fetchForecast(day, [Number(lat), Number(lon)]);
const adjusted = experimentalScore(result.data.models.gfs_global);
console.log(JSON.stringify({ result, adjusted, issued: Date.now() }));
