/** Target browser checks at the current setup or an explicitly isolated copy. */
import { readFileSync } from 'node:fs';
const environment = process.env.KHETT_TEST_ENVIRONMENT;
if (environment && !['development', 'production'].includes(environment)) {
  throw new Error('Unknown KHETT_TEST_ENVIRONMENT');
}
const config = environment
  ? Object.fromEntries(readFileSync(new URL(`../.env.${environment}`, import.meta.url), 'utf8')
      .trim().split('\n').filter(line => line && !line.startsWith('#')).map(line => {
        const index = line.indexOf('=');
        return [line.slice(0, index), line.slice(index + 1)];
      }))
  : {};
export const baseURL = config.KHETT_URL || 'https://localhost:8443';
export const runtimeRoot = environment ? `${config.KHETT_STATE_ROOT}/.runtime` : '.runtime';
export const composeExecutable = environment ? 'python3' : 'docker';
export const composeArguments = environment
  ? ['scripts/environment.py', 'compose', environment]
  : ['compose'];
